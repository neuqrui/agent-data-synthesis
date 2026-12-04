"""Plugins 4 & 5: Tau2 Retail & Airline Domain Engines (engine only, zero benchmark data)."""

from __future__ import annotations

import asyncio
import json
import sys
import tempfile
from pathlib import Path
from typing import Any

from env_registry.base import EnvPlugin, PoolEntryMeta


class _Tau2BasePlugin(EnvPlugin):
    domain_name: str = ""
    db_filename: str = ""

    def _get_db_cls(self):
        if self.domain_name == "retail":
            from tau2.domains.retail.data_model import RetailDB
            return RetailDB
        from tau2.domains.airline.data_model import FlightDB
        return FlightDB

    def inspect_schema(self, config: dict[str, Any]) -> str:
        db_cls = self._get_db_cls()
        return json.dumps(db_cls.model_json_schema(), indent=2)[:14000]

    def validate_and_digest(self, world_dir: Path, config: dict[str, Any]) -> tuple[bool, str, str]:
        db_cls = self._get_db_cls()
        db_path = world_dir / self.db_filename
        if not db_path.is_file():
            return False, f"Missing {self.db_filename}", ""
        try:
            db = db_cls.model_validate(json.loads(db_path.read_text(encoding="utf-8")))
        except Exception as exc:
            return False, f"Tau2 {self.domain_name} DB validation error: {exc}", ""
        dumped = db.model_dump(mode="json")
        lines = [f"## Plugin: `{self.meta.plugin_id}` (`{self.db_filename}`)"]
        non_empty = 0
        for k, v in dumped.items():
            if isinstance(v, (dict, list)):
                non_empty += int(len(v) > 0)
                lines.append(f"### `{k}` ({len(v)} entries)")
                txt = json.dumps(v, ensure_ascii=False, indent=1)
                lines.append("```json\n" + txt[:3000] + ("\n... (truncated)" if len(txt) > 3000 else "") + "\n```")
        if non_empty == 0:
            return False, f"{self.db_filename} is empty", ""
        return True, f"Validated {self.db_filename} ({non_empty} populated collections)", "\n".join(lines)

    def build_mcp_server_spec(self, state_mount: str, config: dict[str, Any]) -> dict[str, Any]:
        srv_name = config.get("server_name", self.meta.plugin_id)
        return {
            srv_name: {
                "type": "local",
                "command": [
                    "python3",
                    "/opt/mcp_adapters/tau2_mcp.py",
                    "--domain",
                    self.domain_name,
                    "--db",
                    f"{state_mount}/{self.db_filename}",
                    "--server-name",
                    srv_name,
                    "--schema-out",
                    f"{state_mount}/mcp_tools_schema_{srv_name}.json",
                ],
            }
        }

    def list_tool_signatures(self, config: dict[str, Any]) -> list[str]:
        adapters_dir = Path("/opt/mcp_adapters")
        if not adapters_dir.is_dir():
            adapters_dir = Path(__file__).resolve().parents[2] / "adapters"
        if str(adapters_dir) not in sys.path:
            sys.path.insert(0, str(adapters_dir))
        import tau2_mcp as tm

        srv_name = config.get("server_name", self.meta.plugin_id)
        with tempfile.TemporaryDirectory() as td:
            dbp = Path(td) / self.db_filename
            empty = {"products": {}, "users": {}, "orders": {}} if self.domain_name == "retail" else {"flights": {}, "users": {}, "reservations": {}}
            dbp.write_text(self._get_db_cls().model_validate(empty).model_dump_json(), encoding="utf-8")
            srv = tm.build_server(self.domain_name, dbp, server_name=srv_name)
            out = []
            for t in asyncio.run(srv.list_tools()):
                sch = getattr(t, "input_schema", None) or {}
                props = list((sch.get("properties") or {}).keys())
                out.append(f"{srv_name}:{t.name}(" + ", ".join(props[:10]) + (")" if len(props) <= 10 else ", ...)"))
            return out

    def state_storage_notes(self, config: dict[str, Any]) -> str:
        return f"- `{self.meta.plugin_id}`: JSON DB file is `Path(args.env_dir) / '{self.db_filename}'`."


class Tau2RetailPlugin(_Tau2BasePlugin):
    domain_name = "retail"
    db_filename = "tau2_retail.json"
    meta = PoolEntryMeta(
        plugin_id="tau2_retail",
        source="Tau2 Retail Engine (engine only, zero eval data)",
        display_name="E-Commerce Orders, Inventory & Refunds Engine",
        description=(
            "Stateful e-commerce engine managing products, variants, user profiles, payment methods, pending/delivered "
            "orders, returns, exchanges, and cancellations (`tau2_retail.json`)."
        ),
        role_slots=("ecommerce", "orders", "inventory"),
        domain_tags=("retail", "ecommerce", "consumer", "support", "refunds"),
        state_artifacts=("tau2_retail.json",),
    )


class Tau2AirlinePlugin(_Tau2BasePlugin):
    domain_name = "airline"
    db_filename = "tau2_airline.json"
    meta = PoolEntryMeta(
        plugin_id="tau2_airline",
        source="Tau2 Airline Engine (engine only, zero eval data)",
        display_name="Airline Flights, Reservations & Rebooking Engine",
        description=(
            "Stateful airline operations engine managing flights, seat inventory, passenger profiles, reservations, "
            "cancellations, rebookings, baggage, and compensation certificates (`tau2_airline.json`)."
        ),
        role_slots=("travel", "reservations", "booking"),
        domain_tags=("travel", "airline", "hospitality", "transport", "support"),
        state_artifacts=("tau2_airline.json",),
    )
