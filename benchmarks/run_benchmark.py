#!/usr/bin/env python3
"""Run the local and public evaluations against one OpenAI-compatible endpoint."""

from __future__ import annotations

import argparse
import fcntl
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "data-synthesis/workflow"))

import run as workflow
import public_suites
from infer import discover_tasks, task_key
from review import inventory

DEFAULT_MAX_TOKENS = 32768
DEFAULT_TIMEOUTS = {"office30": 1800, "mcp30": 1200}
SUITE_GROUPS = {
    "local": tuple(DEFAULT_TIMEOUTS),
    "public": tuple(public_suites.SUITES),
    "all": (*DEFAULT_TIMEOUTS, *public_suites.SUITES),
}


def selected_suites(requested: list[str] | None) -> list[str]:
    return list(dict.fromkeys(
        suite for name in requested or ["local"] for suite in SUITE_GROUPS.get(name, (name,))
    ))


def checked_suites() -> dict[str, Path]:
    suites = {}
    all_ids = set()
    manifest = list(workflow.rows(HERE / "manifest.jsonl"))
    for suite in DEFAULT_TIMEOUTS:
        root = HERE / "tasks" / suite
        expected = {row["task_id"]: row for row in manifest if row["suite"] == suite}
        tasks = discover_tasks(root)
        keys = {task_key(task) for task in tasks}
        if len(tasks) != 30 or len(keys) != 30 or expected.keys() != keys or all_ids & keys:
            raise ValueError(f"{suite} must contain its 30 distinct benchmark tasks")
        for task in tasks:
            row = expected[task_key(task)]
            if row["path"] != task.relative_to(HERE).as_posix():
                raise ValueError(f"Task path differs from the benchmark manifest: {row['task_id']}")
            if workflow.digest(inventory(task)) != row["task_sha256"]:
                raise ValueError(f"Task content differs from the benchmark manifest: {row['task_id']}")
        all_ids.update(keys)
        suites[suite] = root
    holdout = (HERE / "holdout-ids.txt").read_text(encoding="utf-8").split()
    if len(manifest) != 60 or len(holdout) != 60 or set(holdout) != all_ids:
        raise ValueError("The holdout list must match all 60 benchmark tasks")
    return suites


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", action="append",
                        choices=(*SUITE_GROUPS, *DEFAULT_TIMEOUTS, *public_suites.SUITES),
                        help="benchmark or group, repeatable (default: local)")
    parser.add_argument("--model", help="served model ID")
    parser.add_argument("--base-url", help="OpenAI-compatible API base URL")
    parser.add_argument("--api-key-env", help="environment variable holding a hosted API key")
    parser.add_argument("--api-style", choices=("openai", "glm", "vllm"), default="openai")
    parser.add_argument("--output", type=Path, help="output directory, use a separate path per model")
    parser.add_argument("--max-tokens", type=int, default=DEFAULT_MAX_TOKENS,
                        help="maximum output tokens per model turn (default: %(default)s)")
    parser.add_argument("--temperature", type=float, help="override decoding temperature for Office30, MCP30 or AutomationBench")
    parser.add_argument("--thinking", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--workers", type=int, help="overwrite the benchmark's default concurrency")
    parser.add_argument("--timeout", type=int, help="seconds per task for Office30 or MCP30")
    parser.add_argument("--limit", type=int, help="limit selected tasks in each benchmark")
    parser.add_argument("--public-suites-dir", type=Path, default=ROOT / "generated/benchmarks/public-suites",
                        help="directory for the pinned public benchmark checkout")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--setup", action="store_true", help="install the selected benchmark dependencies")
    mode.add_argument("--check-data", action="store_true", help="validate selected benchmark data without model calls")
    args = parser.parse_args()
    if not (args.setup or args.check_data) and not all((args.model, args.base_url, args.output)):
        parser.error("--model, --base-url and --output are required to run the benchmark")
    if args.max_tokens <= 0 or (args.workers is not None and args.workers <= 0):
        parser.error("--max-tokens and --workers must be positive")
    if args.timeout is not None and args.timeout <= 0:
        parser.error("--timeout must be positive")
    if args.limit is not None and args.limit <= 0:
        parser.error("--limit must be positive")
    if args.temperature is not None and not 0 <= args.temperature <= 2:
        parser.error("--temperature must be between 0 and 2")
    return args


def inference_command(args, path: Path, output: Path, suite: str) -> list[str]:
    temperature = 0.7 if args.temperature is None else args.temperature
    command = [
        sys.executable, "-B", str(ROOT / "data-synthesis/office-task-pipeline/infer.py"),
        "--tasks", str(path), "--output", str(output), "--model", args.model, "--base-url", args.base_url,
        "--max-tokens", str(args.max_tokens), "--temperature", str(temperature),
        "--workers", str(args.workers or 6), "--timeout", str(args.timeout or DEFAULT_TIMEOUTS[suite]),
        "--enable-thinking" if args.thinking else "--disable-thinking",
        "--no-offline" if urlsplit(args.base_url).scheme == "https" else "--offline", "--verify",
    ]
    if args.limit is not None:
        command.extend(("--limit", str(args.limit)))
    return command


def public_command(args, root: Path, suite: str, output: Path | None = None) -> int:
    command = public_suites.suite_command(root, suite, setup=args.setup, check=args.check_data,
                                      output=output, limit=None if args.setup else args.limit)
    name = output.parent.name if output else "data-check"
    name = "benchmark-" + workflow.digest({"name": name})[:12]
    env = public_suites.suite_environment(args, suite, name)
    status = subprocess.run(command, env=env, cwd=root, check=False).returncode
    if status == 0 and (args.setup or args.check_data):
        data = public_suites.data_location(root, suite, env)
        if args.setup:
            data = public_suites.expose_data(suite, data)
        print(f"{suite} data: {data}", flush=True)
    return status


def main() -> int:
    args = parse_args()
    chosen = selected_suites(args.suite)
    local = [suite for suite in chosen if suite in DEFAULT_TIMEOUTS]
    external = [suite for suite in chosen if suite in public_suites.SUITES]
    for suite in external:
        public_suites.check_index(suite)
    suites = checked_suites() if local else {}
    if args.check_data and local:
        print("Verified 30 Office and 30 MCP task packages and their holdout IDs.")
    public_root = public_suites.checkout_at(args.public_suites_dir.resolve(), install=args.setup) if external else None

    if args.setup or args.check_data:
        failures = []
        if args.setup and "office30" in local:
            code = subprocess.run(["bash", str(ROOT / "scripts/setup-upstream.sh")], check=False).returncode
            if code:
                failures.append("office30")
        for suite in external:
            if public_command(args, public_root, suite):
                failures.append(suite)
        return report_failures(failures)
    workflow.configure_api(args)
    if local:
        workflow.docker_preflight("mcp" if "mcp30" in local else "office")
    if "office30" in local:
        subprocess.run(["bash", str(ROOT / "scripts/setup-upstream.sh")], check=True)
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    with (output / ".benchmark.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit(f"A benchmark is already running in {output}") from None
        failures = []
        for suite in chosen:
            destination = output / suite
            destination.mkdir(exist_ok=True)
            workflow.frozen_config(destination / "benchmark-config.json", {
                **workflow.model_config(args), "suite": suite,
                "temperature": 0.7 if args.temperature is None and suite in local else args.temperature,
                "thinking": args.thinking, "limit": args.limit,
            })
            if suite in suites:
                code = subprocess.run(inference_command(args, suites[suite], destination, suite), check=False, cwd=ROOT).returncode
            else:
                code = public_command(args, public_root, suite, destination)
            if code:
                failures.append(suite)
    return report_failures(failures)


def report_failures(failures: list[str]) -> int:
    if failures:
        print(f"Benchmarks with nonzero exit status: {', '.join(failures)}", file=sys.stderr)
    return int(bool(failures))


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except workflow.REVIEW_ERRORS as exc:
        raise SystemExit(str(exc)) from None
