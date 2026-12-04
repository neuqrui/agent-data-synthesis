#!/usr/bin/env python3
"""Synthesize reviewed tasks, collect scored rollouts, or audit scores and task integrity."""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from itertools import islice, zip_longest
from pathlib import Path
from tempfile import mkdtemp
from types import SimpleNamespace
from urllib.parse import urlsplit
from uuid import uuid4

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OFFICE = HERE.parent / "office-task-pipeline"
MCP = HERE.parent / "mcp-world-pipeline"
sys.path[:0] = [str(OFFICE), str(MCP)]

import generate_batch
import infer
from export_trajectories import export_one
from pipeline import MCP_SYNTH_IMAGE, RUNTIME_IMAGE, SYNTH_IMAGE, check_endpoint, credential_env, seed_files
from review import REVIEW_ERRORS, audit_rollout, inventory, review_task
from verifier_check import numeric, read_json, write_json

ID_PATTERN = r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,179}"


def stable_id(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(ID_PATTERN, value):
        raise ValueError(f"Unsafe task or world ID: {value!r}")
    return value


def rows(path: Path):
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            if line.strip():
                yield json.loads(line)


def write_rows(path: Path, values) -> None:
    temporary = path.with_suffix(".tmp")
    with temporary.open("w", encoding="utf-8") as stream:
        for row in values:
            stream.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")
    temporary.replace(path)


def digest(value: dict) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def path_in_run(root: Path, path: str) -> Path:
    root = root.resolve()
    relative = Path(path)
    resolved = (root / relative).resolve()
    if relative.is_absolute() or not resolved.is_relative_to(root):
        raise ValueError(f"Manifest path escapes run directory: {path}")
    return resolved


def frozen_config(path: Path, config: dict) -> None:
    if path.exists():
        previous = read_json(path)
        changes = sorted(k for k in previous.keys() | config.keys() if previous.get(k) != config.get(k))
        if changes:
            raise ValueError(f"Use a new run directory to change {', '.join(changes)} in {path.name}")
    else:
        write_json(path, config)


def configure_api(args) -> None:
    args.base_url = args.base_url.rstrip("/")
    if args.max_tokens:
        os.environ["SYNTH_API_OUTPUT_TOKENS"] = str(args.max_tokens)
    if urlsplit(args.base_url).scheme == "https":
        if args.api_key_env:
            key = os.environ.get(args.api_key_env, "")
            if not key.strip():
                raise ValueError(f"Set the API key environment variable {args.api_key_env}")
            os.environ["SYNTH_API_KEY"] = key
        known_key = credential_env(args.base_url)
        if args.api_key_env or known_key is None or args.api_style != "openai":
            os.environ["SYNTH_API_BASE_URL"] = args.base_url
            os.environ["SYNTH_API_STYLE"] = args.api_style
            if not os.environ.get("SYNTH_API_KEY") and known_key:
                os.environ["SYNTH_API_KEY"] = os.environ.get(known_key, "")
    check_endpoint(args.base_url)


def model_config(args) -> dict:
    return {"model": args.model, "base_url": args.base_url, "api_style": args.api_style,
            "max_tokens": args.max_tokens}


def docker_preflight(kind: str) -> None:
    images = [SYNTH_IMAGE, RUNTIME_IMAGE] + ([MCP_SYNTH_IMAGE] if kind == "mcp" else [])
    for image in dict.fromkeys(images):
        result = subprocess.run(["docker", "image", "inspect", image], capture_output=True, check=False)
        if result.returncode:
            raise RuntimeError(f"Docker cannot find {image}. Prepare the images described in README.md.")
    info = subprocess.run(["docker", "info", "--format", "{{json .SecurityOptions}}"],
                          capture_output=True, text=True, check=True)
    if "rootless" not in info.stdout:
        os.environ.setdefault("SYNTH_DOCKER_USER", f"{os.getuid()}:{os.getgid()}")


def office_sources(args):
    seen = set()
    for row in rows(args.packages):
        key = row["id"]
        if not re.fullmatch(r"[0-9a-f]{20}", key) or key in seen:
            raise ValueError(f"Invalid or duplicate Office source ID: {key!r}")
        seen.add(key)
        yield key, row


def mcp_sources(args, synthesis: Path):
    import yaml

    from build_worlds import build_one_world_agent, build_one_world_fast, generate_scenario_seeds
    from llm_client import EndpointPool
    from retrieve_world_files import load_approved_packages

    packages = load_approved_packages(args.packages)
    if not packages:
        raise ValueError(f"No usable MCP reference attachments in {args.packages}")
    profiles = yaml.safe_load(args.profiles.read_text(encoding="utf-8"))["worlds"]
    profiles = profiles[:min(args.world_count, args.count)]
    if not profiles:
        raise ValueError("The MCP profiles file contains no worlds.")
    world_ids = [stable_id(profile["world_id"]) for profile in profiles]
    if len(world_ids) != len(set(world_ids)):
        raise ValueError("MCP world IDs must be unique.")
    n_seeds = math.ceil(args.max_candidates / len(profiles)) + 2
    worlds = synthesis / "worlds"
    worlds.mkdir(exist_ok=True)
    pool = EndpointPool([args.base_url], rpm_limit=args.rpm_limit)

    def prepare(profile):
        world = worlds / stable_id(profile["world_id"])
        shared = dict(model=args.model, packages=packages, num_seeds=n_seeds)
        try:
            build_one_world_fast(profile, worlds, pool, **shared, reasoning_effort="medium",
                                 seed_reasoning_effort="medium")
        except REVIEW_ERRORS as exc:
            print(f"{world.name}: fast world build failed ({exc})", flush=True)
        ready = all((world / name).is_file() for name in
                    ("world_manifest.json", "world_digest.md", "scenario_seeds.json"))
        if not ready:
            try:
                build_one_world_agent(
                    profile, worlds, pool, **shared, timeout=args.timeout,
                    max_tokens=args.max_tokens or 16384, offline=urlsplit(args.base_url).scheme != "https",
                    reasoning_effort="medium", seed_reasoning_effort="medium",
                )
            except REVIEW_ERRORS as exc:
                print(f"{world.name}: Agent world build failed ({exc})", flush=True)
        if not all((world / name).is_file() for name in
                   ("world_manifest.json", "world_digest.md", "scenario_seeds.json")):
            return []
        scenarios = read_json(world / "scenario_seeds.json").get("seeds", [])
        if len(scenarios) < n_seeds:
            try:
                scenarios = generate_scenario_seeds(
                    world, pool, model=args.model, api_key=None, num_seeds=n_seeds - len(scenarios),
                    reasoning_effort="medium", existing_seeds=scenarios,
                )
            except REVIEW_ERRORS as exc:
                print(f"{world.name}: scenario refill failed ({exc})", flush=True)
        result = []
        seen = set()
        for scenario in scenarios:
            seed = str(scenario.get("seed_id") or scenario.get("slug") or "")
            if seed and seed not in seen:
                seen.add(seed)
                key = f"{world.name}--{hashlib.sha256(seed.encode()).hexdigest()[:16]}"
                result.append((stable_id(key), (world, scenario, pool)))
        return result

    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        world_seeds = list(executor.map(prepare, profiles))
    return (entry for group in zip_longest(*world_seeds) for entry in group if entry is not None)


def author(args, source_id: str, source, raw: Path):
    if args.route == "office":
        run = raw / source_id
        task = run / "harbor_task"
        if not (task / "task.toml").is_file():
            seed_files(source, args.packages)
            flags = SimpleNamespace(packages=args.packages, model=args.model, classify_only=False, check=False,
                                    checker_model=None, checker_base_url=None, timeout=args.timeout)
            row = generate_batch.process_package(raw, flags, source, args.base_url)
            if row["status"] in {"no_fit", "no_file"}:
                return None, {}
            if row["status"] != "generated":
                raise RuntimeError(f"Office generation failed; see {run / 'generate.log'}")
        evidence = {
            name: path for name, path in {
                "design_brief.md": run / "stage1/outputs/design_brief.md",
                "reference_solution": run / "stage2/outputs/completed_work",
            }.items() if path.exists() and (not path.is_dir() or any(path.iterdir()))
        }
        return task, evidence

    from synth_tasks import author_tasks_for_world_fast, extract_file_ground_truth

    world, scenario, pool = source
    hard = scenario.get("requires_file_analysis") or "reference_files" in (scenario.get("target_environments") or [])
    truth = extract_file_ground_truth(
        world, [scenario], pool, model=args.model, api_key=None, reasoning_effort="medium",
    ) if hard else ""
    tasks = author_tasks_for_world_fast(
        world_dir=world, scenarios=[scenario], pool=pool, model=args.model, api_key=None,
        out_root=raw, reasoning_effort="medium", file_ground_truth=truth,
    )
    return (tasks[0] if tasks else None), {}


def synthesize(args) -> int:
    run = args.run_dir
    stage = run / "synthesis"
    stage.mkdir(exist_ok=True)
    if not args.packages.is_file():
        raise ValueError(f"Seed package manifest is missing: {args.packages}")
    with args.packages.open("rb") as stream:
        package_digest = hashlib.file_digest(stream, "sha256").hexdigest()
    config = {**model_config(args), "route": args.route, "count": args.count,
              "packages": str(args.packages), "packages_sha256": package_digest}
    if args.route == "mcp":
        config.update(world_count=args.world_count, profiles_sha256=hashlib.sha256(args.profiles.read_bytes()).hexdigest())
    frozen_config(stage / "config.json", config)
    approved_path = stage / "approved_tasks.jsonl"
    approved = list(rows(approved_path)) if approved_path.is_file() else []
    for row in approved:
        checked_task(run, row)
    if len(approved) == args.count:
        print(f"Already approved {len(approved)} tasks → {approved_path}")
        return 0

    docker_preflight(args.route)
    if args.route == "office":
        subprocess.run(["bash", str(ROOT / "scripts/setup-upstream.sh")], check=True)
    sources = iter(office_sources(args) if args.route == "office" else mcp_sources(args, stage))
    accepted_ids = {row["task_id"] for row in approved}
    accepted_sources = {row["source_id"] for row in approved}
    tasks_dir = stage / "tasks"
    tasks_dir.mkdir(exist_ok=True)
    candidates_dir = stage / "candidates"
    candidates_dir.mkdir(exist_ok=True)

    def generate_and_check(entry):
        source_id, source = entry
        directory = candidates_dir / source_id
        directory.mkdir(exist_ok=True)
        seen = directory / "result.json"
        if seen.is_file():
            old = read_json(seen)
            if old["status"] in {"APPROVED", "NEEDS_REVIEW", "REJECTED"}:
                return old
        job = Path(mkdtemp(prefix="review-", dir=directory))
        result = {"source_id": source_id, "kind": args.route}
        try:
            authored = directory / "authored.json"
            if authored.is_file():
                saved = read_json(authored)
                task = path_in_run(run, saved["task"])
                evidence = {name: path_in_run(run, path) for name, path in saved["evidence"].items()}
            else:
                task, evidence = author(args, source_id, source, directory / "raw")
                if task is not None:
                    write_json(authored, {
                        "task": str(task.relative_to(run)),
                        "evidence": {name: str(path.relative_to(run)) for name, path in evidence.items()},
                    })
            if task is None:
                result.update(status="REJECTED", reason="The author did not produce an admissible task")
            else:
                key = stable_id(infer.task_key(task))
                result.update(task_id=key, **review_task(task, args.route, key, job, args, evidence))
                if result["status"] == "APPROVED":
                    candidate = job / "agent/outputs/task"
                    result["candidate"] = str(candidate.relative_to(run))
                    result["task_sha256"] = digest(inventory(candidate))
        except REVIEW_ERRORS + (SystemExit,) as exc:
            result.update(status="ERROR", reason=str(exc))
        result["review_dir"] = str(job.relative_to(run))
        write_json(seen, result)
        print(f"{source_id}: {result['status']}", flush=True)
        return result

    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        limited = islice(sources, args.max_candidates)
        remaining = (entry for entry in limited if entry[0] not in accepted_sources)
        while len(approved) < args.count:
            batch = list(islice(remaining, min(args.workers, args.count - len(approved))))
            if not batch:
                break
            for result in executor.map(generate_and_check, batch):
                if result["status"] != "APPROVED" or result["task_id"] in accepted_ids:
                    continue
                key = result["task_id"]
                source = path_in_run(run, result["candidate"])
                released = tasks_dir / key
                if not released.exists():
                    staged = tasks_dir / f".{key}-{uuid4().hex}"
                    shutil.copytree(source, staged)
                    staged.replace(released)
                if digest(inventory(released)) != result["task_sha256"]:
                    raise ValueError(f"Published task disagrees with its approved candidate: {key}")
                approved.append({
                    "task_id": key, "kind": args.route, "source_id": result["source_id"],
                    "task": str(released.relative_to(run)), "task_sha256": result["task_sha256"],
                    "review_dir": result["review_dir"],
                })
                accepted_ids.add(key)
                write_rows(approved_path, approved)
    write_rows(approved_path, approved)
    print(f"Approved {len(approved)}/{args.count} tasks → {approved_path}", flush=True)
    return 0 if len(approved) == args.count else 1


def checked_task(run: Path, row: dict) -> Path:
    task = path_in_run(run, row["task"])
    if stable_id(row["task_id"]) != infer.task_key(task):
        raise ValueError(f"Task identity differs from manifest: {row['task_id']}")
    if digest(inventory(task)) != row["task_sha256"]:
        raise ValueError(f"Task files changed after review: {row['task_id']}")
    return task


def inference_stage(run: Path, rerun: bool) -> Path:
    return run / ("inference-rerun" if rerun else "inference")


def infer_tasks(args) -> int:
    run = args.run_dir
    synthesis = run / "synthesis"
    config = read_json(synthesis / "config.json")
    index = run / "audit/rerun_tasks.jsonl" if args.rerun_audit else synthesis / "approved_tasks.jsonl"
    selected = list(rows(index))
    if not selected:
        raise ValueError(f"No tasks to infer in {index}")
    if not args.rerun_audit and len(selected) != config["count"]:
        raise ValueError("The approved batch is short of its target; complete synthesis first.")
    if config["model"] == args.model:
        raise ValueError("Select an inference model different from the synthesis model.")
    tasks = [(row, checked_task(run, row)) for row in selected]
    docker_preflight(config["route"])
    if config["route"] == "office":
        subprocess.run(["bash", str(ROOT / "scripts/setup-upstream.sh")], check=True)
    stage = inference_stage(run, args.rerun_audit)
    stage.mkdir(exist_ok=True)
    frozen_config(stage / "config.json", {**model_config(args), "source": str(index.relative_to(run)),
                                         "tasks_sha256": digest(selected), "temperature": args.temperature})
    (stage / "summary.json").unlink(missing_ok=True)
    model, context = infer.probe_endpoint_model(args.base_url, args.model)
    overrides = infer.sampling_overrides(
        max_tokens=args.max_tokens, context_len=context, temperature=args.temperature,
        enable_thinking=None, reasoning_effort=None,
    )
    root = stage / "rollouts"
    flags = SimpleNamespace(output=root, model=model, base_url=args.base_url, force=False,
                            max_tokens=args.max_tokens, temperature=args.temperature,
                            enable_thinking=False, disable_thinking=False, reasoning_effort=None,
                            timeout=args.timeout, verify=True, harness="opencode",
                            offline=urlsplit(args.base_url).scheme != "https")

    def solve(entry):
        row, task = entry
        current = root / row["task_id"]
        marker = current / "manifest.json"
        if marker.is_file():
            manifest = read_json(marker)
            verification = manifest.get("programmatic_verification") or {}
            if manifest.get("status") == "completed" and numeric(verification.get("partial_credit")):
                try:
                    if export_one(current, include_agents_md=True)[1].get("messages"):
                        return None
                except REVIEW_ERRORS:
                    pass
        if current.exists():
            archive = stage / "attempts"
            archive.mkdir(exist_ok=True)
            current.replace(archive / f"{row['task_id']}-{uuid4().hex}")
        try:
            infer.run_task(task, flags, overrides)
        except REVIEW_ERRORS + (SystemExit,) as exc:
            return str(exc)
        return None

    totals = {"runs": len(tasks), "scored": 0, "with_trajectory": 0}
    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        results_tmp = stage / "results.tmp"
        trajectories_tmp = stage / "trajectories.tmp"
        with results_tmp.open("w", encoding="utf-8") as results, trajectories_tmp.open("w", encoding="utf-8") as trajs:
            for (row, _), failure in zip(tasks, executor.map(solve, tasks), strict=True):
                current = root / row["task_id"]
                index_row = {"task_id": row["task_id"], "status": "failed", "reward": None}
                trajectory = {"messages": []}
                try:
                    if failure:
                        raise RuntimeError(failure)
                    index_row, trajectory = export_one(current, include_agents_md=True)
                except REVIEW_ERRORS as exc:
                    index_row["error"] = str(exc)
                index_row["run_dir"] = str(current.relative_to(run))
                index_row["task_sha256"] = row["task_sha256"]
                index_row.pop("task_dir", None)
                totals["scored"] += numeric(index_row.get("reward")) and index_row["status"] == "completed"
                totals["with_trajectory"] += bool(trajectory.get("messages"))
                results.write(json.dumps(index_row, ensure_ascii=False) + "\n")
                trajs.write(json.dumps({**trajectory, **index_row}, ensure_ascii=False) + "\n")
    results_tmp.replace(stage / "results.jsonl")
    trajectories_tmp.replace(stage / "trajectories.jsonl")
    write_rows(stage / "tasks.jsonl", selected)
    write_json(stage / "summary.json", totals)
    print(json.dumps(totals), flush=True)
    return 0 if totals["scored"] == totals["runs"] and totals["with_trajectory"] == totals["runs"] else 1


def audit(args) -> int:
    run = args.run_dir
    inference = inference_stage(run, args.rerun_audit)
    if not (inference / "summary.json").is_file():
        raise ValueError("Stage 2 must export its results before audit.")
    selected = {row["task_id"]: row for row in rows(inference / "tasks.jsonl")}
    stage = run / ("audit-rerun" if args.rerun_audit else "audit")
    stage.mkdir(exist_ok=True)
    frozen_config(stage / "config.json", model_config(args))
    (stage / "summary.json").unlink(missing_ok=True)
    docker_preflight(read_json(run / "synthesis/config.json")["route"])
    revision_root = stage / "repaired_tasks"
    revision_root.mkdir(exist_ok=True)
    reviews = stage / "reviews"
    reviews.mkdir(exist_ok=True)
    excluded = set(args.exclude_ids.read_text(encoding="utf-8").split()) if args.exclude_ids else set()

    def check(entry):
        row, trajectory = entry
        key = stable_id(row["task_id"])
        task_row = selected[key]
        if trajectory["task_id"] != key or row["task_sha256"] != task_row["task_sha256"]:
            raise ValueError(f"Rollout and approved task do not match: {key}")
        task = checked_task(run, task_row)
        rollout = path_in_run(run, row["run_dir"])
        if rollout != inference / "rollouts" / key:
            raise ValueError(f"Unexpected rollout directory for {key}")
        directory = reviews / key
        directory.mkdir(exist_ok=True)
        result_path = directory / "result.json"
        signature = digest({"row": row, "trajectory": trajectory})
        if result_path.is_file():
            old = read_json(result_path)
            if old.get("signature") == signature and old["status"] != "NEEDS_REVIEW":
                return old, trajectory
        job = Path(mkdtemp(prefix="attempt-", dir=directory))
        result = audit_rollout(task, task_row["kind"], key, row, trajectory, rollout, job, args)
        result["signature"] = signature
        result["review_dir"] = str(job.relative_to(run))
        if result["status"] in {"RERUN_REQUIRED", "PATCHED_REPLAYED", "FLAGGED"} and result.get("changed_files"):
            candidate = job / "agent/outputs/task"
            revision_digest = digest(inventory(candidate))
            revision = revision_root / revision_digest[:16] / key
            revision.parent.mkdir(exist_ok=True)
            if not revision.exists():
                staged = revision.parent / f".{key}-{uuid4().hex}"
                shutil.copytree(candidate, staged)
                staged.replace(revision)
            if revision_digest != digest(inventory(revision)):
                raise ValueError(f"Refusing to overwrite a different task revision: {key}")
            result["revision"] = {**task_row, "task": str(revision.relative_to(run)),
                                  "task_sha256": revision_digest, "review_dir": result["review_dir"]}
        write_json(result_path, result)
        print(f"{key}: {result['status']}", flush=True)
        return result, trajectory

    audited = []
    rerun = []
    counts = {}
    exported = 0
    pairs = zip(rows(inference / "results.jsonl"), rows(inference / "trajectories.jsonl"), strict=True)
    training = stage / "audited_trajectories.tmp"
    with ThreadPoolExecutor(max_workers=args.workers) as executor, training.open("w", encoding="utf-8") as stream:
        while batch := list(islice(pairs, args.workers)):
            for result, trajectory in executor.map(check, batch):
                audited.append(result)
                status = result["status"]
                counts[status] = counts.get(status, 0) + 1
                if status == "RERUN_REQUIRED":
                    rerun.append(result["revision"])
                if result["eligible"] and result["reward"] >= args.min_reward and result["task_id"] not in excluded:
                    approved = {**trajectory, "recorded_reward": result["recorded_reward"], "reward": result["reward"],
                                "all_passed": result["all_passed"], "audit_status": status,
                                "audit_task": (result.get("revision") or selected[result["task_id"]])["task"]}
                    if status == "PATCHED_REPLAYED":
                        for field in ("passed_count", "total_count"):
                            approved[field] = result["after"].get(field)
                    stream.write(json.dumps(approved, ensure_ascii=False) + "\n")
                    exported += 1
    training.replace(stage / "audited_trajectories.jsonl")
    write_rows(stage / "audit_results.jsonl", audited)
    write_rows(stage / "rerun_tasks.jsonl", rerun)
    write_json(stage / "summary.json", {"status_counts": counts, "training_trajectories": exported})
    print(json.dumps({"status_counts": counts, "training_trajectories": exported}), flush=True)
    return 0


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(description=__doc__)
    phases = root.add_subparsers(dest="phase", metavar="STAGE", required=True)
    for name, handler, description in (
        ("synthesize", synthesize, "Generate and review a target number of Office or MCP tasks"),
        ("infer", infer_tasks, "Run a separate model on the approved tasks and export scored trajectories"),
        ("audit", audit, "Audit trajectories and scores with the shared Agent, replaying supported fixes"),
    ):
        phase = phases.add_parser(name, help=description, description=description)
        phase.set_defaults(handler=handler)
        phase.add_argument("--run-dir", type=lambda p: Path(p).resolve(), required=True)
        phase.add_argument("--model", required=True, help="Exact model ID used in this stage")
        phase.add_argument("--base-url", required=True, help="OpenAI-compatible API base URL")
        phase.add_argument("--api-key-env", help="Name of the environment variable holding the hosted API key")
        phase.add_argument("--api-style", choices=("openai", "glm", "vllm"), default="openai",
                           help="Optional provider-specific thinking payload on hosted APIs")
        phase.add_argument("--workers", type=int, default=2)
        phase.add_argument("--timeout", type=int, default=3600, help="Time limit in seconds for each Agent call")
        phase.add_argument("--max-tokens", type=int, help="Override Agent output token budget for this stage")
        if name != "synthesize":
            phase.add_argument("--rerun-audit", action="store_true", help="Use the separate run of repaired tasks")
        if name == "synthesize":
            phase.add_argument("--route", choices=("office", "mcp"), required=True)
            phase.add_argument("--count", type=int, required=True, help="Number of approved tasks to publish")
            phase.add_argument("--max-candidates", type=int, help="Cap on candidate tasks inspected (default: 3 × count)")
            phase.add_argument("--packages", type=lambda p: Path(p).resolve(),
                               default=ROOT / "datasets/seed-screen/source_packages.jsonl")
            phase.add_argument("--profiles", type=Path, default=MCP / "company_profiles.yaml")
            phase.add_argument("--world-count", type=int, default=25, help="Maximum number of new MCP worlds")
            phase.add_argument("--rpm-limit", type=float, default=0, help="Rate cap for MCP direct API calls")
        elif name == "infer":
            phase.add_argument("--temperature", type=float)
        else:
            phase.add_argument("--min-reward", type=float, default=1.0, help="Minimum audited score for the SFT export")
            phase.add_argument("--exclude-ids", type=Path, help="One holdout task ID per line, excluded from SFT export")
    return root


def main() -> int:
    options = parser()
    args = options.parse_args()
    if min(args.workers, args.timeout, args.max_tokens or 1) <= 0 or args.max_tokens == 0:
        options.error("workers, timeout and max-tokens must be positive")
    if args.phase == "synthesize":
        args.max_candidates = args.max_candidates if args.max_candidates is not None else 3 * args.count
        if args.count <= 0 or args.world_count <= 0 or args.max_candidates < args.count or args.rpm_limit < 0:
            options.error("count and world-count must be positive, max-candidates >= count, and rpm-limit >= 0")
    elif args.phase == "audit" and not numeric(args.min_reward):
        options.error("min-reward must be between 0 and 1")
    elif args.phase == "infer" and args.temperature is not None and not 0 <= args.temperature <= 2:
        options.error("temperature must be between 0 and 2")
    try:
        configure_api(args)
        args.run_dir.mkdir(parents=True, exist_ok=True)
        with (args.run_dir / ".workflow.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return args.handler(args)
    except ModuleNotFoundError as exc:
        print(f"Missing dependency ({exc}). For MCP install requirements from data-synthesis/workflow/requirements.txt.",
              file=sys.stderr)
        return 2
    except BlockingIOError:
        print(f"Another workflow command is active in {args.run_dir}", file=sys.stderr)
        return 2
    except REVIEW_ERRORS as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
