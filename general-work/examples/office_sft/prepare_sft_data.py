#!/usr/bin/env python3
"""Convert pre-filtered OpenCode trajectories into veRL multi-turn SFT Parquet format.

This script performs format conversion only (no quality/score filtering). Supported inputs:
  - Self-contained trajectories.jsonl (rows with "messages", e.g. filtered by reward)
  - Index results.jsonl or .txt path list (rows/lines pointing to OpenCode run dirs)
  - Pre-filtered trajectory run directories (infer.py or pipeline.py rollout outputs)

When reading from raw run directories, prefers `solver/.opencode-home/opencode/opencode.db`
so reasoning traces are preserved, and falls back to `logs/solver.jsonl` + `logs/solver.prompt.md`.
"""

from __future__ import annotations

import argparse
import json
import random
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


def is_run_dir(path: Path) -> bool:
    if not path.is_dir():
        return False
    return (
        (path / "solver" / ".opencode-home" / "opencode" / "opencode.db").is_file()
        or (path / "logs" / "solver.jsonl").is_file()
    )


def read_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def truncate_text(text: str, max_chars: int) -> str:
    if max_chars <= 0 or len(text) <= max_chars:
        return text
    kept = max(0, max_chars - 64)
    omitted = len(text) - kept
    return f"{text[:kept]}\n...[truncated {omitted} chars]"


def format_tool_output(state: dict[str, Any], max_chars: int) -> str:
    if state.get("status") == "error":
        err = state.get("error")
        if isinstance(err, dict):
            msg = err.get("message") or json.dumps(err, ensure_ascii=False)
        else:
            msg = str(err or "tool execution failed")
        return truncate_text(f"Error: {msg}", max_chars)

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
        return truncate_text("\n".join(pieces), max_chars)

    output = state.get("output")
    if isinstance(output, str):
        return truncate_text(output, max_chars)
    return ""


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


def extract_from_sqlite(
    db_path: Path,
    *,
    include_reasoning: bool,
    max_tool_output_chars: int,
) -> tuple[list[dict[str, Any]], set[str]]:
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
                        "content": format_tool_output(state, max_tool_output_chars),
                    }
                )

        content_text = "\n\n".join(text_parts)
        reasoning_text = "\n\n".join(reasoning_parts) if include_reasoning else ""

        if not content_text and not reasoning_text and not tool_calls:
            continue

        assistant_msg: dict[str, Any] = {"role": "assistant", "content": content_text}
        if include_reasoning and reasoning_text:
            assistant_msg["reasoning_content"] = reasoning_text
        if tool_calls:
            assistant_msg["tool_calls"] = tool_calls

        messages.append(assistant_msg)
        messages.extend(tool_responses)

    return messages, used_tools


def extract_from_jsonl(
    jsonl_path: Path,
    prompt_path: Path,
    *,
    max_tool_output_chars: int,
) -> tuple[list[dict[str, Any]], set[str]]:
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
                    "content": format_tool_output(state, max_tool_output_chars),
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


def build_tool_list(used_tools: set[str], *, include_all_standard: bool) -> list[dict[str, Any]]:
    names = set(used_tools)
    if include_all_standard:
        names.update(("shell", "read", "write", "edit", "glob", "grep"))

    schemas: list[dict[str, Any]] = []
    for name in sorted(names):
        if name in OPENCODE_TOOL_SCHEMAS:
            schemas.append(OPENCODE_TOOL_SCHEMAS[name])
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


def normalize_tool_calls(raw_calls: Any) -> list[dict[str, Any]]:
    if not isinstance(raw_calls, list):
        return []
    normalized: list[dict[str, Any]] = []
    for idx, call in enumerate(raw_calls):
        if not isinstance(call, dict):
            continue
        fn = call.get("function") or {}
        name = fn.get("name") or call.get("name") or ""
        if not name:
            continue
        normalized.append(
            make_tool_call(
                str(call.get("id") or f"call_{idx}"),
                str(name),
                fn.get("arguments"),
            )
        )
    return normalized


def normalize_messages_for_parquet(
    messages: list[dict[str, Any]],
    *,
    include_reasoning: bool,
    max_tool_output_chars: int,
) -> list[dict[str, Any]]:
    """Keep a uniform message schema across rows so PyArrow does not emit null-filled structs."""
    normalized: list[dict[str, Any]] = []
    for msg in messages:
        role = msg.get("role") or ""
        content = msg.get("content") or ""
        if role == "tool":
            content = truncate_text(content, max_tool_output_chars)
        reasoning = (msg.get("reasoning_content") or "") if include_reasoning else ""
        normalized.append(
            {
                "role": role,
                "content": content,
                "reasoning_content": reasoning,
                "tool_call_id": msg.get("tool_call_id") or "",
                "name": msg.get("name") or "",
                "tool_calls": normalize_tool_calls(msg.get("tool_calls")),
            }
        )
    return normalized


