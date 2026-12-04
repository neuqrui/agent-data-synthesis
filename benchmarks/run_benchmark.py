#!/usr/bin/env python3
"""Run the frozen Office30 and MCP30 benchmark with the shared OpenCode solver."""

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
from infer import discover_tasks, task_key
from review import inventory

DEFAULT_MAX_TOKENS = 32768
DEFAULT_TIMEOUTS = {"office30": 1800, "mcp30": 1200}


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
    parser.add_argument("--suite", choices=("all", *DEFAULT_TIMEOUTS), default="all")
    parser.add_argument("--model", help="served model ID")
    parser.add_argument("--base-url", help="OpenAI-compatible API base URL")
    parser.add_argument("--api-key-env", help="environment variable holding a hosted API key")
    parser.add_argument("--api-style", choices=("openai", "glm", "vllm"), default="openai")
    parser.add_argument("--output", type=Path, help="output directory, use a separate path per model")
    parser.add_argument("--max-tokens", type=int, default=DEFAULT_MAX_TOKENS,
                        help="maximum output tokens per model turn (default: %(default)s)")
    parser.add_argument("--temperature", type=float, default=0.7)
    parser.add_argument("--thinking", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--timeout", type=int, help="seconds per task, overrides both suite defaults")
    parser.add_argument("--limit", type=int, help="run the first N tasks in each chosen suite")
    parser.add_argument("--check-data", action="store_true", help="verify the 60 local task packages without Docker or API calls")
    args = parser.parse_args()
    if not args.check_data and not all((args.model, args.base_url, args.output)):
        parser.error("--model, --base-url and --output are required to run the benchmark")
    if args.max_tokens <= 0 or args.workers <= 0:
        parser.error("--max-tokens and --workers must be positive")
    if args.timeout is not None and args.timeout <= 0:
        parser.error("--timeout must be positive")
    if args.limit is not None and not 1 <= args.limit <= 30:
        parser.error("--limit must be between 1 and 30")
    if not 0 <= args.temperature <= 2:
        parser.error("--temperature must be between 0 and 2")
    return args


def inference_command(args, path: Path, output: Path, suite: str) -> list[str]:
    command = [
        sys.executable, "-B", str(ROOT / "data-synthesis/office-task-pipeline/infer.py"),
        "--tasks", str(path), "--output", str(output), "--model", args.model, "--base-url", args.base_url,
        "--max-tokens", str(args.max_tokens), "--temperature", str(args.temperature),
        "--workers", str(args.workers), "--timeout", str(args.timeout or DEFAULT_TIMEOUTS[suite]),
        "--enable-thinking" if args.thinking else "--disable-thinking",
        "--no-offline" if urlsplit(args.base_url).scheme == "https" else "--offline", "--verify",
    ]
    if args.limit is not None:
        command.extend(("--limit", str(args.limit)))
    return command


def main():
    args = parse_args()
    suites = checked_suites()
    if args.check_data:
        print("Verified 30 Office and 30 MCP task packages and their holdout IDs.")
        return

    workflow.configure_api(args)
    chosen = list(suites) if args.suite == "all" else [args.suite]
    workflow.docker_preflight("mcp" if "mcp30" in chosen else "office")
    if "office30" in chosen:
        subprocess.run(["bash", str(ROOT / "scripts/setup-upstream.sh")], check=True)
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    with (output / ".benchmark.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit(f"A benchmark is already running in {output}") from None
        for suite in chosen:
            destination = output / suite
            destination.mkdir(exist_ok=True)
            workflow.frozen_config(destination / "benchmark-config.json", {
                **workflow.model_config(args), "suite": suite, "temperature": args.temperature,
                "thinking": args.thinking, "limit": args.limit,
            })
            subprocess.run(inference_command(args, suites[suite], destination, suite), check=True, cwd=ROOT)


if __name__ == "__main__":
    main()
