#!/usr/bin/env python3
"""Aggregate infer.py run directories into results.jsonl and trajectories.jsonl.

Outputs inside --output-dir (defaults to --input):
  - results.jsonl:       lightweight index with task_id, status, reward, all_passed, paths
  - trajectories.jsonl:  self-contained records with metadata + reward + full messages/tools
"""

from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path
from typing import Any

DEFAULT_SYSTEM_PROMPT = (
    "You are an office-file agent working in an isolated Docker workspace at /work. "
    "Use shell and file tools to inspect inputs and produce the requested artifacts. "
    "Follow AGENTS.md for the input, delivery and completion conventions."
)

OPENCODE_TOOL_SCHEMAS: dict[str, dict[str, Any]] = {
    "shell": {
        "type": "function",
        "function": {
            "name": "shell",
            "description": "Execute a shell command in the workspace.",
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {"type": "string", "description": "Shell command to run."},
                    "workdir": {"type": "string", "description": "Optional working directory."},
                    "timeout": {"type": "integer", "description": "Optional timeout in milliseconds."},
                    "background": {"type": "boolean", "description": "Whether to run in the background."},
                },
                "required": ["command"],
            },
        },
    },
    "read": {
        "type": "function",
        "function": {
            "name": "read",
            "description": "Read a file or list a directory.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Path to file or directory."},
                    "offset": {"type": "integer", "description": "Starting line number."},
                    "limit": {"type": "integer", "description": "Maximum number of lines to read."},
                },
                "required": ["path"],
            },
        },
    },
    "write": {
        "type": "function",
        "function": {
            "name": "write",
            "description": "Write full contents to a file.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Target file path."},
                    "content": {"type": "string", "description": "File content to write."},
                },
                "required": ["path", "content"],
            },
        },
    },
    "edit": {
        "type": "function",
        "function": {
            "name": "edit",
            "description": "Replace a target string in an existing file.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Target file path."},
                    "oldString": {"type": "string", "description": "Exact substring to replace."},
                    "newString": {"type": "string", "description": "Replacement text."},
                },
                "required": ["path", "oldString", "newString"],
            },
        },
    },
    "glob": {
        "type": "function",
        "function": {
            "name": "glob",
            "description": "Find files matching a glob pattern.",
            "parameters": {
                "type": "object",
                "properties": {
                    "pattern": {"type": "string", "description": "Glob pattern."},
                    "path": {"type": "string", "description": "Optional search root."},
                },
                "required": ["pattern"],
            },
        },
    },
    "grep": {
        "type": "function",
        "function": {
            "name": "grep",
            "description": "Search file contents with a regular expression.",
            "parameters": {
                "type": "object",
                "properties": {
                    "pattern": {"type": "string", "description": "Regular expression pattern."},
                    "path": {"type": "string", "description": "Optional search directory or file."},
                },
                "required": ["pattern"],
            },
        },
    },
    "execute": {
        "type": "function",
        "function": {
            "name": "execute",
            "description": "Execute a code block inside the sandbox.",
            "parameters": {
                "type": "object",
                "properties": {
                    "code": {"type": "string", "description": "Code to execute."},
                },
                "required": ["code"],
            },
        },
    },
}


def read_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def is_run_dir(path: Path) -> bool:
    if not path.is_dir():
        return False
    return (
        (path / "manifest.json").is_file()
        or (path / "solver" / ".opencode-home" / "opencode" / "opencode.db").is_file()
        or (path / "logs" / "solver.jsonl").is_file()
    )


def discover_run_dirs(root: Path) -> list[Path]:
    if is_run_dir(root):
        return [root]
    if not root.is_dir():
        return []
    found: list[Path] = []
    for child in sorted(root.iterdir()):
        if not child.is_dir() or child.name.startswith("."):
            continue
        if is_run_dir(child):
            found.append(child)
        elif is_run_dir(child / "rollout"):
            found.append(child / "rollout")
    return found


def format_tool_output(state: dict[str, Any]) -> str:
    if state.get("status") == "error":
        err = state.get("error")
        if isinstance(err, dict):
            msg = err.get("message") or json.dumps(err, ensure_ascii=False)
        else:
            msg = str(err or "tool execution failed")
        return f"Error: {msg}"

    pieces: list[str] = []
    content = state.get("content")
    if isinstance(content, list):
        for item in content:
            if not isinstance(item, dict):
                continue
            item_type = item.get("type")
            if item_type == "text":
                text = item.get("text")
                if isinstance(text, str):
                    pieces.append(text)
            elif item_type == "file":
                name = item.get("name") or "file"
                mime = item.get("mime") or "application/octet-stream"
                pieces.append(f"[file: {name} ({mime})]")

    if pieces:
        return "\n".join(pieces)

    output = state.get("output")
    return output if isinstance(output, str) else ""