def convert_inline_row(row: dict[str, Any], args: argparse.Namespace) -> dict[str, Any] | None:
    raw_messages = row.get("messages")
    if not isinstance(raw_messages, list) or not raw_messages:
        return None

    has_user = any(isinstance(m, dict) and m.get("role") == "user" for m in raw_messages)
    assistant_turns = sum(1 for m in raw_messages if isinstance(m, dict) and m.get("role") == "assistant")
    if not has_user or assistant_turns == 0:
        return None

    include_reasoning = not args.no_reasoning
    messages = normalize_messages_for_parquet(
        raw_messages,
        include_reasoning=include_reasoning,
        max_tool_output_chars=args.max_tool_output_chars,
    )

    used_tools: set[str] = set()
    for msg in messages:
        for call in msg["tool_calls"]:
            used_tools.add(call["function"]["name"])

    raw_tools = row.get("tools")
    if isinstance(raw_tools, str) and raw_tools.strip():
        tools_json = raw_tools
    elif isinstance(raw_tools, list) and raw_tools and not args.used_tools_only:
        tools_json = json.dumps(raw_tools, ensure_ascii=False)
    else:
        tools_json = json.dumps(
            build_tool_list(used_tools, include_all_standard=not args.used_tools_only),
            ensure_ascii=False,
        )

    has_reasoning = any(bool(m["reasoning_content"]) for m in messages)
    enable_thinking = include_reasoning and has_reasoning

    return {
        "task_id": str(row.get("task_id") or ""),
        "messages": messages,
        "tools": tools_json,
        "enable_thinking": bool(enable_thinking),
        "model": str(row.get("model") or ""),
        "assistant_turns": int(assistant_turns),
        "source": str(row.get("source") or "trajectories_jsonl"),
        "run_dir": str(row.get("run_dir") or ""),
    }


def convert_run(run_dir: Path, args: argparse.Namespace) -> dict[str, Any] | None:
    manifest = read_json(run_dir / "manifest.json")
    request = read_json(run_dir / "request.json")

    db_path = run_dir / "solver" / ".opencode-home" / "opencode" / "opencode.db"
    jsonl_path = run_dir / "logs" / "solver.jsonl"
    prompt_path = run_dir / "logs" / "solver.prompt.md"

    include_reasoning = not args.no_reasoning
    if db_path.is_file() and not args.prefer_jsonl:
        body_messages, used_tools = extract_from_sqlite(
            db_path,
            include_reasoning=include_reasoning,
            max_tool_output_chars=args.max_tool_output_chars,
        )
        source_kind = "opencode_db"
    elif jsonl_path.is_file():
        body_messages, used_tools = extract_from_jsonl(
            jsonl_path,
            prompt_path,
            max_tool_output_chars=args.max_tool_output_chars,
        )
        source_kind = "solver_jsonl"
    else:
        return None

    has_user = any(m["role"] == "user" for m in body_messages)
    assistant_turns = sum(1 for m in body_messages if m["role"] == "assistant")
    if not has_user or assistant_turns == 0:
        return None

    system_prompt = build_system_prompt(run_dir, include_agents_md=not args.no_agents_md)
    full_messages = [{"role": "system", "content": system_prompt}, *body_messages]
    tools = build_tool_list(used_tools, include_all_standard=not args.used_tools_only)

    has_reasoning = any(bool(m.get("reasoning_content")) for m in body_messages)
    enable_thinking = include_reasoning and has_reasoning

    task_id = (
        manifest.get("task_id")
        or request.get("task_id")
        or (run_dir.parent.name if run_dir.name == "rollout" else run_dir.name)
    )
    return {
        "task_id": str(task_id),
        "messages": normalize_messages_for_parquet(
            full_messages,
            include_reasoning=include_reasoning,
            max_tool_output_chars=args.max_tool_output_chars,
        ),
        "tools": json.dumps(tools, ensure_ascii=False),
        "enable_thinking": bool(enable_thinking),
        "model": str(manifest.get("model") or request.get("model") or ""),
        "assistant_turns": int(assistant_turns),
        "source": source_kind,
        "run_dir": str(run_dir.resolve()),
    }


