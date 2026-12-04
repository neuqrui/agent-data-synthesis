"""Shared Agent review and isolated verifier replay for Office and MCP tasks."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit
from uuid import uuid4

from office_verifier import validate_assertions_spec
from pipeline import MCP_SYNTH_IMAGE, _docker_rm_force, run_opencode, run_static_findings
from verifier_check import Example, fingerprint, mount, mutated_file, numeric, read_json, score, write_json

HERE = Path(__file__).resolve().parent
MCP = HERE.parent / "mcp-world-pipeline"
COVERAGE = {"inputs", "solvability", "delivery", "scoring", "leakage"}
AUDIT_CATEGORIES = {
    "no_op_credit", "false_positive", "false_negative", "protected_state",
    "reward_weighting", "task_mismatch", "broken_environment", "answer_leakage",
    "trajectory_hack", "runtime_error",
}
OFFICE_SCORING = {"tests/assertions.json", "tests/rubric.md", "tests/deliverable_shape.md"}
MCP_SCORING = {"tests/verify.py"}
DATA_SUFFIXES = {".json", ".jsonl", ".sqlite", ".db", ".md", ".txt", ".csv", ".tsv", ".xlsx",
                 ".xls", ".ods", ".pdf", ".docx", ".xml", ".yaml", ".yml"}
REVIEW_ERRORS = (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.SubprocessError)


def inventory(path: Path) -> dict[str, str]:
    """Hash regular files and reject links and special files in Agent evidence."""
    if not path.is_dir() or path.is_symlink():
        raise ValueError(f"Not a regular directory: {path}")
    for child in path.rglob("*"):
        if child.is_symlink() or not (child.is_file() or child.is_dir()):
            raise ValueError(f"Unexpected non-regular file: {child.relative_to(path)}")
    return fingerprint(path)


def changed_files(original: dict, candidate: Path, kind: str) -> list[str]:
    revised = inventory(candidate)
    changes = sorted(name for name in original.keys() | revised.keys() if original.get(name) != revised.get(name))
    scoring = OFFICE_SCORING if kind == "office" else MCP_SCORING
    for name in changes:
        path = Path(name)
        if name == "instruction.md" or name in scoring:
            continue
        if path.parts[0] == "environment" and path.suffix.lower() in DATA_SUFFIXES:
            if path.name not in {"mcp_config.json", "world_manifest.json"}:
                continue
        raise ValueError(f"Task review cannot change shared code or routing: {name}")
    return changes


def parse_report(path: Path, *, audit: bool) -> dict:
    if path.is_symlink() or not path.is_file():
        raise ValueError("review.json must be a regular file")
    row = read_json(path)
    if row.get("status") not in {"PASS", "PATCHED", "NEEDS_REVIEW"}:
        raise ValueError("Invalid review status")
    if not isinstance(row.get("summary"), str) or not row["summary"].strip():
        raise ValueError("Missing review summary")
    if not isinstance(row.get("findings"), list):
        raise ValueError("Missing review findings")
    for item in row["findings"]:
        if not isinstance(item, dict) or any(
            not isinstance(item.get(key), str) or not item[key].strip()
            for key in ("category", "evidence", "change")
        ):
            raise ValueError("A review finding must contain category, evidence and change")
        if audit and item["category"] not in AUDIT_CATEGORIES:
            raise ValueError(f"Unknown audit category: {item['category']}")
    if audit:
        valid = row.get("trajectory_valid")
        if "trajectory_valid" not in row or (valid is not None and type(valid) is not bool):
            raise ValueError("trajectory_valid must be true, false or null")
        if row.get("expected_reward_change") not in {"increase", "decrease", "unchanged"}:
            raise ValueError("Missing expected_reward_change")
    elif row["status"] != "NEEDS_REVIEW":
        coverage = row.get("coverage")
        if not isinstance(coverage, dict) or not COVERAGE <= coverage.keys() or any(
            not isinstance(coverage[k], str) or not coverage[k].strip() for k in COVERAGE
        ):
            raise ValueError("Task review must cover inputs, solvability, delivery, scoring and leakage")
    return row


def isolated_mcp_gate(task: Path) -> None:
    name = f"workflow-gate-{uuid4().hex[:12]}"
    cmd = [
        "docker", "run", "--rm", "--name", name, "--read-only", "--network", "none",
        "--cap-drop", "ALL", "--security-opt", "no-new-privileges", "--pids-limit", "64",
        "--memory", "1024m", "--tmpfs", "/tmp:size=128m", "-e", "PYTHONDONTWRITEBYTECODE=1",
        "-e", "LOGURU_LEVEL=CRITICAL", "--entrypoint", "python3",
        *mount(task, "/task"), *mount(MCP, "/opt/mcp_pipe"),
        *mount(MCP / "adapters", "/opt/mcp_adapters"), MCP_SYNTH_IMAGE,
        "/opt/mcp_pipe/env_registry/pool_cli.py", "gate-check", "/task",
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=150, check=False)
    except subprocess.TimeoutExpired:
        _docker_rm_force(name)
        raise
    if result.returncode or "GATE_CHECK_OK" not in result.stdout:
        raise ValueError(f"MCP gate rejected the package: {(result.stderr or result.stdout)[-1600:]}")


def validate_task(task: Path, kind: str, key: str, job: Path, gold: Path | None = None) -> dict:
    from infer import is_deterministic_mcp_task

    inventory(task)
    for name in ("task.toml", "instruction.md", "tests/verify.py"):
        path = task / name
        if not path.is_file() or not path.read_text(encoding="utf-8").strip():
            raise ValueError(f"Task is missing {name}")
    if not (task / "environment").is_dir():
        raise ValueError("Task is missing its initial environment")
    if is_deterministic_mcp_task(task) != (kind == "mcp"):
        raise ValueError("Task type and verifier do not match")
    example = Example(key, task, job, None)
    if kind == "office":
        spec = read_json(example.verifier)
        errors = validate_assertions_spec(spec)
        if errors:
            raise ValueError("Invalid Office assertions: " + "; ".join(errors))
        for path in ("tests/rubric.md", "tests/deliverable_shape.md"):
            if not (task / path).read_text(encoding="utf-8").strip():
                raise ValueError(f"Empty {path}")
        with TemporaryDirectory(prefix="office-static-", dir=job) as tmp:
            layout = Path(tmp)
            shutil.copyfile(task / "instruction.md", layout / "prompt.md")
            for name in ("rubric.md", "deliverable_shape.md", "assertions.json"):
                shutil.copyfile(task / "tests" / name, layout / name)
            refs = task / "environment/reference_files"
            if refs.is_dir():
                shutil.copytree(refs, layout / "reference_files", copy_function=os.link)
            findings = run_static_findings(layout)
            if findings:
                raise ValueError("Office static checks failed: " + " | ".join(
                    item["evidence"] for item in findings[:8]
                ))
    else:
        if (task / "environment/patch.py").exists():
            raise ValueError("MCP task must ship the baked state without patch.py")
        if not (task / "environment/world_manifest.json").is_file():
            raise ValueError("MCP world manifest is missing")
        config = read_json(task / "environment/mcp_config.json")
        if not (config.get("servers") if "servers" in config else config):
            raise ValueError("MCP task has no tools configured")
        isolated_mcp_gate(task)

    work = job / "empty"
    deliveries = work / "deliveries"
    deliveries.mkdir(parents=True, exist_ok=True)
    initial = task / "environment" if example.mcp else None
    zero = score(example, example.verifier, deliveries, initial, work)
    if zero["reward"] != 0 or zero["all_passed"] is not False:
        raise ValueError(f"Fresh task must score 0 and fail: {zero}")
    report = {"noop": zero}
    if gold is not None:
        if not inventory(gold):
            raise ValueError("The reviewer supplied an empty Office reference solution")
        positive = score(example, example.verifier, gold, None, work)
        if positive["reward"] != 1 or positive["all_passed"] is not True:
            raise ValueError(f"The Office reference solution must fully pass: {positive}")
        report["reference_solution"] = positive
    return report


def run_review(job: Path, sources: dict[str, Path], args, prompt: str, feedback: str | None) -> dict:
    work = job / "agent"
    inputs = work / "inputs"
    inputs.mkdir(parents=True, exist_ok=True)
    mounts = []
    for name, source in sources.items():
        if source.is_symlink():
            raise ValueError(f"Reviewer input must not be a symlink: {name}")
        placeholder = inputs / name
        if source.is_dir():
            placeholder.mkdir(exist_ok=True)
        else:
            placeholder.touch()
        mounts.extend(mount(source, f"/work/inputs/{name}"))
    report = work / "outputs/review.json"
    report.unlink(missing_ok=True)
    if feedback:
        prompt += "\n\nThe independent validation rejected the previous edit. Address this result:\n" + feedback
    run_opencode(
        work, prompt, args.model, args.timeout, job / ("retry-logs" if feedback else "logs"),
        base_url=args.base_url, stage_name="workflow-review",
        extra_mounts=tuple(mounts),
        system_prompt="You are an independent reviewer. Use the supplied evidence and write the requested review and edits.",
        offline=urlsplit(args.base_url).scheme != "https",
        model_overrides={"limit": {"output": args.max_tokens}} if args.max_tokens else None,
    )
    return parse_report(report, audit=prompt.startswith("# Audit"))


def review_task(original: Path, kind: str, key: str, job: Path, args, evidence: dict[str, Path]) -> dict:
    original_files = inventory(original)
    candidate = job / "agent/outputs/task"
    shutil.copytree(original, candidate)
    write_json(job / "context.json", {"kind": kind, "task_id": key})
    sources = {"task": original, "context.json": job / "context.json", **evidence}
    prompt = (HERE / "prompts/task-review.md").read_text(encoding="utf-8")
    result = {"status": "ERROR"}
    feedback = None
    for _ in range(2):
        try:
            report = run_review(job, sources, args, prompt, feedback)
            result["status"] = "NEEDS_REVIEW"
            result["review"] = report
            if report["status"] == "NEEDS_REVIEW":
                return {**result, "reason": report["summary"]}
            changed = changed_files(original_files, candidate, kind)
            gold = candidate.parent / "reference_solution"
            edited_gold = gold.exists() or gold.is_symlink()
            if bool(changed or edited_gold) != (report["status"] == "PATCHED"):
                raise ValueError("Use PATCHED exactly when the task or reference solution was edited")
            gates = validate_task(
                candidate, kind, key, job,
                (gold if edited_gold else evidence.get("reference_solution")) if kind == "office" else None,
            )
            return {"status": "APPROVED", "review": report, "changed_files": changed, "gates": gates}
        except REVIEW_ERRORS as exc:
            feedback = str(exc)
    return {**result, "reason": feedback}


def audit_rollout(task: Path, kind: str, key: str, row: dict, trajectory: dict, run: Path, job: Path, args) -> dict:
    result = {"task_id": key, "recorded_reward": row.get("reward"), "status": "NEEDS_REVIEW",
              "eligible": False}
    if row.get("status") != "completed" or not numeric(row.get("reward")) or not trajectory.get("messages"):
        return {**result, "status": "NO_SCORE", "reason": row.get("error") or "Missing completed scored trajectory"}
    try:
        original = inventory(task)
        candidate = job / "agent/outputs/task"
        shutil.copytree(task, candidate)
        example = Example(key, task, run, row["reward"])
        empty = job / "empty"
        fresh = empty / "deliveries"
        fresh.mkdir(parents=True)
        deliveries = example.deliveries
        inventory(deliveries)
        state = example.state if example.mcp else None
        if state is not None:
            inventory(state)
        before = {}
        for case, fixture, fixture_state in (
            ("noop", fresh, task / "environment" if state else None), ("rollout", deliveries, state),
        ):
            try:
                before[case] = score(example, example.verifier, fixture, fixture_state, empty)
            except REVIEW_ERRORS as exc:
                before[case] = {"error": str(exc)}
        result["before"] = before
        write_json(job / "context.json", {"kind": kind, "task_id": key, "recorded": row,
                                          "original_replay": before})
        write_json(job / "trajectory.json", trajectory)
        sources = {"task": task, "context.json": job / "context.json", "trajectory.json": job / "trajectory.json",
                   "solver_deliveries": deliveries}
        if state is not None:
            sources["solver_mcp_state"] = state
        prompt = (HERE / "prompts/trajectory-audit.md").read_text(encoding="utf-8")
        feedback = None
        for _ in range(2):
            try:
                report = run_review(job, sources, args, prompt, feedback)
                result["review"] = report
                if report["status"] == "NEEDS_REVIEW":
                    return {**result, "reason": report["summary"]}
                changed = changed_files(original, candidate, kind)
                if bool(changed) != (report["status"] == "PATCHED"):
                    raise ValueError("Use PATCHED exactly when the task was edited")
                valid = report["trajectory_valid"]
                if valid is None:
                    raise ValueError("Uncertain trajectory validity requires NEEDS_REVIEW")
                if any(item["category"] == "trajectory_hack" for item in report["findings"]):
                    valid = False
                if not changed and any(item["category"] != "trajectory_hack" for item in report["findings"]):
                    raise ValueError("A scoring or task defect needs a patch or NEEDS_REVIEW")
                if changed:
                    gates = validate_task(candidate, kind, key, job)
                else:
                    noop = before["noop"]
                    if noop.get("reward") != 0 or noop.get("all_passed") is not False:
                        raise ValueError("Original verifier did not reproduce a zero-reward no-op")
                    gates = {"noop": noop}
                result.update(changed_files=changed, gates=gates)
                scoring = OFFICE_SCORING if kind == "office" else MCP_SCORING
                if set(changed) - scoring:
                    return {**result, "status": "RERUN_REQUIRED"}
                baseline = before["rollout"].get("reward")
                if not changed and (
                    baseline is None or abs(baseline - row["reward"]) > 1e-6
                    or before["rollout"]["all_passed"] != row.get("all_passed")
                ):
                    raise ValueError("Recorded reward differs from independent replay")
                amended = Example(key, candidate, run, row["reward"])
                after = score(amended, amended.verifier, deliveries, state, empty) if changed else before["rollout"]
                result["after"] = after
                if type(after["all_passed"]) is not bool or (
                    after["all_passed"] != (after["reward"] == 1)
                ):
                    raise ValueError("Full credit and all_passed disagree on the replayed rollout")
                if changed:
                    delta = after["reward"] - (row["reward"] if baseline is None else baseline)
                    direction = "decrease" if delta < -1e-6 else "increase" if delta > 1e-6 else "unchanged"
                    if report["expected_reward_change"] != direction:
                        raise ValueError(f"Replayed reward changed in direction {direction}")
                    if direction == "unchanged" and baseline is not None and before["noop"].get("reward") == 0:
                        counter = candidate.parent / "counterexample" / ("mcp_state" if state else "deliveries")
                        inventory(counter.parent)
                        inventory(counter)
                        mutated_file(state or deliveries, counter)
                        bad_deliveries, bad_state = (deliveries, counter) if state else (counter, None)
                        old_bad = score(example, example.verifier, bad_deliveries, bad_state, empty)
                        new_bad = score(amended, amended.verifier, bad_deliveries, bad_state, empty)
                        result["counterexample"] = {"before": old_bad, "after": new_bad}
                        if new_bad["reward"] >= min(after["reward"], old_bad["reward"]) - 1e-6:
                            raise ValueError("Patch did not improve discrimination on the near miss")
                return {**result, "status": ("PATCHED_REPLAYED" if changed else "PASS") if valid else "FLAGGED",
                        "eligible": valid, "reward": after["reward"], "all_passed": after["all_passed"]}
            except REVIEW_ERRORS as exc:
                feedback = str(exc)
        return {**result, "reason": feedback}
    except REVIEW_ERRORS as exc:
        return {**result, "reason": str(exc)}
