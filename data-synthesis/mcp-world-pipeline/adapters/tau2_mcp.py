#!/usr/bin/env python3
"""Stdio MCP server wrapping Tau2 domain engines (retail, airline) over a per-task JSON DB file.

Zero benchmark data is loaded; operates exclusively on the JSON file passed via --db.
"""

from __future__ import annotations

import argparse
import asyncio
import fcntl
import functools
import inspect
import json
import os
os.environ.setdefault('LOGURU_LEVEL', 'CRITICAL')
import sys
from pathlib import Path
from typing import Any, get_type_hints

from mcp.server.mcpserver import MCPServer


def _load_domain(domain: str):
    if domain == "retail":
        from tau2.domains.retail.data_model import RetailDB
        from tau2.domains.retail.tools import RetailTools
        return RetailDB, RetailTools
    if domain == "airline":
        from tau2.domains.airline.data_model import FlightDB
        from tau2.domains.airline.tools import AirlineTools
        return FlightDB, AirlineTools
    raise ValueError(f"Unsupported tau2 domain: {domain!r}")


def _save_atomic(db_path: Path, db_obj: Any) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = db_path.with_suffix(db_path.suffix + f".tmp.{os.getpid()}")
    tmp.write_text(db_obj.model_dump_json(indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, db_path)


def build_server(domain: str, db_path: Path, *, server_name: str | None = None) -> MCPServer:
    db_cls, tools_cls = _load_domain(domain)
    srv_name = server_name or f"tau2_{domain}"
    lock_path = db_path.with_suffix(db_path.suffix + ".lock")
    server = MCPServer(srv_name)

    # Probe methods on a dummy toolkit instance
    empty = {"products": {}, "users": {}, "orders": {}} if domain == "retail" else {"flights": {}, "users": {}, "reservations": {}}
    dummy_db = db_cls.model_validate(json.loads(db_path.read_text(encoding="utf-8"))) if db_path.is_file() else db_cls.model_validate(empty)
    tk_probe = tools_cls(dummy_db)
    tool_dict = tk_probe.tools  # dict[name, Tool]

    for tname, t_obj in sorted(tool_dict.items()):
        bound = getattr(tk_probe, tname, None)
        if bound is None or not callable(bound):
            continue
        raw_fn = bound.__func__
        sig = inspect.signature(raw_fn)
        try:
            hints = get_type_hints(raw_fn)
        except Exception:
            hints = {}

        new_params = []
        new_hints: dict[str, Any] = {"return": str}
        for pname, param in sig.parameters.items():
            if pname == "self":
                continue
            resolved = hints.get(pname, Any)
            if isinstance(resolved, str):
                resolved = Any
            new_params.append(param.replace(annotation=resolved))
            new_hints[pname] = resolved
        new_sig = sig.replace(parameters=new_params, return_annotation=str)

        def _make_caller(method_name: str):
            def caller(*args: Any, **kwargs: Any) -> str:
                lock_path.parent.mkdir(parents=True, exist_ok=True)
                with lock_path.open("a+", encoding="utf-8") as lf:
                    fcntl.flock(lf.fileno(), fcntl.LOCK_EX)
                    try:
                        db_obj = db_cls.model_validate(json.loads(db_path.read_text(encoding="utf-8")))
                        before = db_obj.model_dump_json()
                        tk = tools_cls(db_obj)
                        res = getattr(tk, method_name)(*args, **kwargs)
                        after = db_obj.model_dump_json()
                        if after != before:
                            _save_atomic(db_path, db_obj)
                    except Exception as exc:
                        return json.dumps({"error": str(exc)}, ensure_ascii=False)
                    finally:
                        fcntl.flock(lf.fileno(), fcntl.LOCK_UN)
                if hasattr(res, "model_dump"):
                    return res.model_dump_json()
                return res if isinstance(res, str) else json.dumps(res, ensure_ascii=False, default=str)

            caller.__name__ = method_name
            caller.__doc__ = (raw_fn.__doc__ or method_name).strip()
            caller.__signature__ = new_sig  # type: ignore[attr-defined]
            caller.__annotations__ = new_hints
            return caller

        try:
            server.add_tool(_make_caller(tname), name=tname, description=(raw_fn.__doc__ or tname).strip())
        except Exception as exc:
            print(f"[warn] skipping tau2 tool {tname}: {exc}", file=sys.stderr)

    return server


def dump_tool_schemas(server: MCPServer, schema_out: Path, server_name: str) -> None:
    tools = asyncio.run(server.list_tools())
    entries = []
    for t in tools:
        sch = getattr(t, "input_schema", None) or {"type": "object", "properties": {}}
        entries.append({
            "server": server_name,
            "raw_name": t.name,
            "type": "function",
            "function": {"name": t.name, "description": t.description or t.name, "parameters": sch},
        })
    schema_out.parent.mkdir(parents=True, exist_ok=True)
    tmp = schema_out.with_suffix(schema_out.suffix + f".tmp.{os.getpid()}")
    tmp.write_text(json.dumps(entries, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, schema_out)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--domain", choices=("retail", "airline"), required=True)
    p.add_argument("--db", type=Path, required=True)
    p.add_argument("--server-name", default=None)
    p.add_argument("--schema-out", type=Path, default=None)
    p.add_argument("--dump-only", action="store_true")
    args = p.parse_args()
    srv_name = args.server_name or f"tau2_{args.domain}"
    srv = build_server(args.domain, args.db, server_name=srv_name)
    if args.schema_out is not None:
        dump_tool_schemas(srv, args.schema_out, srv_name)
    if args.dump_only:
        return
    srv.run(transport="stdio")


if __name__ == "__main__":
    main()
