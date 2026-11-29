"""Run calibrated local classification and attachment assembly without invoking Designer."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import fcntl
from hashlib import sha256
import json
from pathlib import Path
import re
import time
from urllib.parse import urlsplit
from uuid import uuid4

from agents import QUALITY_WEIGHTS, LocalModel, Templates, classify, package, profile_file
from evidence import CODE_VERSION, atomic_json, atomic_jsonl
from opencode_harness import OpenCodeHarness
from relations import related_files, variant_options


WORKFLOW_VERSION = 11
SOURCE_PACKAGE_VERSION = 1
EXPECTED = 5500
MIN_QUALITY_SCORE = 50


def read_json(path):
    return json.loads(path.read_text())


def read_rows(path):
    with path.open() as handle:
        return [json.loads(line) for line in handle]


def append_attempt(out, phase, attempt_id, event, **details):
    row = {"phase": phase, "attempt_id": attempt_id, "event": event,
           "at": datetime.now(timezone.utc).isoformat(), **details}
    with (out / "attempts.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row) + "\n")


def short_code(text):
    return sha256(text.encode()).hexdigest()[:20]


def attempt_totals(out, identity):
    totals = {phase: {"completed_attempt_wall_seconds": 0.0, "interrupted_wall_seconds_lower_bound": 0.0,
                      "attempts": 0, "interrupted_attempts": 0}
              for phase in ("profiles", "calibration", "classification", "packages")}
    attempts = {}
    for row in read_rows(out / "attempts.jsonl"):
        attempt_id = row["attempt_id"]
        if row["event"] == "started" and row["identity"] == identity:
            attempts[attempt_id] = {"phase": row["phase"], "elapsed": 0.0, "finished": False}
        elif attempt_id in attempts:
            item = attempts[attempt_id]
            item["elapsed"] = row["wall_seconds"]
            item["finished"] = row["event"] == "finished"
    for item in attempts.values():
        total = totals[item["phase"]]
        total["attempts"] += 1
        if item["finished"]:
            total["completed_attempt_wall_seconds"] += item["elapsed"]
        else:
            total["interrupted_attempts"] += 1
            total["interrupted_wall_seconds_lower_bound"] += item["elapsed"]
    for total in totals.values():
        for key in ("completed_attempt_wall_seconds", "interrupted_wall_seconds_lower_bound"):
            total[key] = round(total[key], 3)
    return totals


def weighted_order(rows, axes, caps=(), admissible=lambda row: True):
    """Greedily prioritize underrepresented metadata values while respecting family caps."""
    counts = [Counter() for _ in axes]
    taken = [Counter() for _ in caps]
    pending = list(rows)
    while pending:
        active = [row for row in pending if admissible(row) and
                  all(tally[field(row)] < maximum for (field, maximum), tally in zip(caps, taken))]
        if not active:
            return
        best = min(active, key=lambda row: (
            sum(weight * counts[i][field(row)] for i, (field, weight) in enumerate(axes)),
            -row.get("quality", 0), row["id"],
        ))
        pending.remove(best)
        for counts_for_axis, (field, _) in zip(counts, axes):
            counts_for_axis[field(best)] += 1
        for counts_for_cap, (field, _) in zip(taken, caps):
            counts_for_cap[field(best)] += 1
        yield best


def family_id(asset):
    family = asset["family"].casefold()
    family = re.sub(r"\b(?:19|20)\d{2}(?:[-_/](?:19|20)?\d{2})?\b", "", family)
    family = re.sub(r"(?:[-_]\d+){1,3}$", "", family).strip("-_/ ")
    return family or asset["id"]


def calibration_slice(inventory, size):
    axes = ((lambda r: r["ext"], 12), (lambda r: r["domain"], 5), (lambda r: r["publisher"], 2))
    priority = sorted(inventory, key=lambda r: r["id"])
    selected = []
    for row in weighted_order(priority, axes):
        selected.append(row)
        if len(selected) >= size:
            break
    return selected


def step(out, name, phase, rows, key, identity, operation, workers):
    folder = out / "checkpoints" / name
    folder.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    errors, results = [], []
    attempt_id = uuid4().hex
    append_attempt(out, phase, attempt_id, "started", requested=len(rows), identity=identity)

    def item(row):
        reference = key(row)
        target = folder / (reference + ".json")
        if target.exists():
            cached = read_json(target)
            if cached.get("identity") == identity:
                return cached, True
        result = {"id": reference, "identity": identity, **operation(row)}
        atomic_json(target, result)
        return result, False

    reused = 0
    with ThreadPoolExecutor(max_workers=workers) as pool:
        tasks = {pool.submit(item, row): key(row) for row in rows}
        for index, job in enumerate(as_completed(tasks), 1):
            try:
                result, cached = job.result()
                results.append(result)
                reused += cached
            except Exception as error:
                errors.append({"id": tasks[job], "error": type(error).__name__, "detail": str(error)[:650]})
            if index % 25 == 0 or index == len(tasks):
                append_attempt(out, phase, attempt_id, "progress", attempted=index, reused=reused,
                               wall_seconds=round(time.monotonic() - started, 3))
                print(f"{name}: {index}/{len(tasks)}, {len(errors)} unresolved, {time.monotonic() - started:.0f}s", flush=True)
    timing = {"wall_seconds": round(time.monotonic() - started, 3), "requested": len(rows),
              "completed": len(results), "unresolved": len(errors), "reused": reused}
    atomic_json(out / f"{name}_unresolved.json", errors)
    append_attempt(out, phase, attempt_id, "finished", **timing)
    return sorted(results, key=lambda r: r["id"]), timing


def audit_classifier(assets, results, all_files):
    if len(results) != len(assets):
        raise ValueError(f"classification incomplete, {len(results)}/{len(assets)}")
    if all_files and len({r["id"] for r in results}) != EXPECTED:
        raise ValueError("full-corpus run does not account for every source file")
    for row in results:
        if row["status"] in {"exclude", "primary", "auxiliary"} and row["check_status"] != "passed":
            raise ValueError(f"unchecked classification {row['id']}")


def retry_remaining(out, name, phase, rows, key, identity, operation, workers):
    results, elapsed = step(out, name, phase, rows, key, identity, operation, workers)
    if elapsed["unresolved"]:
        print(f"{phase}: retrying {elapsed['unresolved']} unresolved items from checkpoints", flush=True)
        results, retry = step(out, name, phase, rows, key, identity, operation, workers)
        elapsed = {**retry, "wall_seconds": round(retry["wall_seconds"] + elapsed["wall_seconds"], 3),
                   "reused": elapsed["reused"], "initial_unresolved": elapsed["unresolved"]}
    return results, elapsed


def profile_files(out, model, templates, identity, assets, companions, workers):
    def operation(asset):
        card = read_json(out / "cards" / f"{asset['id']}.json")
        return profile_file(model, templates, card, companions.get(asset["id"], ()))

    rows, elapsed = retry_remaining(out, "profile", "profiles", assets, lambda x: x["id"], identity, operation, workers)
    atomic_jsonl(out / "file_profiles.jsonl", rows)
    atomic_json(out / "profile_timing.json", elapsed)
    atomic_json(out / "screening_criteria.json", {"weights": QUALITY_WEIGHTS, "scale": [0, 4],
                                                 "threshold": MIN_QUALITY_SCORE, "scale_after_weighting": [0, 100]})
    if elapsed["unresolved"] > len(assets) / 5:
        raise RuntimeError("profiling failures exceed 20%; inspect profile_unresolved.json before classification")
    return {row["id"]: row for row in rows}


def held_classification(asset, reason, annotation, profile=None):
    return {"status": "review", "reason": reason, "annotation": annotation, "work_domain": "Undetermined",
            "assignments": [], "support": None, "citations": [], "audit": [], "metrics": [], "seconds": 0.0,
            "check_status": "held", "domain": asset["domain"], "publisher": asset["publisher"], "ext": asset["ext"],
            "family": asset["family"], "explicit_license_reference": asset["explicit_license_reference"],
            "profile": profile or {}}


def companion_index(assets, groups):
    lookup = {row["id"]: row for row in assets}
    companions = {}
    for asset in assets:
        seen = {asset["id"]}
        adjacent = []
        for group_id in asset["groups"]:
            for digest in groups[group_id]["file_ids"]:
                if digest in seen or digest not in lookup:
                    continue
                seen.add(digest)
                other = lookup[digest]
                adjacent.append({"name": other["display_name"], "format": other["ext"], "group": group_id})
        companions[asset["id"]] = adjacent[:8]
    return companions


def classify_files(out, model, templates, identity, assets, workers, calibration=False, companions=None, profiles=None):
    companions = companions or {}
    def operation(asset):
        profile = profiles.get(asset["id"]) if profiles is not None else None
        if profiles is not None and profile is None:
            return held_classification(asset, "profiling_unresolved", "The scoring agent produced no validated assessment after retry.")
        if profile and profile.get("score", 100) < MIN_QUALITY_SCORE:
            return held_classification(asset, "below_quality_threshold",
                                       f"Weighted source score {profile['score']:.2f} / 100. May warrant manual review.", profile)
        path = out / "cards" / (asset["id"] + ".json")
        result = classify(model, templates, read_json(path), companions.get(asset["id"], ()))
        return {**result, "domain": asset["domain"], "publisher": asset["publisher"], "ext": asset["ext"],
                "family": asset["family"], "explicit_license_reference": asset["explicit_license_reference"],
                "profile": profile or {}}

    label = "calibration" if calibration else "classification"
    execute = retry_remaining if profiles is not None else step
    rows, elapsed = execute(out, "classify", label, assets, lambda item: item["id"], identity, operation, workers)
    if profiles is not None:
        if elapsed["unresolved"] > len(assets) / 5:
            raise RuntimeError("classification failures exceed 20%; inspect classify_unresolved.json before grouping")
        present = {row["id"] for row in rows}
        rows.extend({"id": a["id"], "identity": identity, **held_classification(
            a, "classification_unresolved", "Classification or its independent review failed validation after retry.",
            profiles.get(a["id"]))} for a in assets if a["id"] not in present)
        rows.sort(key=lambda row: row["id"])
        elapsed["accounted_for"] = len(rows)
    atomic_jsonl(out / f"{label}.jsonl", rows)
    atomic_json(out / f"{label}_timing.json", {"identity": identity, **elapsed})
    audit_classifier(assets, rows, not calibration)
    if calibration:
        atomic_json(out / "calibration_summary.json", {
            "model": identity["model"], "files": len(rows), "timing": elapsed,
            "dispositions": dict(Counter(row["status"] for row in rows)),
            "formats": dict(Counter(row["ext"] for row in rows)),
            "review_reasons": dict(Counter(row["reason"] for row in rows if row["status"] == "review")),
            "templates": dict(Counter(a["template_id"] for row in rows for a in row["assignments"])),
            "files_with_repair": sum(len(row["audit"]) > 1 for row in rows),
            "model_calls": sum(len(row["metrics"]) for row in rows),
        })
    else:
        atomic_jsonl(out / "excluded.jsonl", (row for row in rows if row["status"] == "exclude"))
        atomic_jsonl(out / "needs_review.jsonl", (row for row in rows if row["status"] == "review"))
        atomic_jsonl(out / "metatemplate_assignments.jsonl", (
            {"file_id": row["id"], "status": row["status"], "check_status": row["check_status"],
             "annotation_markdown": row["annotation"], "assignments_json": {
                 "assignments": [{key: item[key] for key in ("template_id", "rationale")}
                                 for item in row["assignments"]]}}
            for row in rows
        ))
    return rows


def logical_variant(asset, group_id):
    source = asset["sources"][0]
    path = urlsplit(source["raw_url"]).path.casefold()
    socrata = re.search(r"/([a-z0-9]{4}-[a-z0-9]{4})(?:/|\.\w+$)", path)
    if socrata and group_id and group_id.startswith("datagov:"):
        role = "dictionary" if source["role"] == "data_dictionary" else "data"
        return f"{group_id}:{socrata[1]}:{role}"
    if group_id:
        name = Path(source["file_path"] or asset["id"]).stem.casefold()
        if source["role"] == "data_dictionary":
            representation = "dictionary"
        elif asset["ext"] in {"csv", "tsv", "xls", "xlsx", "ods", "json", "xml"}:
            representation = "structured"
        elif asset["ext"] in {"pdf", "docx", "odt"}:
            representation = "document"
        else:
            representation = asset["ext"]
        return f"{group_id}:{representation}:{name}"
    return asset["id"]


def build_candidates(inventory, groups, results, limit):
    assets = {row["id"]: row for row in inventory}
    accepted = {r["id"]: r for r in results if r["status"] in {"primary", "auxiliary"}}
    linked = related_files(assets, accepted)
    candidates = []
    for anchor, review in accepted.items():
        if review["status"] != "primary":
            continue
        asset = assets[anchor]
        for assignment in review["assignments"]:
            template = assignment["template_id"]
            options = []
            for group_id in asset["groups"]:
                variants = {logical_variant(asset, group_id)}
                members = [key for key in groups[group_id]["file_ids"] if key != anchor and key in accepted]
                members.sort(key=lambda key: (
                    not bool(accepted[key].get("support")),
                    not (accepted[key]["status"] == "auxiliary"),
                    not any(a["template_id"] == template for a in accepted[key]["assignments"]),
                    assets[key]["ext"] == asset["ext"], key,
                ))
                group_options = []
                for key in members:
                    variant = logical_variant(assets[key], group_id)
                    if variant not in variants:
                        variants.add(variant)
                        group_options.append(key)
                options.append((group_id, group_options[:5]))
            group, support = max(options, key=lambda x: (len(x[1]), x[0]), default=(None, []))
            support = list(support)
            variants = {logical_variant(assets[key], group) for key in [anchor, *support]}
            matches = linked.get(anchor, {})
            for key in sorted(matches, key=lambda key: (-matches[key]["strength"], -bool(accepted[key].get("support")), key)):
                if len(support) >= 5:
                    break
                variant = logical_variant(assets[key], group)
                if key != anchor and key not in support and variant not in variants:
                    support.append(key)
                    variants.add(variant)
            files = [anchor, *support]
            short_ids = {key[:16]: key for key in files}
            if len(short_ids) != len(files):
                raise ValueError("unexpected file alias collision")
            candidates.append({
                "id": short_code(json.dumps([anchor, template, group, support])), "anchor": anchor[:16],
                "template_id": template, "macro": Path(template).name[0].upper(), "short_ids": short_ids,
                "support_claims": {alias: accepted[key]["support"] for alias, key in short_ids.items()
                                   if accepted[key].get("support")},
                "attachment_links": {key[:16]: matches.get(key, {"kind": "same_release", "value": group})
                                     for key in support},
                "variant_options": variant_options(template),
                "group": group, "variants": {alias: logical_variant(assets[key], group) for alias, key in short_ids.items()},
                "domain": review.get("work_domain") or asset["domain"], "source_domain": asset["domain"],
                "format": asset["ext"], "publisher": asset["publisher"],
                "family": family_id(asset), "quality": min(len(support), 4), "annotation": review["annotation"],
                "anchor_rationale": assignment["rationale"],
            })
    if not limit:
        return sorted(candidates, key=lambda c: (-c["quality"], c["template_id"], c["id"]))
    axes = ((lambda c: c["macro"], 14), (lambda c: c["template_id"], 9), (lambda c: c["domain"], 9),
            (lambda c: c["format"], 7), (lambda c: c["publisher"], 3))
    caps = ((lambda c: c["family"], 3), (lambda c: c["anchor"], 1))
    selected = []
    for row in weighted_order(candidates, axes, caps):
        selected.append(row)
        if len(selected) >= limit:
            break
    return selected


def make_packages(out, model, templates, identity, inventory, groups, labels, proposal_count, select_count, workers):
    candidates = build_candidates(inventory, groups, labels, proposal_count)
    if not candidates:
        raise ValueError("classification produced no eligible package anchors")
    atomic_jsonl(out / "package_candidates.jsonl", candidates)
    by_id = {row["id"]: row for row in labels}

    def operation(candidate):
        assets = {alias: read_json(out / "cards" / f"{digest}.json") for alias, digest in candidate["short_ids"].items()}
        result = package(model, templates, candidate, assets)
        selected = []
        for part in result["files"]:
            asset = assets[part["id"]]
            selected.append({**part, "id": asset["id"], "local_path": asset["path"],
                             "name": asset["display_name"], "format": asset["ext"],
                             "annotation": by_id[asset["id"]]["annotation"],
                             "source_urls": list(dict.fromkeys(row["raw_url"] for row in asset["sources"])),
                             "license_status": "review_pending"})
        metadata = {k: candidate[k] for k in ("template_id", "macro", "group", "domain", "source_domain", "publisher", "family",
                                              "format", "annotation", "anchor_rationale")}
        return {**result, **metadata, "files": selected, "quality": len(selected)}

    execute = retry_remaining if not proposal_count else step
    checked, elapsed = execute(out, "package", "packages", candidates, lambda c: c["id"], identity, operation, workers)
    atomic_jsonl(out / "package_reviews.jsonl", checked)
    atomic_json(out / "package_timing.json", elapsed)
    if len(checked) != len(candidates) and (proposal_count or elapsed["unresolved"] > len(candidates) / 5):
        raise ValueError(f"package review incomplete, {len(checked)}/{len(candidates)}")
    eligible = [row for row in checked if row["status"] == "approved" and row["check_status"] == "passed"]
    atomic_jsonl(out / "approved_packages.jsonl", ({k: v for k, v in row.items() if k not in {"audit", "metrics"}}
                                                   for row in eligible))
    axes = ((lambda c: c["macro"], 16), (lambda c: c["template_id"], 13), (lambda c: c["domain"], 9),
            (lambda c: c["format"], 8), (lambda c: c["publisher"], 4),
            (lambda c: tuple(sorted(x["format"] for x in c["files"])), 3))
    selected, used = [], set()
    def disjoint(row):
        return not any(part["id"] in used for part in row["files"])

    for row in weighted_order(eligible, axes, ((lambda c: c["family"], 2),), admissible=disjoint):
        ids = {part["id"] for part in row["files"]}
        selected.append(row)
        used.update(ids)
        if len(selected) >= select_count:
            break
    output = [{k: v for k, v in row.items() if k not in {"audit", "metrics"}} for row in selected]
    atomic_jsonl(out / "seed_packages.jsonl", output)
    if not selected:
        raise ValueError("no checked attachment packages were selected")
    return checked, selected


def build_source_candidates(inventory, groups, retained):
    assets = {row["id"]: row for row in inventory}
    linked = related_files(assets, {key: {"profile": value} for key, value in retained.items()})
    result = []
    for anchor in sorted(retained, key=lambda key: (-retained[key]["score"], key)):
        asset = assets[anchor]
        source_group = next(iter(asset["groups"]), None)
        matches = {}
        for group_id in asset["groups"]:
            for key in groups[group_id]["file_ids"]:
                if key in retained and key != anchor:
                    matches[key] = {"kind": "same_release", "value": group_id, "strength": 4}
        for key, link in linked.get(anchor, {}).items():
            matches.setdefault(key, link)
        options = sorted(matches, key=lambda key: (-matches[key]["strength"], assets[key]["ext"] == asset["ext"],
                                                   -retained[key]["scores"]["complementary_value"], key))
        support, variants = [], {logical_variant(asset, source_group)}
        for key in options:
            variant = logical_variant(assets[key], source_group)
            if variant in variants:
                continue
            support.append(key)
            variants.add(variant)
            if len(support) == 5:
                break
        files = [anchor, *support]
        aliases = {key[:16]: key for key in files}
        if len(aliases) != len(files):
            raise ValueError("source file aliases collided")
        result.append({
            "id": short_code(json.dumps(files)), "source_only": True, "anchor": anchor[:16], "group": source_group,
            "short_ids": aliases, "variants": {alias: logical_variant(assets[key], source_group) for alias, key in aliases.items()},
            "attachment_links": {key[:16]: matches[key] for key in support}, "domain": asset["domain"],
        })
    return result


def run_sources_only(args, model, profile_identity, inventory, started):
    groups = read_json(args.out / "source_groups.json")
    companions = companion_index(inventory, groups)
    profiles = profile_files(args.out, model, None, profile_identity, inventory, companions, args.workers)
    retained = {key: row for key, row in profiles.items()
                if row.get("profile_status") == "scored" and row["score"] >= MIN_QUALITY_SCORE}
    screening = []
    for asset in inventory:
        key = asset["id"]
        profile = profiles.get(key, {})
        if not profile:
            disposition = "unresolved"
        elif profile["profile_status"] != "scored":
            disposition = "unreadable"
        else:
            disposition = "retained" if key in retained else "below_threshold"
        screening.append({"id": key, "name": asset["display_name"], "domain": asset["domain"], "ext": asset["ext"],
                          "publisher": asset["publisher"], "groups": asset["groups"],
                          "score": profile.get("score"), "disposition": disposition})
    atomic_jsonl(args.out / "source_screening.jsonl", screening)
    candidates = build_source_candidates(inventory, groups, retained)
    atomic_jsonl(args.out / "source_package_candidates.jsonl", candidates)
    print(f"Source screening accounted for {len(screening)} files; reviewing {len(candidates)} source package candidates", flush=True)
    group_identity = {**profile_identity, "source_package_version": SOURCE_PACKAGE_VERSION}

    def operation(candidate):
        cards = {alias: read_json(args.out / "cards" / f"{key}.json") for alias, key in candidate["short_ids"].items()}
        result = package(model, None, candidate, cards)
        files = []
        for part in result["files"]:
            card = cards[part["id"]]
            attached = {**part, "id": card["id"], "name": card["display_name"], "local_path": card["path"],
                        "source_urls": sorted({source["raw_url"] for source in card["sources"]}),
                        "license_status": "review_pending"}
            if part["id"] in candidate["attachment_links"]:
                attached["relationship"] = candidate["attachment_links"][part["id"]]
            files.append(attached)
        return {**result, "files": files, "source_group": candidate["group"], "domain": candidate["domain"]}

    checked, elapsed = retry_remaining(args.out, "source-package", "packages", candidates,
                                       lambda x: x["id"], group_identity, operation, args.workers)
    atomic_jsonl(args.out / "source_package_reviews.jsonl", checked)
    if elapsed["unresolved"] > len(candidates) / 5:
        raise RuntimeError("source package failures exceed 20%; inspect source-package_unresolved.json")
    distinct = {}
    for row in checked:
        if row["status"] == "approved" and row["check_status"] == "passed":
            member_ids = sorted(file["id"] for file in row["files"])
            package_id = short_code(json.dumps(member_ids))
            distinct.setdefault(package_id, {**{k: v for k, v in row.items() if k not in {"id", "audit", "metrics"}},
                                              "id": package_id, "review_id": row["id"]})
    atomic_jsonl(args.out / "source_packages.jsonl", distinct.values())
    atomic_json(args.out / "source_screening_summary.json", {
        "model": profile_identity["model"], "profile_version": profile_identity["workflow_version"],
        "source_package_version": SOURCE_PACKAGE_VERSION, "files": len(screening),
        "dispositions": dict(Counter(x["disposition"] for x in screening)), "candidates": len(candidates),
        "reviewed": len(checked), "unresolved_packages": elapsed["unresolved"], "packages": len(distinct),
        "multi_attachment_packages": sum(len(row["files"]) > 1 for row in distinct.values()),
        "previous_and_current_scoring": attempt_totals(args.out, profile_identity)["profiles"],
        "grouping": elapsed, "wall_seconds_since_resume": round(time.monotonic() - started, 3),
    })
    print(f"Source-only run complete: {len(screening)} files accounted for, {len(distinct)} distinct source packages", flush=True)


def run(args):
    started = time.monotonic()
    backend = LocalModel(args.endpoint, args.model)
    print(f"Local identity confirmed: {backend.check_identity()}", flush=True)
    inventory = read_rows(args.out / "inventory.jsonl")
    if len(inventory) != EXPECTED or len({r["id"] for r in inventory}) != EXPECTED:
        raise ValueError("source inventory must have 5,500 distinct files")
    inventory_signature = sha256((args.out / "inventory.jsonl").read_bytes()).hexdigest()
    with OpenCodeHarness(args.out, args.model, backend.endpoint, args.opencode_bin, backend.context) as harness:
        print(f"Screening harness: OpenCode {harness.version}", flush=True)
        identity = {"model": args.model, "workflow_version": WORKFLOW_VERSION, "evidence_version": CODE_VERSION,
                    "inventory_sha256": inventory_signature, "harness": "opencode", "harness_version": harness.version}
        if args.sources_only:
            print("Mode: public source screening and attachment grouping", flush=True)
            run_sources_only(args, harness, identity, inventory, started)
            return
        templates = Templates()
        if len(templates.rows) != 57:
            raise ValueError("expected the pinned taxonomy with 57 templates")
        run_phases(args, harness, templates, identity, inventory, started)


def run_phases(args, model, templates, identity, inventory, started):
    groups = read_json(args.out / "source_groups.json")
    companions = companion_index(inventory, groups)
    if args.calibration:
        classify_files(args.out, model, templates, identity, calibration_slice(inventory, args.calibration),
                       args.workers, calibration=True, companions=companions)
        return
    profiles = profile_files(args.out, model, templates, identity, inventory, companions, args.workers)
    labels = classify_files(args.out, model, templates, identity, inventory, args.workers,
                            companions=companions, profiles=profiles)
    checked, selected = make_packages(args.out, model, templates, identity, inventory, groups, labels,
                                      args.candidates, args.select, args.workers)
    history = attempt_totals(args.out, identity)
    calibration_path = args.out / "calibration_timing.json"
    calibration = read_json(calibration_path) if calibration_path.is_file() else {}
    atomic_json(args.out / "screen_timing.json", {
        "identity": identity, "total_run_wall_seconds": round(time.monotonic() - started, 3),
        "classification": read_json(args.out / "classification_timing.json"),
        "profiles": read_json(args.out / "profile_timing.json"),
        "packages": read_json(args.out / "package_timing.json"),
        "calibration": calibration if calibration.get("identity") == identity else None,
        "phase_wall_seconds_across_attempts": history,
        "classification_call_count": sum(len(row["metrics"]) for row in labels),
        "profile_call_count": sum(len(row.get("metrics", ())) for row in profiles.values()),
        "package_call_count": sum(len(row["metrics"]) for row in checked),
        "classification_sum_per_file_seconds": round(sum(row["seconds"] for row in labels), 3),
        "package_sum_per_proposal_seconds": round(sum(row["seconds"] for row in checked), 3),
        "selected": len(selected), "checked_proposals": len(checked),
    })
    print(f"Completed {len(labels)} classifications, {len(checked)} package reviews, {len(selected)} selected", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--model", default="Qwen3.5-27B")
    parser.add_argument("--endpoint", default="http://127.0.0.1:8000/v1")
    parser.add_argument("--opencode-bin", help="path to the local OpenCode v2 binary")
    parser.add_argument("--sources-only", action="store_true", help="score and group public sources without task templates")
    parser.add_argument("--workers", type=int, default=12)
    parser.add_argument("--calibration", type=int, default=0, metavar="FILES")
    parser.add_argument("--candidates", type=int, default=120, help="0 checks every eligible anchor/template candidate")
    parser.add_argument("--select", type=int, default=30)
    args = parser.parse_args()
    if min(args.workers, args.select) <= 0 or args.candidates < 0 or not 0 <= args.calibration <= EXPECTED:
        parser.error("invalid run sizes")
    if args.sources_only and args.calibration:
        parser.error("--sources-only runs the complete source inventory")
    args.out = args.out.resolve(strict=True)
    try:
        with (args.out / ".screen.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            run(args)
    except (ValueError, OSError, RuntimeError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
