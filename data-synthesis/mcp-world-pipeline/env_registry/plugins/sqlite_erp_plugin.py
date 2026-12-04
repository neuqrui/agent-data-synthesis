"""Plugin 2: Stateful SQLite ERP / Business Ledger Database."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from env_registry.base import EnvPlugin, PoolEntryMeta


class SqliteErpPlugin(EnvPlugin):
    meta = PoolEntryMeta(
        plugin_id="sqlite_erp",
        source="Local SQLite Relational Engine",
        display_name="SQLite Business / ERP Database",
        description=(
            "Custom multi-table relational SQLite database (`erp.sqlite`) storing accounts, invoices, orders, "
            "inventory, telemetry, SLA credits, or audit logs. Exposed via `db_list_tables`, `db_describe_table`, "
            "`db_query`, and `db_execute`."
        ),
        role_slots=("database", "erp", "analytics"),
        domain_tags=("finance", "ops", "inventory", "billing", "analytics", "enterprise"),
        state_artifacts=("erp.sqlite",),
        supports_modes=("readwrite", "readonly"),
    )

    def inspect_schema(self, config: dict[str, Any]) -> str:
        return (
            "Create `/work/erp.sqlite` (using stdlib `sqlite3`) with 3-5 clean normalized tables "
            "(e.g., `accounts`, `invoices`/`orders`, `credits`/`adjustments`, `audit_log`) containing 8-20 rows each "
            "whose entity names, emails, and IDs cross-link cleanly with the other selected environments."
        )

    def validate_and_digest(self, world_dir: Path, config: dict[str, Any]) -> tuple[bool, str, str]:
        db_path = world_dir / "erp.sqlite"
        if not db_path.is_file():
            return False, "Missing erp.sqlite", ""
        try:
            with sqlite3.connect(db_path) as conn:
                conn.row_factory = sqlite3.Row
                tables = [
                    r[0] for r in conn.execute(
                        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
                    ).fetchall()
                ]
                if not tables:
                    return False, "erp.sqlite has zero tables", ""
                lines = ["## Plugin: `sqlite_erp` (`erp.sqlite`)"]
                total_rows = 0
                for t in tables:
                    cols = [r[1] + ":" + r[2] for r in conn.execute(f'PRAGMA table_info("{t}")').fetchall()]
                    cnt = conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
                    total_rows += cnt
                    rows = [dict(r) for r in conn.execute(f'SELECT * FROM "{t}" LIMIT 15').fetchall()]
                    lines.append(f"### Table `{t}` ({cnt} rows) — columns: {cols}")
                    lines.append("```json\n" + json.dumps(rows, ensure_ascii=False, indent=1)[:2500] + "\n```")
                if total_rows == 0:
                    return False, "erp.sqlite tables are all empty", ""
                return True, f"Validated erp.sqlite ({len(tables)} tables, {total_rows} rows)", "\n".join(lines)
        except Exception as exc:
            return False, f"SQLite validation error: {exc}", ""

    def build_mcp_server_spec(self, state_mount: str, config: dict[str, Any]) -> dict[str, Any]:
        srv_name = config.get("server_name", "erp_db")
        cmd = [
            "python3",
            "/opt/mcp_adapters/sqlite_erp_mcp.py",
            "--db",
            f"{state_mount}/erp.sqlite",
            "--server-name",
            srv_name,
            "--schema-out",
            f"{state_mount}/mcp_tools_schema_{srv_name}.json",
        ]
        if config.get("mode") == "readonly":
            cmd.append("--readonly")
        return {srv_name: {"type": "local", "command": cmd}}

    def list_tool_signatures(self, config: dict[str, Any]) -> list[str]:
        srv_name = config.get("server_name", "erp_db")
        sigs = [
            f"{srv_name}:db_list_tables()",
            f"{srv_name}:db_describe_table(table)",
            f"{srv_name}:db_query(sql, params_json, limit)",
        ]
        if config.get("mode") != "readonly":
            sigs.append(f"{srv_name}:db_execute(sql, params_json)")
        return sigs

    def state_storage_notes(self, config: dict[str, Any]) -> str:
        return "- `sqlite_erp`: SQLite database file is `Path(args.env_dir) / 'erp.sqlite'`."