def make_tool_call(call_id: str, name: str, raw_input: Any) -> dict[str, Any]:
    if isinstance(raw_input, dict):
        args_str = json.dumps(raw_input, ensure_ascii=False)
    elif isinstance(raw_input, str):
        args_str = raw_input
    else:
        args_str = "{}"
    return {
        "id": call_id,
        "type": "function",
        "function": {
            "name": name,
            "arguments": args_str,
        },
    }


def extract_from_sqlite(db_path: Path) -> tuple[list[dict[str, Any]], set[str]]:
    messages: list[dict[str, Any]] = []
    used_tools: set[str] = set()

    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        rows = conn.execute(
            "SELECT type, data FROM session_message ORDER BY seq ASC"
        ).fetchall()
    finally:
        conn.close()

    for msg_type, raw_data in rows:
        try:
            payload = json.loads(raw_data)
        except json.JSONDecodeError:
            continue

        if msg_type in ("user", "synthetic"):
            text = (payload.get("text") or "").strip()
            if text:
                messages.append({"role": "user", "content": text})
            continue

        if msg_type != "assistant":
            continue

        reasoning_parts: list[str] = []
        text_parts: list[str] = []
        tool_calls: list[dict[str, Any]] = []
        tool_responses: list[dict[str, Any]] = []

        for idx, part in enumerate(payload.get("content") or []):
            if not isinstance(part, dict):
                continue
            part_type = part.get("type")
            if part_type == "reasoning":
                text = (part.get("text") or "").strip()
                if text:
                    reasoning_parts.append(text)
            elif part_type == "text":
                text = (part.get("text") or "").strip()
                if text:
                    text_parts.append(text)
            elif part_type == "tool":
                name = part.get("name") or part.get("tool") or "unknown"
                call_id = part.get("id") or f"call_{len(messages)}_{idx}"
                state = part.get("state") or {}
                used_tools.add(name)
                tool_calls.append(make_tool_call(call_id, name, state.get("input")))
                tool_responses.append(
                    {
                        "role": "tool",
                        "tool_call_id": call_id,
                        "name": name,
                        "content": format_tool_output(state),
                    }
                )

        content_text = "\n\n".join(text_parts)
        reasoning_text = "\n\n".join(reasoning_parts)
        if not content_text and not reasoning_text and not tool_calls:
            continue

        assistant_msg: dict[str, Any] = {"role": "assistant", "content": content_text}
        if reasoning_text:
            assistant_msg["reasoning_content"] = reasoning_text
        if tool_calls:
            assistant_msg["tool_calls"] = tool_calls

        messages.append(assistant_msg)
        messages.extend(tool_responses)

    return messages, used_tools


def extract_from_jsonl(jsonl_path: Path, prompt_path: Path) -> tuple[list[dict[str, Any]], set[str]]:
    messages: list[dict[str, Any]] = []
    used_tools: set[str] = set()

    if prompt_path.is_file():
        prompt_text = prompt_path.read_text(encoding="utf-8").strip()
        if prompt_text:
            messages.append({"role": "user", "content": prompt_text})

    text_parts: list[str] = []
    tool_calls: list[dict[str, Any]] = []
    tool_responses: list[dict[str, Any]] = []

    def flush_step() -> None:
        if not text_parts and not tool_calls:
            return
        assistant_msg: dict[str, Any] = {"role": "assistant", "content": "\n\n".join(text_parts)}
        if tool_calls:
            assistant_msg["tool_calls"] = list(tool_calls)
        messages.append(assistant_msg)
        messages.extend(tool_responses)
        text_parts.clear()
        tool_calls.clear()
        tool_responses.clear()

    for raw_line in jsonl_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue

        event_type = event.get("type")
        part = event.get("part") or {}
        if event_type == "step_start":
            flush_step()
        elif event_type == "text":
            text = (part.get("text") or "").strip()
            if text:
                text_parts.append(text)
        elif event_type == "tool_use":
            name = part.get("tool") or part.get("name") or "unknown"
            call_id = part.get("id") or f"call_{len(messages)}_{len(tool_calls)}"
            state = part.get("state") or {}
            used_tools.add(name)
            tool_calls.append(make_tool_call(call_id, name, state.get("input")))
            tool_responses.append(
                {
                    "role": "tool",
                    "tool_call_id": call_id,
                    "name": name,
                    "content": format_tool_output(state),
                }
            )
        elif event_type == "step_finish":
            flush_step()

    flush_step()
    return messages, used_tools


