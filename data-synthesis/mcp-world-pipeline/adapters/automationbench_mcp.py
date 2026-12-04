#!/usr/bin/env python3
"""Stdio MCP server wrapping AutomationBench simulated SaaS engine (WorldState).

Supports two exposure modes:
  - native:    exposes per-app atomic SaaS tools for the selected --apps
  - api_fetch: exposes AutomationBench meta-tools (api_search, api_fetch, base64_encode)

Zero benchmark task data is loaded; this server operates strictly on the
per-task JSON file passed via --state.
"""

from __future__ import annotations

import argparse
import asyncio
import fcntl
import functools
import inspect
import json
import os
import sys
from pathlib import Path
from typing import Any, Callable, get_type_hints

from mcp.server.mcpserver import MCPServer

from automationbench.schema.world import WorldState
from automationbench.tools import ALL_TOOLS
from automationbench.tools.api import API_TOOLS


SERVICE_FIELDS: tuple[str, ...] = tuple(
    sorted((str(f) for f in WorldState.model_fields if f != "meta"), key=len, reverse=True)
)

# Normalize common alias prefixes used in Zapier tool names
_ALIAS_TO_SERVICE = {
    "google_docs": "google_drive",
    "openai": "chatgpt",
}


def infer_service_for_tool(tool_name: str) -> str | None:
    for svc in SERVICE_FIELDS:
        if tool_name == svc or tool_name.startswith(svc + "_"):
            return svc
    for alias, svc in _ALIAS_TO_SERVICE.items():
        if tool_name.startswith(alias + "_"):
            return svc
    return None


def load_world(state_path: Path, allowed_services: set[str]) -> WorldState:
    if state_path.is_file() and state_path.stat().st_size > 0:
        raw = json.loads(state_path.read_text(encoding="utf-8"))
        world = WorldState.model_validate(raw)
    else:
        world = WorldState()
    if allowed_services:
        world.meta.allowed_services = set(allowed_services)
    return world


def save_world_atomic(state_path: Path, world: WorldState) -> None:
    state_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = state_path.with_suffix(state_path.suffix + f".tmp.{os.getpid()}")
    tmp.write_text(world.model_dump_json(indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, state_path)


def make_mcp_callable(
    fn: Callable[..., Any],
    *,
    state_path: Path,
    lock_path: Path,
    allowed_services: set[str],
) -> Callable[..., str]:
    sig = inspect.signature(fn)
    takes_world = "world" in sig.parameters
    try:
        hints = get_type_hints(fn)
    except Exception:
        hints = {}

    new_params = []
    new_hints: dict[str, Any] = {"return": str}
    is_api_fetch = (fn.__name__ == "api_fetch")
    for name, p in sig.parameters.items():
        if name == "world":
            continue
        resolved = hints.get(name, Any)
        # OpenCode v2.3.2 code-mode MCP auto-parses JSON-like string args into dict/list;
        # allow Any for api_fetch `params` and `body` and JSON-serialize them back to str before routing.
        if is_api_fetch and name in ("params", "body"):
            resolved = Any
        elif isinstance(resolved, str):
            resolved = Any
        new_params.append(p.replace(annotation=resolved))
        new_hints[name] = resolved
    new_sig = sig.replace(parameters=new_params, return_annotation=str)

    @functools.wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> str:
        if not takes_world:
            res = fn(*args, **kwargs)
            return res if isinstance(res, str) else json.dumps(res, ensure_ascii=False, default=str)

        lock_path.parent.mkdir(parents=True, exist_ok=True)
        with lock_path.open("a+", encoding="utf-8") as lock_file:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
            try:
                world = load_world(state_path, allowed_services)
                before_dump = world.model_dump_json()
                if is_api_fetch:
                    for k in ("params", "body"):
                        if k in kwargs and isinstance(kwargs[k], (dict, list)):
                            kwargs[k] = json.dumps(kwargs[k], ensure_ascii=False)
                res = fn(*args, world=world, **kwargs)
                after_dump = world.model_dump_json()
                if after_dump != before_dump:
                    save_world_atomic(state_path, world)
            finally:
                fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)

        return res if isinstance(res, str) else json.dumps(res, ensure_ascii=False, default=str)

    wrapper.__signature__ = new_sig  # type: ignore[attr-defined]
    wrapper.__annotations__ = new_hints
    return wrapper


