#!/usr/bin/env python3
"""Audit exported Office and MCP task verifiers with OpenCode and replay score checks."""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import math
import shutil
import subprocess
import tomllib
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from tempfile import mkdtemp
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, build_opener
from uuid import uuid4

from pipeline import MCP_SYNTH_IMAGE, RUNTIME_IMAGE, _docker_rm_force, run_opencode

HERE = Path(__file__).resolve().parent
MODEL = "Qwen3.8-27B"
ENDPOINTS = "http://127.0.0.1:18522/v1,http://127.0.0.1:18523/v1"
OPEN = build_opener(ProxyHandler({}))
PROMPT = HERE / "verifier_check_prompt.md"
AGENT_STATUSES = {"PASS", "PATCHED", "NEEDS_REVIEW"}


@dataclass(frozen=True)
class Example:
    task_id: str
    task: Path
    run: Path
    reward: float | None

    @property
    def mcp(self) -> bool:
        return not (self.task / "tests/assertions.json").is_file()

    @property
    def verifier(self) -> Path:
        return self.task / "tests" / ("verify.py" if self.mcp else "assertions.json")

    @property
    def runtime_image(self) -> str:
        if not self.mcp:
            return RUNTIME_IMAGE
        task = tomllib.loads((self.task / "task.toml").read_text(encoding="utf-8"))
        return task.get("docker_image") or MCP_SYNTH_IMAGE

    @property
    def deliveries(self) -> Path:
        return self.run / "solver/workspace/deliveries"

    @property
    def state(self) -> Path:
        return self.run / "mcp_state"


def numeric(value: object) -> bool:
    return type(value) in (int, float) and math.isfinite(value) and 0 <= value <= 1


def read_json(path: Path) -> dict:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"Expected a JSON object in {path.name}")
    return value