def build_system_prompt(run_dir: Path, *, include_agents_md: bool) -> str:
    sys_path = run_dir / "system_prompt.md"
    prompt = sys_path.read_text(encoding="utf-8").strip() if sys_path.is_file() else DEFAULT_SYSTEM_PROMPT
    if include_agents_md:
        agents_md = run_dir / "solver" / "workspace" / "AGENTS.md"
        if agents_md.is_file():
            agents_text = agents_md.read_text(encoding="utf-8").strip()
            if agents_text:
                prompt = f"{prompt}\n\n# Workspace Conventions (AGENTS.md)\n\n{agents_text}"
    return prompt


def load_mcp_tool_schemas(run_dir: Path) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    search_dirs = [
        run_dir / "mcp_state",
        run_dir / "solver" / "workspace" / ".mcp_env",
        run_dir / ".mcp_env",
        run_dir,
    ]
    seen_files: set[Path] = set()
    for d in search_dirs:
        if not d.is_dir():
            continue
        for p in sorted(d.glob("mcp_tools_schema*.json")):
            rp = p.resolve()
            if rp in seen_files:
                continue
            seen_files.add(rp)
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(data, list):
                    entries.extend(item for item in data if isinstance(item, dict))
            except Exception:
                pass
    return entries


def build_tool_list(used_tools: set[str], run_dir: Path | None = None) -> list[dict[str, Any]]:
    mcp_entries = load_mcp_tool_schemas(run_dir) if run_dir is not None else []
    # Map possible OpenCode tool name conventions back to the exact MCP schema entry
    mcp_lookup: dict[str, dict[str, Any]] = {}
    default_exposed_names: set[str] = set()
    # Detect prefix convention actually observed in used_tools (e.g. server_tool vs server__tool vs tool)
    observed_style = None
    for entry in mcp_entries:
        srv = str(entry.get("server") or "").strip()
        raw = str(entry.get("raw_name") or entry.get("function", {}).get("name") or "").strip()
        if not raw:
            continue
        fn_def = entry.get("function") or {}
        candidates = [raw]
        if srv:
            candidates.extend([f"{srv}_{raw}", f"{srv}__{raw}", f"mcp__{srv}__{raw}", f"{srv}:{raw}", f"{srv}.{raw}"])
        for cand in candidates:
            mcp_lookup[cand] = fn_def
            if cand in used_tools and observed_style is None and srv:
                if cand == f"{srv}_{raw}":
                    observed_style = "single_underscore"
                elif cand == f"{srv}__{raw}":
                    observed_style = "double_underscore"
                elif cand == f"mcp__{srv}__{raw}":
                    observed_style = "mcp_double_underscore"
                elif cand == f"{srv}:{raw}":
                    observed_style = "colon"
                elif cand == raw:
                    observed_style = "raw"

    for entry in mcp_entries:
        srv = str(entry.get("server") or "").strip()
        raw = str(entry.get("raw_name") or entry.get("function", {}).get("name") or "").strip()
        if not raw:
            continue
        if srv and observed_style == "single_underscore":
            default_exposed_names.add(f"{srv}_{raw}")
        elif srv and observed_style == "double_underscore":
            default_exposed_names.add(f"{srv}__{raw}")
        elif srv and observed_style == "mcp_double_underscore":
            default_exposed_names.add(f"mcp__{srv}__{raw}")
        elif srv and observed_style == "colon":
            default_exposed_names.add(f"{srv}:{raw}")
        elif srv and observed_style is None:
            default_exposed_names.add(f"{srv}_{raw}")
        else:
            default_exposed_names.add(raw)

    names = set(used_tools) | {"shell", "read", "write", "edit", "glob", "grep"} | default_exposed_names
    schemas: list[dict[str, Any]] = []
    for name in sorted(names):
        if name in OPENCODE_TOOL_SCHEMAS:
            schemas.append(OPENCODE_TOOL_SCHEMAS[name])
        elif name in mcp_lookup:
            fn_def = dict(mcp_lookup[name])
            fn_def["name"] = name
            schemas.append({"type": "function", "function": fn_def})
        else:
            schemas.append(
                {
                    "type": "function",
                    "function": {
                        "name": name,
                        "description": f"OpenCode tool `{name}`.",
                        "parameters": {"type": "object", "properties": {}},
                    },
                }
            )
    return schemas


