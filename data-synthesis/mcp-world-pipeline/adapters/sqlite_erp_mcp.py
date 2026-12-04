#!/usr/bin/env python3
"""Stdio MCP server exposing a stateful SQLite business/ERP database."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import sqlite3
from pathlib import Path
from typing import Any

from mcp.server.mcpserver import MCPServer


_READ_ONLY_RE = re.compile(r"^\s*(SELECT|WITH|PRAGMA|EXPLAIN)\b", re.IGNORECASE)
_WRITE_RE = re.compile(r"^\s*(INSERT|UPDATE|DELETE|REPLACE)\b", re.IGNORECASE)


def _connect(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path), timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _parse_params(params_json: str) -> list[Any] | dict[str, Any]:
    if not params_json or not params_json.strip():
        return []
    parsed = json.loads(params_json)
    if not isinstance(parsed, (list, dict)):
        raise ValueError("params_json must be a JSON array or object")
    return parsed


def build_server(db_path: Path, *, server_name: str = "erp_db", readonly: bool = False) -> MCPServer:
    server = MCPServer(server_name)

    def db_list_tables() -> str:
        """List all user tables in the SQLite database along with their row counts."""
        with _connect(db_path) as conn:
            rows = conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            ).fetchall()
            result = []
            for r in rows:
                tname = r["name"]
                cnt = conn.execute(f"SELECT COUNT(*) AS c FROM \"{tname}\"").fetchone()["c"]
                result.append({"table": tname, "row_count": cnt})
        return json.dumps({"tables": result}, ensure_ascii=False)

    def db_describe_table(table: str) -> str:
        """Return schema columns, foreign keys, and up to 3 sample rows for a given table."""
        if not re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", table):
            return json.dumps({"error": f"Invalid table name: {table}"})
        with _connect(db_path) as conn:
            cols = [dict(r) for r in conn.execute(f"PRAGMA table_info(\"{table}\")").fetchall()]
            if not cols:
                return json.dumps({"error": f"Table not found: {table}"})
            fks = [dict(r) for r in conn.execute(f"PRAGMA foreign_key_list(\"{table}\")").fetchall()]
            sample = [dict(r) for r in conn.execute(f"SELECT * FROM \"{table}\" LIMIT 3").fetchall()]
        return json.dumps(
            {"table": table, "columns": cols, "foreign_keys": fks, "sample_rows": sample},
            ensure_ascii=False,
            default=str,
        )

    def db_query(sql: str, params_json: str = "[]", limit: int = 100) -> str:
        """Execute a read-only SELECT/WITH SQL query and return matching rows as JSON."""
        if not _READ_ONLY_RE.match(sql):
            return json.dumps({"error": "Only SELECT/WITH/PRAGMA/EXPLAIN queries are allowed in db_query."})
        try:
            params = _parse_params(params_json)
            with _connect(db_path) as conn:
                cur = conn.execute(sql, params)
                rows = [dict(r) for r in cur.fetchmany(max(1, min(limit, 500)))]
                truncated = cur.fetchone() is not None
            return json.dumps({"row_count": len(rows), "truncated": truncated, "rows": rows}, ensure_ascii=False, default=str)
        except Exception as exc:
            return json.dumps({"error": str(exc)}, ensure_ascii=False)

    server.add_tool(db_list_tables)
    server.add_tool(db_describe_table)
    server.add_tool(db_query)

    if not readonly:
        def db_execute(sql: str, params_json: str = "[]") -> str:
            """Execute a single INSERT, UPDATE, or DELETE statement and commit changes."""
            if not _WRITE_RE.match(sql):
                return json.dumps({"error": "Only INSERT/UPDATE/DELETE statements are allowed in db_execute."})
            try:
                params = _parse_params(params_json)
                with _connect(db_path) as conn:
                    cur = conn.execute(sql, params)
                    conn.commit()
                    return json.dumps(
                        {"rows_affected": cur.rowcount, "last_row_id": cur.lastrowid},
                        ensure_ascii=False,
                    )
            except Exception as exc:
                return json.dumps({"error": str(exc)}, ensure_ascii=False)

        server.add_tool(db_execute)

    return server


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


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True, help="Path to SQLite database file")
    parser.add_argument("--server-name", default="erp_db")
    parser.add_argument("--readonly", action="store_true")
    parser.add_argument("--schema-out", type=Path, default=None)
    parser.add_argument("--dump-only", action="store_true")
    args = parser.parse_args()

    server = build_server(args.db, server_name=args.server_name, readonly=args.readonly)
    if args.schema_out is not None:
        dump_tool_schemas(server, args.schema_out, args.server_name)
    if args.dump_only:
        return
    server.run(transport="stdio")


if __name__ == "__main__":
    main()
