#!/usr/bin/env python3
"""Run a teacher harness on Harbor office tasks.

Each task is one ``harbor_task`` directory (``instruction.md`` plus
``environment/reference_files``). The harness runs in the office synth image.
Context length and served model metadata are probed directly from
``{base_url}/models`` so models do not need to be hardcoded in ``teacher.toml``.
At completion, ``results.jsonl`` and ``trajectories.jsonl`` are written into
``--output``.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import tomllib
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.error import URLError
from urllib.request import ProxyHandler, Request, build_opener

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from export_trajectories import export_directory  # noqa: E402
from pipeline import (  # noqa: E402
    ROLLOUT_STATIC,
    credential_env,
    is_configured_api,
    MCP_SYNTH_IMAGE,
    run_office_verifier,
    run_opencode,
)

HARNESSES = ("opencode",)
SOLVER_SYSTEM = (
    "You are an office-file agent working in an isolated Docker workspace at /work. "
    "Use shell and file tools to inspect inputs and produce the requested artifacts. "
    "Follow AGENTS.md for the input, delivery and completion conventions."
)
MCP_SOLVER_SYSTEM = (
    "You are an enterprise automation and analysis agent working in an isolated Docker workspace at /work. "
    "Use the connected MCP tools (SaaS/database services) and local shell/file tools (when reference files are present) "
    "to thoroughly investigate policies and records before making precise state updates. "
    "Batch independent read-only tool calls in parallel when helpful. "
    "Never modify unrelated records, never fabricate IDs, and interact with SaaS/database services exclusively through the connected MCP tools (never inspect backend state files on disk)."
)
MCP_ADAPTERS_DIR = HERE.parent / "mcp-world-pipeline" / "adapters"

OFFLINE_NOTE = (
    " This container is offline (no external internet access). "
    "Use only ./reference_files/ and pre-installed tools/packages; "
    "do not run pip, apt-get, curl, wget, or git clone against external URLs."
)


def discover_tasks(root: Path) -> list[Path]:
    """Find Harbor task directories under ``root`` without walking unrelated trees."""
    candidates: list[Path] = []

    def add(path: Path) -> None:
        if (path / "task.toml").is_file() and (path / "instruction.md").is_file():
            candidates.append(path)

    if root.is_file() and root.suffix in (".txt", ".list", ".jsonl"):
        for raw in root.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            if root.suffix == ".jsonl":
                row = json.loads(line)
                val = row.get("task_dir") or row.get("path")
                if val:
                    p_item = Path(val)
                    add(p_item)
                    add(p_item / "harbor_task")
            else:
                p_item = Path(line)
                add(p_item)
                add(p_item / "harbor_task")
    add(root)
    add(root / "harbor_task")
    if root.is_dir():
        for child in sorted(root.iterdir()):
            if not child.is_dir() or child.name.startswith("."):
                continue
            add(child)
            add(child / "harbor_task")
    seen: set[str] = set()
    unique: list[Path] = []
    for path in candidates:
        key = str(path.resolve())
        if key in seen:
            continue
        seen.add(key)
        unique.append(path)
    return unique


def task_key(task_dir: Path) -> str:
    data = tomllib.loads((task_dir / "task.toml").read_text(encoding="utf-8"))
    task_id = (data.get("task") or {}).get("id")
    if isinstance(task_id, str) and task_id.strip():
        key = task_id.strip()
        if Path(key).name != key or key in {".", ".."}:
            raise ValueError(f"Invalid task ID in {task_dir / 'task.toml'}")
        return key
    if task_dir.name == "harbor_task":
        return task_dir.parent.name
    return task_dir.name


def probe_endpoint_model(base_url: str, requested_model: str | None) -> tuple[str, int | None]:
    """Query ``{base_url}/models`` to verify/resolve the served model ID and context length."""
    if is_configured_api(base_url) and requested_model:
        return requested_model, None
    url = base_url.rstrip("/") + "/models"
    headers = {"Accept": "application/json"}
    key_env = credential_env(base_url)
    if key_env and os.environ.get(key_env):
        headers["Authorization"] = f"Bearer {os.environ[key_env]}"

    opener = build_opener(ProxyHandler({})) if not key_env else build_opener()
    try:
        with opener.open(Request(url, headers=headers), timeout=10) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except (OSError, URLError, json.JSONDecodeError) as exc:
        if requested_model:
            print(f"warning: could not probe {url} ({exc}); continuing with --model={requested_model}", flush=True)
            return requested_model, None
        raise SystemExit(f"failed to probe {url} ({exc}); pass --model explicitly") from exc

    entries = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(entries, list) or not entries:
        if requested_model:
            return requested_model, None
        raise SystemExit(f"no models returned by {url}; pass --model explicitly")

    available = [str(item.get("id")) for item in entries if isinstance(item, dict) and item.get("id")]
    if requested_model is None:
        if len(available) != 1:
            avail = ", ".join(available)
            raise SystemExit(f"{url} serves multiple models ({avail}); pass --model")
        chosen_id = available[0]
    else:
        if available and requested_model not in available:
            avail = ", ".join(available)
            raise SystemExit(
                f"model {requested_model!r} not served by {base_url} (available: {avail})"
            )
        chosen_id = requested_model

    chosen = next(
        (item for item in entries if isinstance(item, dict) and str(item.get("id")) == chosen_id),
        {},
    )
    context_len = None
    for field in ("max_model_len", "context_length", "max_context_len"):
        val = chosen.get(field)
        if isinstance(val, int) and val > 0:
            context_len = val
            break
    return chosen_id, context_len


def sampling_overrides(
    *,
    max_tokens: int | None,
    temperature: float | None,
    enable_thinking: bool | None,
    reasoning_effort: str | None = None,
    context_len: int | None = None,
) -> dict:
    overrides: dict = {}
    limit: dict = {}
    if context_len is not None:
        out_cap = max_tokens if max_tokens is not None else min(32768, max(4096, context_len // 4))
        if out_cap >= context_len:
            out_cap = max(1024, context_len // 4)
        limit["context"] = context_len
        limit["output"] = out_cap
        limit["input"] = max(context_len - out_cap, context_len // 2)
    elif max_tokens is not None:
        limit["output"] = max_tokens
    if limit:
        overrides["limit"] = limit

    compat: dict = {}
    if context_len is not None:
        compat["maxTokensField"] = "max_tokens"
    if enable_thinking is True or (context_len is not None and enable_thinking is not False):
        compat["reasoningField"] = "reasoning_content"
    if compat:
        overrides["compatibility"] = compat

    body: dict = {}
    if temperature is not None:
        body["temperature"] = temperature
    ctk: dict = {}
    if enable_thinking is not None:
        ctk["enable_thinking"] = enable_thinking
    if reasoning_effort is not None:
        ctk["reasoning_effort"] = reasoning_effort
    if ctk:
        body["chat_template_kwargs"] = ctk
    if body:
        overrides["body"] = body
    return overrides


def load_task_meta(task_dir: Path) -> dict:
    return tomllib.loads((task_dir / "task.toml").read_text(encoding="utf-8"))


def is_deterministic_mcp_task(task_dir: Path) -> bool:
    meta = load_task_meta(task_dir)
    if meta.get("verify_mode") == "deterministic":
        return True
    return (task_dir / "environment" / "mcp_config.json").is_file()


def prepare_workspace(task_dir: Path, workspace: Path) -> None:
    if workspace.exists():
        shutil.rmtree(workspace)
    (workspace / "deliveries").mkdir(parents=True)
    refs = task_dir / "environment" / "reference_files"
    if refs.is_dir():
        shutil.copytree(refs, workspace / "reference_files")
    env_dir = task_dir / "environment"
    mcp_env = workspace.parent.parent / "mcp_state"
    if mcp_env.exists():
        shutil.rmtree(mcp_env)
    if env_dir.is_dir():
        for item in env_dir.iterdir():
            if item.name in ("reference_files", "Dockerfile", "patch.py"):
                continue
            mcp_env.mkdir(parents=True, exist_ok=True)
            dst = mcp_env / item.name
            if item.is_dir():
                shutil.copytree(item, dst)
            elif item.is_file():
                shutil.copy2(item, dst)
    if not is_deterministic_mcp_task(task_dir):
        shutil.copy(ROLLOUT_STATIC / "AGENTS.md", workspace / "AGENTS.md")


def build_mcp_runtime(task_dir: Path, workspace: Path) -> tuple[dict | None, tuple[str, ...], str | None]:
    mcp_state = workspace.parent.parent / "mcp_state"
    cfg_path = mcp_state / "mcp_config.json"
    if not cfg_path.is_file():
        meta = load_task_meta(task_dir)
        img = meta.get("docker_image")
        return None, (), img
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    servers = cfg.get("servers") if isinstance(cfg, dict) and "servers" in cfg else cfg
    mounts_list = ["-v", f"{mcp_state.resolve()}:/var/run/mcp_state"]
    if MCP_ADAPTERS_DIR.is_dir():
        mounts_list.extend(["-v", f"{MCP_ADAPTERS_DIR.resolve()}:/opt/mcp_adapters:ro"])
    meta = load_task_meta(task_dir)
    img = meta.get("docker_image") or MCP_SYNTH_IMAGE
    return servers or None, tuple(mounts_list), img


def solver_prompt(task_dir: Path) -> str:
    instruction = (task_dir / "instruction.md").read_text(encoding="utf-8")
    if is_deterministic_mcp_task(task_dir):
        return instruction.rstrip() + "\n"
    return (
        instruction.rstrip()
        + "\n\n**IMPORTANT**: Follow AGENTS.md. Put all final deliverables in ./deliveries/.\n"
    )


def verify_deterministic(task_dir: Path, workspace: Path, image: str | None = None) -> dict:
    import subprocess
    verify_py = task_dir / "tests" / "verify.py"
    if not verify_py.is_file():
        return {"error": f"missing {verify_py}"}
    img = image or MCP_SYNTH_IMAGE
    mcp_state = workspace.parent.parent / "mcp_state"
    cmd = [
        "docker", "run", "--rm", "--read-only", "--network", "none",
        "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
        "--pids-limit", "64", "--tmpfs", "/tmp:size=128m",
        "--entrypoint", "python3",
        "-v", f"{workspace.resolve()}:/work:ro",
        "-v", f"{mcp_state.resolve()}:/var/run/mcp_state:ro",
        "-v", f"{verify_py.resolve()}:/verify/verify.py:ro",
        img,
        "/verify/verify.py",
        "--workspace", "/work",
        "--env-dir", "/var/run/mcp_state",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120, check=False)
    out = proc.stdout.strip()
    if out:
        for line in reversed(out.splitlines()):
            line = line.strip()
            if line.startswith("{") and line.endswith("}"):
                data = json.loads(line)
                if "partial_credit" not in data and "reward" in data:
                    data["partial_credit"] = data["reward"]
                return data
    return {"error": f"verify.py exit {proc.returncode}: {(proc.stderr or out)[-1000:]}"}


def verify_deliveries(task_dir: Path, delivery_dir: Path) -> dict | None:
    assertions = task_dir / "tests" / "assertions.json"
    if not assertions.is_file():
        return None
    return run_office_verifier(assertions, delivery_dir, runtime="docker")


def run_task(task_dir: Path, args: argparse.Namespace, overrides: dict) -> dict:
    key = task_key(task_dir)
    run_dir = Path(args.output).resolve() / key
    manifest_path = run_dir / "manifest.json"
    if manifest_path.is_file() and not args.force:
        previous = json.loads(manifest_path.read_text(encoding="utf-8"))
        if previous.get("status") == "completed":
            print(f"skip {key}: completed", flush=True)
            return {**previous, "skipped": True}

    solver = run_dir / "solver"
    workspace = solver / "workspace"
    prepare_workspace(task_dir, workspace)
    request = {
        "task_dir": str(task_dir.resolve()),
        "task_id": key,
        "harness": args.harness,
        "model": args.model,
        "base_url": args.base_url,
        "max_tokens": args.max_tokens,
        "temperature": args.temperature,
        "enable_thinking": (
            True if args.enable_thinking else False if args.disable_thinking else None
        ),
        "reasoning_effort": args.reasoning_effort,
        "timeout": args.timeout,
        "verify": args.verify,
    }
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "request.json").write_text(
        json.dumps(request, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    det_mcp = is_deterministic_mcp_task(task_dir)
    mcp_servers, extra_mounts, custom_image = build_mcp_runtime(task_dir, workspace)
    base_sys = MCP_SOLVER_SYSTEM if det_mcp else SOLVER_SYSTEM
    sys_prompt = base_sys + (OFFLINE_NOTE if args.offline else "")
    (run_dir / "system_prompt.md").write_text(sys_prompt + "\n", encoding="utf-8")
    readonly = ("reference_files",) if (workspace / "reference_files").is_dir() else ()
    status = "completed"
    error = None
    try:
        if args.harness != "opencode":
            choices = ", ".join(HARNESSES)
            raise SystemExit(f"unsupported harness {args.harness!r}; choose from {choices}")
        run_opencode(
            solver,
            solver_prompt(task_dir),
            args.model,
            args.timeout,
            run_dir / "logs",
            base_url=args.base_url,
            workspace=workspace,
            readonly_dirs=readonly,
            extra_mounts=extra_mounts,
            system_prompt=sys_prompt,
            stage_name="infer",
            model_overrides=overrides or None,
            offline=args.offline,
            mcp_servers=mcp_servers,
            image=custom_image,
        )
    except Exception as exc:
        status = "failed"
        error = str(exc)
    delivery_dir = workspace / "deliveries"
    deliveries = sorted(
        str(path.relative_to(delivery_dir))
        for path in delivery_dir.rglob("*")
        if path.is_file() and not any(part.startswith(".") for part in path.relative_to(delivery_dir).parts)
    ) if delivery_dir.is_dir() else []
    if status == "completed" and not det_mcp and (not (workspace / ".done").is_file() or not deliveries):
        status = "incomplete"
    verification = None
    if status == "completed" and args.verify:
        try:
            if det_mcp:
                verification = verify_deterministic(task_dir, workspace, image=custom_image)
            else:
                verification = verify_deliveries(task_dir, delivery_dir)
        except Exception as exc:
            verification = {"error": str(exc)}
    manifest = {
        "task_id": key,
        "status": status,
        "harness": args.harness,
        "model": args.model,
        "base_url": args.base_url,
        "deliveries": deliveries,
        "error": error,
    }
    if verification is not None:
        if "error" in verification and "partial_credit" not in verification:
            manifest["programmatic_verification"] = verification
        else:
            manifest["programmatic_verification"] = {
                "partial_credit": verification.get("partial_credit"),
                "all_passed": verification.get("all_passed"),
                "passed_count": verification.get("passed_count"),
                "total_count": verification.get("total_count"),
            }
    temporary = manifest_path.with_suffix(".tmp")
    temporary.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    temporary.replace(manifest_path)
    print(f"{key} {status}", flush=True)
    return manifest


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tasks", type=Path, required=True, help="a Harbor task, a run directory, or a directory of runs")
    parser.add_argument("--output", type=Path, required=True, help="directory for per-task logs and deliveries")
    parser.add_argument("--model", default=None, help="served model name (auto-detected from /models if omitted)")
    parser.add_argument("--base-url", required=True, help="OpenAI-compatible base URL, including /v1")
    parser.add_argument("--max-tokens", type=int, default=None, help="per-turn output token cap")
    parser.add_argument("--temperature", type=float, default=None)
    parser.add_argument("--harness", choices=HARNESSES, default="opencode")
    thinking = parser.add_mutually_exclusive_group()
    thinking.add_argument("--enable-thinking", action="store_true")
    thinking.add_argument("--disable-thinking", action="store_true")
    parser.add_argument(
        "--reasoning-effort",
        default=None,
        help="optional reasoning effort passed to chat_template_kwargs (e.g. low, medium, xhigh)",
    )
    parser.add_argument(
        "--verify",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="score deliveries with office_verifier when assertions.json exists",
    )
    parser.add_argument(
        "--offline",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="block external DNS in solver containers while keeping host vLLM reachable (default: True)",
    )
    parser.add_argument("--timeout", type=int, default=5400, help="seconds for one task")
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--limit", type=int, default=None, help="run only the first N discovered tasks")
    parser.add_argument("--force", action="store_true", help="rerun tasks that already completed")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    if args.max_tokens is not None and args.max_tokens <= 0:
        raise SystemExit("--max-tokens must be positive")
    if args.temperature is not None and not 0 <= args.temperature <= 2:
        raise SystemExit("--temperature must be between 0 and 2")
    if args.workers <= 0:
        raise SystemExit("--workers must be positive")
    tasks = discover_tasks(args.tasks.resolve())
    if args.limit is not None:
        if args.limit < 0:
            raise SystemExit("--limit must be >= 0")
        tasks = tasks[: args.limit]
    if not tasks:
        raise SystemExit(f"no Harbor tasks under {args.tasks}")

    resolved_model, context_len = probe_endpoint_model(args.base_url, args.model)
    args.model = resolved_model
    overrides = sampling_overrides(
        max_tokens=args.max_tokens,
        temperature=args.temperature,
        enable_thinking=(
            True if args.enable_thinking else False if args.disable_thinking else None
        ),
        reasoning_effort=args.reasoning_effort,
        context_len=context_len,
    )
    ctx_info = f" context={context_len}" if context_len else ""
    print(
        f"{len(tasks)} tasks harness={args.harness} model={args.model} url={args.base_url}{ctx_info}",
        flush=True,
    )
    Path(args.output).mkdir(parents=True, exist_ok=True)
    results: list[dict] = []
    if args.workers == 1:
        for task_dir in tasks:
            results.append(run_task(task_dir, args, overrides))
    else:
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futures = [pool.submit(run_task, task_dir, args, overrides) for task_dir in tasks]
            for future in as_completed(futures):
                results.append(future.result())
    counts: dict[str, int] = {}
    for row in results:
        counts[row.get("status", "unknown")] = counts.get(row.get("status", "unknown"), 0) + 1
    print(" ".join(f"{name}={count}" for name, count in sorted(counts.items())), flush=True)

    export_summary = export_directory(Path(args.output))
    print(json.dumps(export_summary, indent=2, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
