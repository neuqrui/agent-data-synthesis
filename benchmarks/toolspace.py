"""Prepare and invoke the pinned public ToolSpace evaluations."""

from __future__ import annotations

import fcntl
import json
import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
UPSTREAM = "https://github.com/dongguanting/ToolSpace.git"
REVISION = "20b35783b959645bc018f89b38f44b88ecb7a37f"
PATCH = HERE / "patches/toolspace-local.patch"

SUITES = {
    "automationbench": "AutomationBench",
    "officeqa-pro": "OfficeQA-Pro",
    "jobbench": "JobBench",
    "skillsbench": "SkillsBench",
    "tau3-banking": "Tau3-Banking",
    "bfcl-v4": "BFCL-V4",
    "harvey-lab": "Harvey-LAB",
}

HISTORICAL_WORKERS = {"automationbench": 16, "officeqa-pro": 12, "jobbench": 10, "skillsbench": 6}


def git(root: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(root), *args], check=check, capture_output=True, text=True)


def apply_overrides(checkout: Path) -> None:
    if git(checkout, "apply", "--reverse", "--check", str(PATCH), check=False).returncode:
        trial = git(checkout, "apply", "--check", str(PATCH), check=False)
        if trial.returncode:
            raise ValueError(f"ToolSpace launchers differ from the pinned files: {trial.stderr.strip()}")
        git(checkout, "apply", str(PATCH))


def checkout_at(path: Path, *, install: bool) -> Path:
    """Check out only benchmark files and apply the local launcher patches."""
    if not path.exists() and not install:
        raise ValueError(f"ToolSpace is not installed at {path}. Run this command with --setup first.")
    path.parent.mkdir(parents=True, exist_ok=True)
    with (path.parent / f".{path.name}.setup.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not path.exists():
            with TemporaryDirectory(prefix=f".{path.name}-", dir=path.parent) as temp:
                checkout = Path(temp) / "checkout"
                checkout.mkdir()
                git(checkout, "init", "-q")
                git(checkout, "remote", "add", "origin", UPSTREAM)
                git(checkout, "sparse-checkout", "set", "--cone", "benchmark")
                try:
                    git(checkout, "fetch", "--depth", "1", "--no-tags", "origin", REVISION)
                    git(checkout, "checkout", "-q", "--detach", REVISION)
                except subprocess.CalledProcessError as exc:
                    raise RuntimeError(f"Could not fetch ToolSpace {REVISION}: {exc.stderr.strip()}") from exc
                apply_overrides(checkout)
                checkout.rename(path)
        head = git(path, "rev-parse", "HEAD", check=False)
        if head.returncode or head.stdout.strip() != REVISION:
            raise ValueError(f"Use a clean ToolSpace checkout at revision {REVISION}: {path}")
        apply_overrides(path)
    return path / "benchmark"


def suite_command(benchmark: Path, suite: str, *, setup=False, check=False, output=None, limit=None) -> list[str]:
    entry = benchmark / SUITES[suite] / ("setup.sh" if setup else "run.sh")
    command = ["bash", str(entry)]
    if check:
        command.append("--check-only")
    if output is not None:
        command.extend(("--output", str(output)))
    if limit is not None:
        command.extend(("--limit", str(limit)))
    return command


def suite_environment(args, suite: str, run_name: str) -> dict[str, str]:
    """Keep candidate and evaluator credentials separate and retain the local settings."""
    env = {**os.environ, "ENV_FILE": os.devnull, "RUN_NAME": run_name}
    if args.model:
        env["MODEL"] = args.model
    if args.base_url:
        env["MODEL_BASE_URL"] = args.base_url
    if args.api_key_env:
        env["MODEL_API_KEY"] = os.environ[args.api_key_env]
    elif args.base_url and os.environ.get("SYNTH_API_BASE_URL", "").rstrip("/") == args.base_url:
        env["MODEL_API_KEY"] = os.environ.get("SYNTH_API_KEY", "EMPTY")
    elif args.base_url:
        from pipeline import credential_env

        key = credential_env(args.base_url)
        env["MODEL_API_KEY"] = os.environ.get(key, "EMPTY") if key else env.get("MODEL_API_KEY", "EMPTY")
    if args.workers is not None:
        env["CONCURRENCY"] = str(args.workers)
    elif suite in HISTORICAL_WORKERS:
        env.setdefault("CONCURRENCY", str(HISTORICAL_WORKERS[suite]))
    if suite == "officeqa-pro":
        env["OFFICEQA_MAX_TOKENS"] = str(args.max_tokens)
        env.setdefault("MODEL_REASONING_EFFORT", "")
    if suite == "automationbench":
        env["AB_MAX_TOKENS"] = str(args.max_tokens)
        if args.temperature is not None:
            env["AB_TEMPERATURE"] = str(args.temperature)
        if args.api_style == "vllm":
            body = {"top_k": 20, "top_p": 0.95, **json.loads(env.get("MODEL_EXTRA_BODY", "{}"))}
            env["MODEL_EXTRA_BODY"] = json.dumps(body)
    return env
