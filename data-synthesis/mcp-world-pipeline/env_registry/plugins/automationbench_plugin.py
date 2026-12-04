"""Plugin 1: AutomationBench 47-App Enterprise SaaS Simulation Engine (native + api_fetch MCP)."""

from __future__ import annotations

import asyncio
import json
import sys
import tempfile
from pathlib import Path
from typing import Any

from env_registry.base import EnvPlugin, PoolEntryMeta

ROLE_APP_MAP = {
    "comms": ["slack", "gmail", "google_calendar", "zoom", "twilio"],
    "crm": ["hubspot", "salesforce", "calendly"],
    "ticketing": ["zendesk", "freshdesk", "intercom", "helpscout", "gorgias", "zoho_desk", "reamaze"],
    "pm": ["jira", "asana", "trello", "monday", "basecamp3", "pipefy"],
    "accounting": ["quickbooks", "xero", "wave"],
    "hr": ["bamboohr", "recruitee"],
    "docs": ["confluence", "notion", "google_drive", "google_sheets", "airtable", "docusign"],
    "marketing": ["google_ads", "linkedin_ads", "mailchimp", "buffer"],
}
ALL_APPS = tuple(sorted({a for apps in ROLE_APP_MAP.values() for a in apps}))


class AutomationBenchPlugin(EnvPlugin):
    meta = PoolEntryMeta(
        plugin_id="automationbench_saas",
        source="AutomationBench (engine only, zero eval data)",
        display_name="Enterprise SaaS Suite (47 Simulated Apps)",
        description=(
            "Pydantic WorldState simulating 47 enterprise SaaS apps across CRM, Ticketing, PM, Accounting, HR, "
            "Docs, Comms, and Marketing. Supports both `native` atomic MCP tools and `api_fetch` REST meta-tools."
        ),
        role_slots=tuple(ROLE_APP_MAP.keys()),
        domain_tags=("enterprise", "saas", "sales", "support", "finance", "hr", "ops", "marketing"),
        state_artifacts=("world_state.json",),
        supports_modes=("native", "api_fetch"),
        sub_services=ALL_APPS,
    )

    def inspect_schema(self, config: dict[str, Any]) -> str:
        from automationbench.schema.world import WorldState

        apps = list(config.get("apps") or [])
        if not apps:
            return json.dumps({"role_app_catalog": ROLE_APP_MAP, "note": "Pass apps list to inspect exact Pydantic fields."}, indent=2)

        out = []
        for app in apps:
            fi = WorldState.model_fields.get(app)
            if fi is None:
                continue
            model_cls = fi.annotation
            if not hasattr(model_cls, "model_json_schema"):
                for a in getattr(model_cls, "__args__", ()):
                    if hasattr(a, "model_json_schema"):
                        model_cls = a
                        break
            schema = model_cls.model_json_schema()
            defs = schema.get("$defs", {})
            compact_defs = {}
            for k, v in defs.items():
                props = {}
                for pk, pv in (v.get("properties") or {}).items():
                    if pv.get("enum"):
                        t = "enum" + str(pv["enum"])
                    else:
                        t = pv.get("type") or pv.get("$ref") or pv.get("anyOf") or "any"
                        if isinstance(t, list):
                            t = "|".join(str(x.get("enum") or x.get("type") or x.get("$ref") or "any") for x in t if isinstance(x, dict))
                        if pv.get("format"):
                            t = f"{t}({pv['format']})"
                    props[pk] = t
                compact_defs[k] = {"required": v.get("required", []), "properties": props}
            top_props = {}
            for pk, pv in (schema.get("properties") or {}).items():
                if pv.get("type") == "array" and isinstance(pv.get("items"), dict):
                    it = pv["items"]
                    top_props[pk] = "list[" + str(it.get("$ref") or it.get("type")) + "]"
                elif pv.get("type") == "object" and isinstance(pv.get("additionalProperties"), dict):
                    ap = pv["additionalProperties"]
                    top_props[pk] = "dict[str, " + str(ap.get("$ref") or ap.get("type")) + "]"
                else:
                    top_props[pk] = pv.get("type") or pv.get("$ref") or "any"
            out.append({"app": app, "state_class": model_cls.__name__, "fields": top_props, "models": compact_defs})
        return json.dumps(out, indent=2)

    def validate_and_digest(self, world_dir: Path, config: dict[str, Any]) -> tuple[bool, str, str]:
        from automationbench.schema.world import WorldState

        state_path = world_dir / "world_state.json"
        if not state_path.is_file():
            return False, "Missing world_state.json", ""
        try:
            raw = json.loads(state_path.read_text(encoding="utf-8"))
            # Auto-normalize google_sheets row.cells keyed by column letters ('A','B',...) to worksheet.headers names
            gs = raw.get("google_sheets") if isinstance(raw, dict) else None
            if isinstance(gs, dict):
                ws_headers = {}
                for w in gs.get("worksheets") or []:
                    if isinstance(w, dict) and w.get("id") and isinstance(w.get("headers"), list) and w["headers"]:
                        ws_headers[(w.get("spreadsheet_id"), w.get("id"))] = w["headers"]
                mutated_gs = False
                for r in gs.get("rows") or []:
                    if not isinstance(r, dict) or not isinstance(r.get("cells"), dict) or not r["cells"]:
                        continue
                    hdrs = ws_headers.get((r.get("spreadsheet_id"), r.get("worksheet_id")))
                    if not hdrs:
                        continue
                    cells = r["cells"]
                    if all(isinstance(k, str) and len(k) == 1 and "A" <= k <= "Z" for k in cells.keys()):
                        new_cells = {}
                        for k, v in cells.items():
                            idx = ord(k) - ord("A")
                            new_cells[hdrs[idx] if idx < len(hdrs) else k] = v
                        r["cells"] = new_cells
                        mutated_gs = True
                if mutated_gs:
                    try:
                        state_path.write_text(json.dumps(raw, indent=2, ensure_ascii=False), encoding="utf-8")
                    except OSError:
                        pass
            world = WorldState.model_validate(raw)
        except Exception as exc:
            return False, f"WorldState validation error: {exc}", ""

        apps = list(config.get("apps") or [])
        if apps:
            world.meta.allowed_services = set(apps)
            try:
                state_path.write_text(world.model_dump_json(indent=2) + "\n", encoding="utf-8")
            except OSError:
                pass

        dumped = world.model_dump(mode="json")
        non_empty = []
        lines = ["## Plugin: `automationbench_saas` (`world_state.json`)"]
        for app in apps or sorted(k for k in dumped if k != "meta" and dumped[k]):
            app_data = dumped.get(app) or {}
            counts = []
            if isinstance(app_data, dict):
                for k, v in app_data.items():
                    if isinstance(v, (list, dict)) and len(v) > 0:
                        counts.append(f"{k}={len(v)}")
            if counts:
                non_empty.append(app)
            lines.append(f"### SaaS App: `{app}` (" + (", ".join(counts) if counts else "empty") + ")")
            txt = json.dumps(app_data, ensure_ascii=False, indent=1)
            if len(txt) > 4000:
                txt = txt[:4000] + "\n... (truncated)"
            lines.append("```json\n" + txt + "\n```")

        if apps and len(non_empty) < min(2, len(apps)):
            return False, f"Too few populated SaaS apps: {non_empty} out of {apps}", ""
        return True, f"Validated WorldState ({len(non_empty)} populated apps: {non_empty})", "\n".join(lines)

    def build_mcp_server_spec(self, state_mount: str, config: dict[str, Any]) -> dict[str, Any]:
        apps = list(config.get("apps") or [])
        distractor = config.get("distractor_app")
        exposed = list(dict.fromkeys(apps + ([distractor] if distractor else [])))
        mode = config.get("mode", "native")
        srv_name = config.get("server_name", "saas")
        return {
            srv_name: {
                "type": "local",
                "command": [
                    "python3",
                    "/opt/mcp_adapters/automationbench_mcp.py",
                    "--state",
                    f"{state_mount}/world_state.json",
                    "--apps",
                    ",".join(exposed),
                    "--mode",
                    mode,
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
        import automationbench_mcp as ab

        apps = list(config.get("apps") or [])
        distractor = config.get("distractor_app")
        exposed = list(dict.fromkeys(apps + ([distractor] if distractor else [])))
        mode = config.get("mode", "native")
        srv_name = config.get("server_name", "saas")
        with tempfile.TemporaryDirectory() as td:
            st = Path(td) / "s.json"
            st.write_text("{}", encoding="utf-8")
            srv = ab.build_server(state_path=st, apps=exposed, mode=mode, server_name=srv_name)
            out = []
            for t in asyncio.run(srv.list_tools()):
                sch = getattr(t, "input_schema", None) or {}
                props = list((sch.get("properties") or {}).keys())
                out.append(f"{srv_name}:{t.name}(" + ", ".join(props[:10]) + (")" if len(props) <= 10 else ", ...)"))
            return out

    def state_storage_notes(self, config: dict[str, Any]) -> str:
        extra_routes = ""
        if config.get("mode") == "api_fetch":
            try:
                import json5
                from automationbench.tools.api.search import SCHEMAS_DIR
                routes_lines = []
                for app in list(config.get("apps") or []):
                    sp = SCHEMAS_DIR / f"{app}.jsonc"
                    if sp.is_file():
                        sd = json5.loads(sp.read_text(encoding="utf-8"))
                        eps = [f"{e.get('method','GET')} {e.get('path','')}" for e in (sd.get("endpoints") or [])[:10]]
                        routes_lines.append(f"  - {app}: {', '.join(eps)}")
                if routes_lines:
                    extra_routes = "\n  Available api_fetch endpoints (do NOT read /opt/engines/):\n" + "\n".join(routes_lines)
            except Exception:
                pass
        return (
            "- `automationbench_saas`: state file is `Path(args.env_dir) / 'world_state.json'`. "
            "Zapier-backed apps (`jira`, `confluence`, `asana`, `trello`, `monday`, `notion`, `airtable`, `quickbooks`, "
            "`xero`, `wave`, `docusign`, `bamboohr`, `recruitee`, `freshdesk`, `intercom`) record writes under "
            "`world_state[app]['actions'][action_key]` (`[{'params': {...}}]`), whereas first-class apps (`slack`, `gmail`, "
            "`zendesk`, `hubspot`, `salesforce`, `google_calendar`, `google_sheets`) mutate their typed lists directly. "
            "IMPORTANT for `google_sheets`: `world_state['google_sheets']['rows'][*]['cells']` uses the worksheet's `headers` names as dict keys "
            "(e.g. `{'Metric': 'PSNDex', 'Value': 3058.3}`), NEVER column letters `'A'/'B'`! Both `patch.py` and `verify.py` MUST use header-named keys." + extra_routes
        )