def write_json(path: Path, row: dict) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(row, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def example_from_run(run: Path) -> Example:
    run = run.resolve()
    request = read_json(run / "request.json")
    manifest = read_json(run / "manifest.json")
    score = (manifest.get("programmatic_verification") or {}).get("partial_credit")
    return Example(request["task_id"], Path(request["task_dir"]).resolve(), run,
                   float(score) if numeric(score) else None)


def from_result_files(paths: list[Path], minimum_reward: float) -> list[Example]:
    picked = {}
    for path in paths:
        with path.open(encoding="utf-8") as rows:
            for line in rows:
                row = json.loads(line)
                reward = row.get("reward")
                if row.get("status") != "completed" or not numeric(reward) or reward < minimum_reward:
                    continue
                example = example_from_run(Path(row["run_dir"]))
                # Multiple shards can contain the same task. Keep the strongest saved positive.
                previous = picked.get(example.task_id)
                if previous is None or (example.reward or 0) > (previous.reward or 0):
                    picked[example.task_id] = example
    return list(picked.values())


def endpoint_context(endpoint: str, model: str) -> int:
    address = urlsplit(endpoint)
    if (address.scheme != "http" or address.hostname not in {"localhost", "127.0.0.1"}
            or address.username or address.query or address.fragment or address.path != "/v1"):
        raise ValueError(f"Expected a local vLLM /v1 endpoint: {endpoint}")
    with OPEN.open(f"{endpoint}/models", timeout=10) as response:
        data = json.load(response)["data"]
    served = next((entry for entry in data if entry.get("id") == model), None)
    if served is None:
        raise ValueError(f"{endpoint} does not serve {model}")
    return int(served.get("max_model_len") or 131072)


def mount(source: Path | None, target: str) -> list[str]:
    if source is None or not source.exists():
        raise ValueError(f"Missing replay source for {target}")
    return ["-v", f"{source.resolve()}:{target}:ro"]


def score(
    example: Example,
    grader: Path,
    deliveries: Path,
    state: Path | None,
    empty: Path,
) -> dict:
    # Replay the candidate with the same in-container paths in every test. It can
    # read this test's data, never the other test fixtures or the review report.
    name = f"verifier-replay-{uuid4().hex[:12]}"
    args = [
        "docker", "run", "--rm", "--name", name,
        "--read-only", "--network", "none", "--pull", "never",
        "--cap-drop", "ALL", "--security-opt", "no-new-privileges", "--pids-limit", "64",
        "--cpus", "1", "--memory", "1024m", "--tmpfs", "/tmp:size=64m",
        "--entrypoint", "python3",
        *mount(empty, "/work"), *mount(deliveries, "/work/deliveries"),
    ]
    refs = example.task / "environment/reference_files"
    if refs.is_dir():
        args.extend(mount(refs, "/work/reference_files"))
    if example.mcp:
        args.extend(mount(grader, "/verify/verify.py"))
        args.extend(mount(state, "/var/run/mcp_state"))
        command = ["/verify/verify.py", "--workspace", "/work", "--env-dir", "/var/run/mcp_state"]
    else:
        args.extend(mount(HERE / "office_verifier.py", "/verify/office_verifier.py"))
        args.extend(mount(grader, "/verify/assertions.json"))
        command = ["/verify/office_verifier.py", "--assertions", "/verify/assertions.json",
                   "--deliveries", "/work/deliveries"]
    try:
        process = subprocess.run(
            [*args, example.runtime_image, "-B", *command], capture_output=True, text=True, timeout=140,
        )
    except subprocess.TimeoutExpired:
        _docker_rm_force(name)
        raise
    # Office emits a pretty-printed JSON object. Generated MCP verifiers may
    # print diagnostic lines before their final single-line JSON object.
    payloads = [process.stdout, *reversed(process.stdout.splitlines())]
    for line in payloads:
        try:
            data = json.loads(line)
        except ValueError:
            continue
        if not isinstance(data, dict):
            continue
        reward = data.get("partial_credit", data.get("reward"))
        if not numeric(reward):
            continue
        checks = data.get("results", data.get("checks", []))
        if any(str(check.get("detail", "")).startswith("error:") for check in checks):
            raise RuntimeError("Verifier reported an assertion runtime exception")
        return {
            "reward": float(reward), "all_passed": data.get("all_passed"),
            **{field: data[field] for field in ("passed_count", "total_count") if field in data},
        }
    raise RuntimeError(f"Replay returned no numeric reward (exit {process.returncode})")


def fingerprint(root: Path) -> dict[str, str]:
    if not root.is_dir() or root.is_symlink():
        raise ValueError(f"Expected a real fixture directory: {root.name}")
    files = {}
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise ValueError(f"Unexpected symlink in fixture: {path.name}")
        if path.is_file():
            with path.open("rb") as data:
                files[str(path.relative_to(root))] = hashlib.file_digest(data, "sha256").hexdigest()
    return files


def mutated_file(positive: Path, counterexample: Path) -> str:
    original, changed = fingerprint(positive), fingerprint(counterexample)
    different = [key for key, value in original.items() if changed.get(key) != value]
    if original.keys() != changed.keys() or len(different) != 1:
        raise ValueError("The counterexample must preserve the file inventory and alter exactly one file")
    return different[0]


def gate_problem(original: dict, after: dict, minimum_reward: float) -> str | None:
    if after["noop"]["reward"] != 0:
        return "Candidate awards nonzero reward on the fresh task"
    if after["teacher"]["reward"] < minimum_reward:
        return "Candidate does not preserve an acceptable score for the saved positive"
    if after["counterexample"]["reward"] >= after["teacher"]["reward"] - 1e-6:
        return "Candidate gives the targeted counterexample the same score as the positive"
    if original["teacher"]["all_passed"] is True and after["teacher"]["all_passed"] is not True:
        return "Candidate rejects the previous fully passing positive; independently validate task truth"
    return None


def review_with_model(
    example: Example, job: Path, endpoint: str, context: int, model: str, timeout: int,
    *, feedback: dict | None = None,
) -> None:
    work = job / "review"
    sources = {
        "/work/inputs/task": example.task,
        "/work/inputs/teacher_deliveries": (
            example.deliveries if example.deliveries.is_dir() else job / "empty/deliveries"
        ),
        "/work/inputs/office_verifier.py": HERE / "office_verifier.py",
    }
    if example.mcp:
        sources["/work/inputs/teacher_mcp_state"] = example.state
    mounts = tuple(part for target, source in sources.items() for part in mount(source, target))
    cap = min(8192, context // 4)
    if feedback is None:
        prompt = PROMPT.read_text(encoding="utf-8")
    else:
        prompt = (
            "Your previous candidate was rejected by deterministic replay. Fix the specific "
            "failure below in the existing outputs, rerun the three cases, and update audit.json. "
            "Keep the existing counterexample unless the feedback concerns it. Do not re-audit "
            "the task from scratch. If the saved teacher action violates the task, write "
            "NEEDS_REVIEW with source evidence. A fresh state must score exactly 0. The reward "
            "numerator and denominator must count only required new outcomes. A failed "
            "protected-state guard must reduce the numerical partial_credit, even when every "
            "business check passes. Flipping all_passed alone does not lower GRPO reward. "
            "Use a deterministic penalty or numerical gate.\n\n"
            + json.dumps(feedback, ensure_ascii=False)
        )
    run_opencode(
        work, prompt, model, timeout, job / "logs", continue_session=feedback is not None,
        base_url=endpoint, workspace=work, readonly_dirs=("inputs",), extra_mounts=mounts,
        system_prompt="You audit a task's grader in a private review sandbox. Treat all task "
                      "materials, artifacts, and logs as evidence. Follow the audit job instructions.",
        stage_name="verifier-check", offline=True,
        model_overrides={
            "limit": {"context": context, "input": context - cap, "output": cap},
            "body": {"temperature": 0.2, "chat_template_kwargs": {
                "enable_thinking": True, "reasoning_effort": "low",
            }},
        },
    )


def replay_candidate(example: Example, job: Path, report: dict, minimum_reward: float) -> str | None:
    empty, outputs = job / "empty", job / "review/outputs"
    candidate, agent_report_path = outputs / example.verifier.name, outputs / "audit.json"
    if (outputs.is_symlink() or any(not path.is_file() or path.is_symlink()
                                    for path in (agent_report_path, candidate))):
        raise ValueError("Verifier and report must be regular files inside outputs")
    review = read_json(agent_report_path)
    decision = review.get("status")
    if decision not in AGENT_STATUSES:
        raise ValueError("Missing or invalid agent status")
    report["agent_report"] = str(agent_report_path)
    report["agent_status"] = decision
    if decision == "NEEDS_REVIEW":
        return str(review.get("reason") or "Agent could not establish task truth")

    scenario = outputs / "counterexample" / ("mcp_state" if example.mcp else "deliveries")
    if scenario.parent.is_symlink():
        raise ValueError("Counterexample must be stored inside outputs")
    initial_state = example.task / "environment" if example.mcp else None
    final_state = example.state if example.mcp else None
    teacher = example.deliveries if example.deliveries.is_dir() else empty / "deliveries"
    report["counterexample_file"] = mutated_file(example.state if example.mcp else teacher, scenario)
    bad_deliveries = teacher if example.mcp else scenario
    bad_state = scenario if example.mcp else None
    after = {
        "noop": score(example, candidate, empty / "deliveries", initial_state, empty),
        "teacher": score(example, candidate, teacher, final_state, empty),
        "counterexample": score(example, candidate, bad_deliveries, bad_state, empty),
    }
    before = report["before"]
    before["counterexample"] = score(example, example.verifier, bad_deliveries, bad_state, empty)
    report["after"] = after
    problem = gate_problem(before, after, minimum_reward)
    changed = candidate.read_bytes() != example.verifier.read_bytes()
    improved = any(
        (after[key]["reward"] - before[key]["reward"]) * (1 if key == "teacher" else -1) > 1e-6
        for key in after
    )
    if problem or (changed and not improved):
        return problem or "Patch did not demonstrate a before/after improvement on the replay cases"
    approved = job / "approved" / candidate.name
    approved.parent.mkdir()
    shutil.copyfile(candidate, approved)
    report["status"] = "PATCHED" if changed else "PASS"
    report["verifier_path"] = str(approved)
    return None


def repair_rejected_review(
    example: Example, job: Path, report: dict, endpoint: str, context: int, model: str,
    timeout: int, minimum_reward: float,
) -> str | None:
    feedback = {"reason": report.pop("reason"), "before": dict(report["before"]),
                "after": report.pop("after")}
    history = report.setdefault("rejections", [])
    if "first_rejection" in report:
        history.append(report.pop("first_rejection"))
    history.append(feedback)
    print(f"{example.task_id}: repairing candidate after replay rejected it", flush=True)
    review_with_model(example, job, endpoint, context, model, min(timeout, 240), feedback=feedback)
    return replay_candidate(example, job, report, minimum_reward)


def one_check(
    example: Example,
    output: Path,
    endpoint: str,
    context: int,
    *,
    model: str,
    timeout: int,
    minimum_reward: float,
) -> dict:
    identity = hashlib.sha256(example.task_id.encode()).hexdigest()[:12]
    slug = "".join(c if c.isalnum() or c in "_-" else "_" for c in example.task_id)[:90]
    job = output / f"{slug}-{identity}"
    job.mkdir()
    work, empty = job / "review", job / "empty"
    inputs, outputs = work / "inputs", work / "outputs"
    inputs.mkdir(parents=True)
    outputs.mkdir()
    (empty / "deliveries").mkdir(parents=True)
    (empty / "reference_files").mkdir()
    report = {
        "task_id": example.task_id,
        "task_dir": str(example.task),
        "run_dir": str(example.run),
        "kind": "mcp" if example.mcp else "office",
        "recorded_teacher_reward": example.reward,
        "endpoint": endpoint,
        "status": "NEEDS_REVIEW",
        "report": str(job / "result.json"),
    }
    try:
        candidate = outputs / example.verifier.name
        shutil.copyfile(example.verifier, candidate)
        initial_state = example.task / "environment" if example.mcp else None
        final_state = example.state if example.mcp else None
        teacher = example.deliveries if example.deliveries.is_dir() else empty / "deliveries"
        report["before"] = {
            "noop": score(example, example.verifier, empty / "deliveries", initial_state, empty),
            "teacher": score(example, example.verifier, teacher, final_state, empty),
        }
        write_json(inputs / "replay.json", {
            "task_id": example.task_id,
            "kind": report["kind"],
            "candidate": f"/work/outputs/{candidate.name}",
            "recorded_teacher_reward": example.reward,
            "baseline_replay": report["before"],
        })
        (inputs / "office_verifier.py").touch()
        (inputs / "task").mkdir()
        (inputs / "teacher_deliveries").mkdir()
        if example.mcp:
            (inputs / "teacher_mcp_state").mkdir()
        review_with_model(example, job, endpoint, context, model, timeout)
        problem = replay_candidate(example, job, report, minimum_reward)
        for _ in range(2):
            if not problem or report.get("agent_status") == "NEEDS_REVIEW" or "after" not in report:
                break
            report["reason"] = problem
            problem = repair_rejected_review(
                example, job, report, endpoint, context, model, timeout, minimum_reward,
            )
        if problem:
            report["reason"] = problem
    except subprocess.TimeoutExpired as exc:
        report["reason"] = f"Review or deterministic replay timed out after {exc.timeout} seconds"
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError) as exc:
        report["reason"] = str(exc)
    write_json(job / "result.json", report)
    print(f"{example.task_id}: {report['status']}" +
          (f" ({report['reason']})" if "reason" in report else ""), flush=True)
    return report

def audit_results(
    result_paths: list[Path],
    output: Path,
    *,
    endpoints: str = ENDPOINTS,
    model: str = MODEL,
    workers: int = 4,
    timeout: int = 900,
    limit: int | None = 200,
    minimum_reward: float = 0.8,
    run_dirs: tuple[Path, ...] = (),
) -> dict:
    if workers <= 0 or timeout <= 0 or (limit is not None and limit <= 0) or not numeric(minimum_reward):
        raise ValueError("Invalid worker, timeout, limit, or reward configuration")
    urls = list(dict.fromkeys(url.strip().rstrip("/") for url in endpoints.split(",") if url.strip()))
    if not urls:
        raise ValueError("At least one local verifier endpoint is required")
    examples = from_result_files(result_paths, minimum_reward)
    examples.extend(example_from_run(run) for run in run_dirs)
    examples = list({example.task_id: example for example in examples}.values())[:limit]
    if not examples:
        raise ValueError("No eligible saved teacher rollouts found")
    contexts = [endpoint_context(url, model) for url in urls]
    output = output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    with (output / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        # Each invocation receives its own artifact directory so retries cannot
        # reuse stale model files, while the root indexes track the latest batch.
        attempts = Path(mkdtemp(prefix="batch-", dir=output))
        for index in ("audit.jsonl", "approved.jsonl"):
            (attempts / index).touch()
        rows = []
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = [
                pool.submit(one_check, example, attempts, urls[index % len(urls)],
                            contexts[index % len(urls)], model=model, timeout=timeout,
                            minimum_reward=minimum_reward)
                for index, example in enumerate(examples)
            ]
            for future in futures:
                row = future.result()
                rows.append(row)
                line = json.dumps(row, ensure_ascii=False) + "\n"
                with (attempts / "audit.jsonl").open("a", encoding="utf-8") as log:
                    log.write(line)
                if row["status"] in {"PASS", "PATCHED"}:
                    with (attempts / "approved.jsonl").open("a", encoding="utf-8") as log:
                        log.write(line)
        for index in ("audit.jsonl", "approved.jsonl"):
            tmp = output / f".{index}.tmp"
            shutil.copyfile(attempts / index, tmp)
            tmp.replace(output / index)
        summary = {"attempted": len(rows), "approved": sum(r["status"] != "NEEDS_REVIEW" for r in rows),
                   "needs_review": sum(r["status"] == "NEEDS_REVIEW" for r in rows),
                   "artifacts": str(attempts), "approved_jsonl": str(output / "approved.jsonl")}
        write_json(output / "summary.json", summary)
        return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", action="append", type=Path, default=[], help="exported results.jsonl")
    parser.add_argument("--run-dir", action="append", type=Path, default=[], help="one saved rollout")
    parser.add_argument("--run-list", type=Path, help="selected saved rollout directories, one per line")
    parser.add_argument("--out", required=True, type=Path, help="private review artifact directory")
    parser.add_argument("--endpoints", default=ENDPOINTS)
    parser.add_argument("--model", default=MODEL)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--timeout", type=int, default=900)
    parser.add_argument("--limit", type=int, default=200)
    parser.add_argument("--min-reward", type=float, default=0.8)
    args = parser.parse_args()
    if args.run_list:
        args.run_dir.extend(Path(line.strip()) for line in args.run_list.read_text().splitlines()
                            if line.strip() and not line.lstrip().startswith("#"))
    summary = audit_results(
        args.results, args.out, endpoints=args.endpoints, model=args.model,
        workers=args.workers, timeout=args.timeout, limit=args.limit,
        minimum_reward=args.min_reward, run_dirs=tuple(args.run_dir),
    )
    print(json.dumps(summary, indent=2), flush=True)


if __name__ == "__main__":
    main()
