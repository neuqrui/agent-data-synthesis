"""Dataset and session runner for Office tasks and repaired deterministic MCP tasks."""

from __future__ import annotations

import argparse
import asyncio
from functools import lru_cache
import importlib.util
import json
import math
from pathlib import Path
import tempfile
from urllib.parse import urlsplit


def _is_task_dir(path: Path) -> bool:
    if not (path / "instruction.md").is_file() or not (path / "task.toml").is_file():
        return False
    office = (path / "tests" / "assertions.json").is_file()
    mcp = (path / "environment" / "mcp_config.json").is_file() and (path / "tests" / "verify.py").is_file()
    return office or mcp


def task_path(root: Path, task_id: str) -> Path:
    if not isinstance(task_id, str) or not task_id or Path(task_id).name != task_id:
        raise ValueError(f"Invalid task ID: {task_id!r}")
    base = root.resolve()
    for path in (base / task_id, base / "office" / task_id, base / "mcp" / task_id):
        path = path.resolve()
        if path.is_relative_to(base) and _is_task_dir(path):
            return path
    raise FileNotFoundError(f"Task {task_id} is not an Office or MCP package under {base}")


def prepare(manifest: Path, root: Path, output: Path, expected: int) -> None:
    import pyarrow as pa
    import pyarrow.parquet as pq

    records = []
    seen = set()
    for line in manifest.read_text().splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        key = row["task_id"]
        path = task_path(root, key)
        if key in seen or (manifest.parent / row["task_dir"]).resolve() != path:
            raise ValueError(f"Duplicate or mismatched manifest entry: {key}")
        seen.add(key)
        records.append({
            "data_source": "mcp_rl200",
            "prompt": [{"role": "user", "content": (path / "instruction.md").read_text().strip()}],
            "reward_model": {"style": "rule", "ground_truth": key},
            "extra_info": {"index": len(records), "tools_kwargs": {"task_id": key}},
        })
    if len(records) != expected:
        raise ValueError(f"Expected {expected} tasks, got {len(records)}")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as directory:
        temporary = Path(directory) / "dataset.parquet"
        pq.write_table(pa.Table.from_pylist(records), temporary)
        temporary.replace(output)
    print(f"Wrote {len(records)} General Work tasks to {output}", flush=True)


