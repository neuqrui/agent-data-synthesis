"""Plugin 3: Searchable & Writable Markdown Knowledge/Policy Base (`wiki_kb/`)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from env_registry.base import EnvPlugin, PoolEntryMeta


class WikiKbPlugin(EnvPlugin):
    meta = PoolEntryMeta(
        plugin_id="wiki_kb",
        source="Local Markdown Policy & Runbook Wiki",
        display_name="Company Policy & Runbook Wiki (Full-Text Searchable)",
        description=(
            "Directory of Markdown SOPs, SLA policies, approval matrices, exemption rules, and runbooks (`wiki_kb/*.md`). "
            "Unlike Zapier stub tools, `kb_search` and `kb_read_doc` return 100% full policy text, and `kb_write_doc` "
            "persists updates for deterministic verification."
        ),
        role_slots=("policy_kb", "wiki", "docs"),
        domain_tags=("compliance", "sop", "policy", "support", "finance", "hr", "ops", "enterprise"),
        state_artifacts=("wiki_kb",),
        supports_modes=("readwrite", "readonly"),
    )

    def inspect_schema(self, config: dict[str, Any]) -> str:
        return (
            "Create directory `/work/wiki_kb/` containing 3-6 realistic Markdown documents (`*.md`), including at least "
            "2 detailed policy/SOP docs with explicit numeric thresholds, tier definitions, exception/exemption clauses, "
            "and 1-2 distractor/outdated policy docs so agents must search and verify the active policy version."
        )

    def validate_and_digest(self, world_dir: Path, config: dict[str, Any]) -> tuple[bool, str, str]:
        kb_dir = world_dir / "wiki_kb"
        if not kb_dir.is_dir():
            return False, "Missing wiki_kb/ directory", ""
        docs = sorted(kb_dir.glob("*.md"))
        if not docs:
            return False, "wiki_kb/ contains zero .md files", ""
        lines = ["## Plugin: `wiki_kb` (`wiki_kb/*.md`)"]
        for p in docs:
            txt = p.read_text(encoding="utf-8", errors="replace")
            lines.append(f"### Doc `{p.stem}` (`wiki_kb/{p.name}`)")
            lines.append("```markdown\n" + txt[:2500] + ("\n... (truncated)" if len(txt) > 2500 else "") + "\n```")
        return True, f"Validated wiki_kb ({len(docs)} markdown docs)", "\n".join(lines)

    def build_mcp_server_spec(self, state_mount: str, config: dict[str, Any]) -> dict[str, Any]:
        srv_name = config.get("server_name", "wiki_kb")
        cmd = [
            "python3",
            "/opt/mcp_adapters/wiki_kb_mcp.py",
            "--kb-dir",
            f"{state_mount}/wiki_kb",
            "--server-name",
            srv_name,
            "--schema-out",
            f"{state_mount}/mcp_tools_schema_{srv_name}.json",
        ]
        if config.get("mode") == "readonly":
            cmd.append("--readonly")
        return {srv_name: {"type": "local", "command": cmd}}

    def list_tool_signatures(self, config: dict[str, Any]) -> list[str]:
        srv_name = config.get("server_name", "wiki_kb")
        sigs = [
            f"{srv_name}:kb_list_docs()",
            f"{srv_name}:kb_search(query, max_results)",
            f"{srv_name}:kb_read_doc(doc_id)",
        ]
        if config.get("mode") != "readonly":
            sigs.append(f"{srv_name}:kb_write_doc(doc_id, content, mode)")
        return sigs

    def state_storage_notes(self, config: dict[str, Any]) -> str:
        return "- `wiki_kb`: Markdown docs are stored under `Path(args.env_dir) / 'wiki_kb' / '<doc_id>.md'`."