def export_one(run_dir: Path, *, include_agents_md: bool) -> tuple[dict[str, Any], dict[str, Any]]:
    manifest = read_json(run_dir / "manifest.json")
    request = read_json(run_dir / "request.json")
    ver = manifest.get("programmatic_verification")
    if not isinstance(ver, dict):
        ver = {}

    db_path = run_dir / "solver" / ".opencode-home" / "opencode" / "opencode.db"
    jsonl_path = run_dir / "logs" / "solver.jsonl"
    prompt_path = run_dir / "logs" / "solver.prompt.md"

    body_messages: list[dict[str, Any]] = []
    used_tools: set[str] = set()
    source_kind = "none"

    if db_path.is_file():
        body_messages, used_tools = extract_from_sqlite(db_path)
        source_kind = "opencode_db"
    if not body_messages and jsonl_path.is_file():
        body_messages, used_tools = extract_from_jsonl(jsonl_path, prompt_path)
        source_kind = "solver_jsonl"

    assistant_turns = sum(1 for m in body_messages if m["role"] == "assistant")
    has_reasoning = any(bool(m.get("reasoning_content")) for m in body_messages)
    task_id = (
        manifest.get("task_id")
        or request.get("task_id")
        or (run_dir.parent.name if run_dir.name == "rollout" else run_dir.name)
    )

    reward = ver.get("partial_credit")
    if reward is not None:
        reward = float(reward)

    index_row: dict[str, Any] = {
        "task_id": str(task_id),
        "status": manifest.get("status") or ("completed" if manifest.get("deliveries") else "unknown"),
        "reward": reward,
        "all_passed": ver.get("all_passed"),
        "passed_count": ver.get("passed_count"),
        "total_count": ver.get("total_count"),
        "model": manifest.get("model") or request.get("model") or "",
        "harness": manifest.get("harness") or request.get("harness") or "opencode",
        "deliveries": manifest.get("deliveries") or [],
        "assistant_turns": assistant_turns,
        "enable_thinking": has_reasoning,
        "source": source_kind,
        "error": manifest.get("error") or ver.get("error"),
        "task_dir": request.get("task_dir"),
        "run_dir": str(run_dir.resolve()),
    }

    system_prompt = build_system_prompt(run_dir, include_agents_md=include_agents_md)
    full_messages = [{"role": "system", "content": system_prompt}, *body_messages] if body_messages else []
    traj_row = {
        **index_row,
        "tools": build_tool_list(used_tools, run_dir=run_dir) if body_messages else [],
        "messages": full_messages,
    }
    return index_row, traj_row


def export_directory(
    input_dir: Path,
    output_dir: Path | None = None,
    *,
    include_agents_md: bool = True,
) -> dict[str, Any]:
    out_dir = (output_dir or input_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    run_dirs = discover_run_dirs(input_dir.resolve())

    results_path = out_dir / "results.jsonl"
    trajectories_path = out_dir / "trajectories.jsonl"

    total = 0
    completed = 0
    verified = 0
    perfect = 0
    rewards: list[float] = []

    with (
        results_path.open("w", encoding="utf-8") as rf,
        trajectories_path.open("w", encoding="utf-8") as tf,
    ):
        for run_dir in run_dirs:
            index_row, traj_row = export_one(run_dir, include_agents_md=include_agents_md)
            rf.write(json.dumps(index_row, ensure_ascii=False) + "\n")
            tf.write(json.dumps(traj_row, ensure_ascii=False) + "\n")
            total += 1
            if index_row["status"] == "completed":
                completed += 1
            if index_row["reward"] is not None:
                verified += 1
                rewards.append(index_row["reward"])
                if index_row["all_passed"] is True or index_row["reward"] >= 1.0:
                    perfect += 1

    return {
        "total_runs": total,
        "completed": completed,
        "verified": verified,
        "reward_1_0": perfect,
        "avg_reward": round(sum(rewards) / len(rewards), 4) if rewards else None,
        "results_jsonl": str(results_path),
        "trajectories_jsonl": str(trajectories_path),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="infer.py output directory")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Where to write results.jsonl and trajectories.jsonl (defaults to --input)",
    )
    parser.add_argument(
        "--no-agents-md",
        action="store_true",
        help="Do not append workspace AGENTS.md to system prompt",
    )
    args = parser.parse_args()
    summary = export_directory(
        args.input,
        args.output_dir,
        include_agents_md=not args.no_agents_md,
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