def select_tools(apps: list[str], mode: str, max_tools_per_app: int = 0) -> list[Callable[..., Any]]:
    if mode == "api_fetch":
        return list(API_TOOLS)
    app_set = set(apps)
    per_app_count: dict[str, int] = {}
    selected: list[Callable[..., Any]] = []
    for fn in ALL_TOOLS:
        svc = infer_service_for_tool(fn.__name__)
        if svc is None or svc not in app_set:
            continue
        if max_tools_per_app > 0 and per_app_count.get(svc, 0) >= max_tools_per_app:
            continue
        per_app_count[svc] = per_app_count.get(svc, 0) + 1
        selected.append(fn)
    return selected


def dump_tool_schemas(server: MCPServer, schema_out: Path, server_name: str) -> None:
    tools = asyncio.run(server.list_tools())
    entries = []
    for t in tools:
        input_schema = getattr(t, "input_schema", None) or getattr(t, "inputSchema", None) or {
            "type": "object",
            "properties": {},
        }
        entries.append(
            {
                "server": server_name,
                "raw_name": t.name,
                "type": "function",
                "function": {
                    "name": t.name,
                    "description": t.description or f"MCP tool {t.name}",
                    "parameters": input_schema,
                },
            }
        )
    schema_out.parent.mkdir(parents=True, exist_ok=True)
    tmp = schema_out.with_suffix(schema_out.suffix + f".tmp.{os.getpid()}")
    tmp.write_text(json.dumps(entries, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, schema_out)


def build_server(
    *,
    state_path: Path,
    apps: list[str],
    mode: str,
    server_name: str,
    max_tools_per_app: int = 0,
) -> MCPServer:
    if not apps and state_path.is_file():
        raw = json.loads(state_path.read_text(encoding="utf-8"))
        apps = [k for k in raw.keys() if k in SERVICE_FIELDS and raw[k]]
    unknown = [a for a in apps if a not in SERVICE_FIELDS]
    if unknown:
        raise ValueError(f"Unknown AutomationBench apps: {unknown}")

    allowed_services = set(apps)
    # Ensure state file exists and is valid before serving
    if state_path.is_file():
        world = load_world(state_path, allowed_services)
        if not world.meta.allowed_services and allowed_services:
            world.meta.allowed_services = allowed_services
            save_world_atomic(state_path, world)

    lock_path = state_path.with_suffix(state_path.suffix + ".lock")
    server = MCPServer(server_name)
    for fn in select_tools(apps, mode, max_tools_per_app=max_tools_per_app):
        wrapped = make_mcp_callable(
            fn,
            state_path=state_path,
            lock_path=lock_path,
            allowed_services=allowed_services,
        )
        try:
            server.add_tool(wrapped, name=fn.__name__, description=(fn.__doc__ or fn.__name__).strip())
        except Exception as exc:
            print(f"[warn] skipping incompatible tool {fn.__name__}: {exc}", file=sys.stderr)
    return server


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", type=Path, required=True, help="Path to per-task world_state.json")
    parser.add_argument("--apps", default="", help="Comma-separated WorldState service names")
    parser.add_argument("--mode", choices=("native", "api_fetch"), default="native")
    parser.add_argument("--server-name", default="saas")
    parser.add_argument("--max-tools-per-app", type=int, default=0)
    parser.add_argument("--schema-out", type=Path, default=None, help="Dump OpenAI tool schemas JSON")
    parser.add_argument("--dump-only", action="store_true", help="Dump schema and exit without serving")
    args = parser.parse_args()

    apps = [a.strip() for a in args.apps.split(",") if a.strip()]
    server = build_server(
        state_path=args.state,
        apps=apps,
        mode=args.mode,
        server_name=args.server_name,
        max_tools_per_app=args.max_tools_per_app,
    )
    if args.schema_out is not None:
        dump_tool_schemas(server, args.schema_out, args.server_name)
    if args.dump_only:
        return
    server.run(transport="stdio")


if __name__ == "__main__":
    main()