@lru_cache(maxsize=2)
def _inference(pipeline: str):
    path = Path(pipeline) / "infer.py"
    spec = importlib.util.spec_from_file_location("_office_synthesis_mcp_infer", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load MCP inference runner: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def gateway_loopback(address: str, local_host: str) -> str:
    url = urlsplit(address)
    if (url.scheme != "http" or url.hostname != local_host or not url.port or url.username
            or url.query or url.fragment or not url.path.startswith("/sessions/")
            or not url.path.endswith("/v1")):
        raise ValueError(f"Expected a local UniAgent gateway session on {local_host}")
    # The synthesis runner accepts localhost URLs and maps them back to the host
    # address in its Docker configuration. Preserve the per-rollout gateway path.
    return f"http://127.0.0.1:{url.port}{url.path}"


def _rollout(task_dir: Path, episode: Path, gateway: str, pipeline: str, model_name: str,
             timeout: int, context: int, turn_tokens: int,
             rubric_judge_url: str | None = None,
             rubric_judge_model: str = "Qwen3.8-27B") -> tuple[float, bool, bool, dict]:
    runner = _inference(pipeline)
    url = gateway_loopback(gateway, _inference_host())
    request = argparse.Namespace(
        output=episode, base_url=url, model=model_name, harness="opencode",
        timeout=timeout, verify=True, force=False, offline=True,
        enable_thinking=True, disable_thinking=False, reasoning_effort=None,
        max_tokens=turn_tokens, temperature=None,
    )
    model_overrides = runner.sampling_overrides(
        max_tokens=turn_tokens, temperature=None, enable_thinking=True, context_len=context)
    # OpenCode uses limit.output internally and omits it on the wire unless sent in body.
    model_overrides.setdefault("body", {})["max_tokens"] = turn_tokens
    outcome = runner.run_task(task_dir, request, model_overrides)
    finished = outcome["status"] == "completed"
    verification = outcome.get("programmatic_verification")
    if not finished:
        run_dir = episode / task_dir.name
        error = str(outcome.get("error", ""))
        stderr = run_dir / "logs" / "solver.stderr"
        # A solver may exhaust its context trying to compact a long tool result.
        # Office also ends as incomplete when it stops without deliveries. Keep the
        # workspace and score whatever state the verifier can see.
        budget_exit = "timed out" in error.lower() or outcome["status"] == "incomplete"
        if not budget_exit and stderr.is_file():
            with stderr.open(errors="replace") as stream:
                budget_exit = any("compaction summary reached the output token limit" in line.lower()
                                  for line in stream)
        if not budget_exit:
            raise RuntimeError(f"Rollout {task_dir.name} failed: {error}")
        workspace = run_dir / "solver" / "workspace"
        if runner.is_deterministic_mcp_task(task_dir):
            verification = runner.verify_deterministic(task_dir, workspace)
        else:
            verification = runner.verify_deliveries(task_dir, workspace / "deliveries")
    score = (verification or {}).get("partial_credit")
    if type(score) not in (int, float) or not math.isfinite(score) or not 0 <= score <= 1:
        raise RuntimeError(f"No valid verifier score for {task_dir.name}: {verification}")
    assertion_score = float(score)
    assertion_passed = bool((verification or {}).get("all_passed"))
    metrics = {
        "assertion_score": assertion_score,
        "rubric_used": 0,
    }
    if rubric_judge_url:
        from examples.office_grpo.rubric_judge import score_rubric_v2
        run_dir = episode / task_dir.name
        hybrid = score_rubric_v2(
            task_dir=task_dir,
            run_dir=run_dir,
            assertion_score=assertion_score,
            assertion_all_passed=assertion_passed,
            judge_url=rubric_judge_url,
            judge_model=rubric_judge_model,
        )
        metrics["rubric_used"] = int(hybrid["mode"] == "hybrid")
        if hybrid["rubric_score"] is not None:
            metrics["rubric_score"] = float(hybrid["rubric_score"])
        return float(hybrid["final_score"]), bool(hybrid["all_passed"]), finished, metrics
    return assertion_score, assertion_passed, finished, metrics


def _inference_host() -> str:
    from pipeline import host_address_for_containers

    return host_address_for_containers()


async def run_mcp_episode(
    *, session, tools_kwargs=None, task_root: str, pipeline: str, rollout_dir: str,
    model_name: str, timeout: int, context: int, turn_tokens: int,
    rubric_judge_url: str | None = None, rubric_judge_model: str = "Qwen3.8-27B", **_,
):
    """Use the active policy's UniAgent session and score the resulting MCP state."""
    from uni_agent.tasks import TaskResult

    task = task_path(Path(task_root), (tools_kwargs or {}).get("task_id"))
    if not session.base_url:
        raise RuntimeError("Missing UniAgent gateway session")
    directory = Path(rollout_dir)
    directory.mkdir(parents=True, exist_ok=True)
    episode = Path(tempfile.mkdtemp(prefix=f"{task.name}-", dir=directory))
    reward, passed, finished, metrics = await asyncio.to_thread(
        _rollout, task, episode, session.base_url, pipeline, model_name, timeout, context, turn_tokens,
        rubric_judge_url or None, rubric_judge_model)
    extra = {"mcp_completed": int(finished), "mcp_passed": int(passed), **metrics}
    return TaskResult(reward=reward, accuracy=float(passed), finished=finished, extra_info=extra)


_OPENCODE_AUXILIARY_SYSTEM_MARKERS = (
    "you name conversations so the user can find them later",
    "reply with a title for it and nothing else",
    "create a concise title",
    "generate the session title",
    "return only the title",
    "summarize the conversation so far",
    "<state_snapshot>",
    "<coverage_check>",
)


def _system_prompt_text(trajectory) -> str:
    history = (getattr(trajectory, "extra_fields", None) or {}).get("message_history") or []
    parts = []
    for message in history:
        if not isinstance(message, dict) or message.get("role") != "system":
            continue
        content = message.get("content")
        if isinstance(content, str):
            parts.append(content)
        elif isinstance(content, list):
            parts.extend(part.get("text", "") for part in content if isinstance(part, dict))
    return "\n".join(parts).lower()


def is_opencode_auxiliary_trajectory(trajectory) -> bool:
    """Return True for OpenCode non-work requests (e.g. session title generation)."""
    sys_text = _system_prompt_text(trajectory)
    return any(marker in sys_text for marker in _OPENCODE_AUXILIARY_SYSTEM_MARKERS)


def select_opencode_work_trajectory(session_id: str, trajectories: list) -> list:
    """Drop OpenCode auxiliary branches (title/compaction) and keep ALL work segments."""
    work = [t for t in trajectories if not is_opencode_auxiliary_trajectory(t)]
    return work


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--task-root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--expected", type=int, default=398)
    args = parser.parse_args()
    prepare(args.manifest, args.task_root, args.output, args.expected)
