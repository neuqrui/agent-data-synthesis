"""Prepare and invoke the public benchmark suites at a fixed upstream revision."""

from __future__ import annotations

import fcntl
import json
import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
UPSTREAM_REPOSITORY_ID = 1435187943
REVISION = "20b35783b959645bc018f89b38f44b88ecb7a37f"
PATCHES = tuple(HERE / name / "launcher.patch" for name in ("AutomationBench", "OfficeQA-Pro"))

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
TASK_COUNTS = {
    "automationbench": 600, "officeqa-pro": 133, "jobbench": 65, "skillsbench": 79,
    "tau3-banking": 97, "bfcl-v4": 5217, "harvey-lab": 120,
}


def upstream_git_url() -> str:
    # The repository ID remains stable if its owner or repository name changes.
    with urlopen(f"https://api.github.com/repositories/{UPSTREAM_REPOSITORY_ID}", timeout=20) as response:
        repository = json.load(response)
    url = repository["clone_url"]
    parts = urlsplit(url)
    if (repository.get("id") != UPSTREAM_REPOSITORY_ID or parts.scheme != "https"
            or parts.netloc != "github.com" or parts.query or parts.fragment):
        raise ValueError("Unexpected source repository for the public benchmarks")
    return url


def check_index(suite: str) -> None:
    ids = (HERE / SUITES[suite] / "task_ids.txt").read_text(encoding="utf-8").splitlines()
    if len(ids) != TASK_COUNTS[suite] or len(set(ids)) != len(ids) or any(not key.strip() for key in ids):
        raise ValueError(f"Invalid task index for {SUITES[suite]}")


def git(root: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(root), *args], check=check, capture_output=True, text=True)


def apply_overrides(checkout: Path) -> None:
    for source in PATCHES:
        if git(checkout, "apply", "--reverse", "--check", str(source), check=False).returncode == 0:
            continue
        trial = git(checkout, "apply", "--check", str(source), check=False)
        if trial.returncode:
            raise ValueError(f"{source.parent.name} differs from the pinned launcher: {trial.stderr.strip()}")
        git(checkout, "apply", str(source))


def checkout_at(path: Path, *, install: bool) -> Path:
    """Check out only benchmark files and apply the local launcher patches."""
    if not path.exists() and not install:
        raise ValueError(f"Public benchmarks are not installed at {path}. Run this command with --setup first.")
    path.parent.mkdir(parents=True, exist_ok=True)
    with (path.parent / f".{path.name}.setup.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not path.exists():
            with TemporaryDirectory(prefix=f".{path.name}-", dir=path.parent) as temp:
                checkout = Path(temp) / "checkout"
                checkout.mkdir()
                git(checkout, "init", "-q")
                git(checkout, "remote", "add", "origin", upstream_git_url())
                git(checkout, "sparse-checkout", "set", "--cone", "benchmark")
                try:
                    git(checkout, "fetch", "--depth", "1", "--no-tags", "origin", REVISION)
                    git(checkout, "checkout", "-q", "--detach", REVISION)
                except subprocess.CalledProcessError as exc:
                    raise RuntimeError(f"Could not fetch public benchmarks at {REVISION}: {exc.stderr.strip()}") from exc
                apply_overrides(checkout)
                checkout.rename(path)
        head = git(path, "rev-parse", "HEAD", check=False)
        if head.returncode or head.stdout.strip() != REVISION:
            raise ValueError(f"Use the pinned public benchmark checkout at revision {REVISION}: {path}")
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


def data_location(benchmark: Path, suite: str, env: dict[str, str]) -> Path:
    runtime = benchmark / env.get("RUNTIME", ".runtime")
    if suite == "officeqa-pro":
        return benchmark / env.get("OFFICEQA_DATA", str(runtime / "OfficeQA-Pro/data")) / "corpus/jsons"
    if suite == "jobbench":
        return benchmark / env.get("JOBBENCH_DATA", str(runtime / "JobBench/data/dataset"))
    if suite in {"skillsbench", "harvey-lab"}:
        return runtime / SUITES[suite] / "tasks"
    if suite == "automationbench":
        return benchmark / "AutomationBench/source/automationbench/domains"
    if suite == "tau3-banking":
        return benchmark / "Tau3-Banking/source/data/tau2/domains/banking_knowledge"
    return benchmark / "BFCL-V4/source/bfcl_eval/data"


def expose_data(suite: str, data: Path) -> Path:
    """Make installed assets discoverable beside the published task index."""
    if not data.is_dir():
        return data
    entry = HERE / SUITES[suite] / "data"
    if entry.is_symlink() and entry.resolve() == data.resolve():
        return entry
    if entry.exists() or entry.is_symlink():
        return data
    try:
        entry.symlink_to(os.path.relpath(data.resolve(), entry.parent.resolve()), target_is_directory=True)
    except OSError:
        return data
    return entry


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