def collect_sources(inputs: list[Path]) -> tuple[list[dict[str, Any]], list[Path]]:
    inline_rows: list[dict[str, Any]] = []
    run_dirs: list[Path] = []
    seen_dirs: set[str] = set()

    def add_dir(candidate: Path) -> None:
        if not is_run_dir(candidate):
            return
        key = str(candidate.resolve())
        if key not in seen_dirs:
            seen_dirs.add(key)
            run_dirs.append(candidate)

    def add_root(root: Path) -> None:
        add_dir(root)
        add_dir(root / "rollout")
        if root.is_dir():
            for child in sorted(root.iterdir()):
                if not child.is_dir() or child.name.startswith("."):
                    continue
                add_dir(child)
                add_dir(child / "rollout")

    for item in inputs:
        if item.is_file() and item.suffix == ".jsonl":
            for raw in item.read_text(encoding="utf-8").splitlines():
                line = raw.strip()
                if not line:
                    continue
                row = json.loads(line)
                if isinstance(row.get("messages"), list) and row["messages"]:
                    inline_rows.append(row)
                else:
                    path_val = row.get("run_dir") or row.get("path") or row.get("dir")
                    if path_val:
                        add_root(Path(path_val))
        elif item.is_file() and item.suffix in (".txt", ".list"):
            for raw in item.read_text(encoding="utf-8").splitlines():
                line = raw.strip()
                if line and not line.startswith("#"):
                    add_root(Path(line))
        else:
            add_root(item)

    return inline_rows, run_dirs


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input",
        type=Path,
        nargs="+",
        required=True,
        help="Pre-filtered trajectories.jsonl, results.jsonl, .txt path list, or run directories.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="Output .parquet file path, or output directory (writes train.parquet and optional val.parquet).",
    )
    parser.add_argument(
        "--no-reasoning",
        action="store_true",
        help="Drop reasoning_content and set enable_thinking=False.",
    )
    parser.add_argument(
        "--no-agents-md",
        action="store_true",
        help="Do not append workspace AGENTS.md to the system prompt.",
    )
    parser.add_argument(
        "--used-tools-only",
        action="store_true",
        help="Include only tool schemas actually invoked in each trajectory.",
    )
    parser.add_argument(
        "--prefer-jsonl",
        action="store_true",
        help="Read logs/solver.jsonl instead of solver/.opencode-home/opencode/opencode.db.",
    )
    parser.add_argument(
        "--max-tool-output-chars",
        type=int,
        default=0,
        help="Optional per-tool output character cap (0 disables truncation).",
    )
    parser.add_argument(
        "--val-ratio",
        type=float,
        default=0.0,
        help="Optional validation split ratio when --output is a directory (default: 0.0).",
    )
    parser.add_argument("--seed", type=int, default=42, help="Random seed used when --val-ratio > 0.")
    return parser


def main() -> None:
    import pandas as pd
    args = build_parser().parse_args()
    if not 0.0 <= args.val_ratio < 1.0:
        raise SystemExit("--val-ratio must be in [0.0, 1.0)")

    inline_rows, run_dirs = collect_sources(args.input)
    discovered = len(inline_rows) + len(run_dirs)
    if discovered == 0:
        raise SystemExit(f"No OpenCode trajectories found under: {[str(p) for p in args.input]}")

    records: list[dict[str, Any]] = []
    empty_runs = 0
    for row in inline_rows:
        record = convert_inline_row(row, args)
        if record is None:
            empty_runs += 1
        else:
            records.append(record)

    for run_dir in run_dirs:
        record = convert_run(run_dir, args)
        if record is None:
            empty_runs += 1
        else:
            records.append(record)

    if not records:
        raise SystemExit("No non-empty trajectories could be converted.")

    if args.output.suffix == ".parquet":
        args.output.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(records).to_parquet(args.output, index=False)
        summary = {
            "discovered": discovered,
            "converted": len(records),
            "empty_skipped": empty_runs,
            "avg_assistant_turns": round(sum(r["assistant_turns"] for r in records) / len(records), 2),
            "with_reasoning": sum(1 for r in records if r["enable_thinking"]),
            "output_parquet": str(args.output.resolve()),
        }
        print(json.dumps(summary, indent=2, ensure_ascii=False))
        return

    args.output.mkdir(parents=True, exist_ok=True)
    if args.val_ratio > 0:
        rng = random.Random(args.seed)
        order = list(range(len(records)))
        rng.shuffle(order)
        ordered = [records[i] for i in order]
        val_count = int(round(len(ordered) * args.val_ratio))
        if val_count >= len(ordered):
            val_count = max(0, len(ordered) - 1)
        val_rows = ordered[:val_count]
        train_rows = ordered[val_count:]
    else:
        val_rows = []
        train_rows = records

    train_path = args.output / "train.parquet"
    pd.DataFrame(train_rows).to_parquet(train_path, index=False)

    val_path = None
    if val_rows:
        val_path = args.output / "val.parquet"
        pd.DataFrame(val_rows).to_parquet(val_path, index=False)

    summary = {
        "discovered": discovered,
        "converted": len(records),
        "empty_skipped": empty_runs,
        "train": len(train_rows),
        "val": len(val_rows),
        "avg_assistant_turns": round(sum(r["assistant_turns"] for r in records) / len(records), 2),
        "with_reasoning": sum(1 for r in records if r["enable_thinking"]),
        "train_parquet": str(train_path.resolve()),
        "val_parquet": str(val_path.resolve()) if val_path else None,
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
