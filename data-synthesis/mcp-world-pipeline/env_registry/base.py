"""Standard EnvPlugin interface decoupling Environment Backends + MCP Servers from synthesis pipeline."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class PoolEntryMeta:
    plugin_id: str
    source: str
    display_name: str
    description: str
    role_slots: tuple[str, ...]
    domain_tags: tuple[str, ...]
    state_artifacts: tuple[str, ...]          # relative file/dir names stored in world_dir & staged into /var/run/mcp_state
    supports_modes: tuple[str, ...] = ("native",)
    sub_services: tuple[str, ...] = ()        # optional sub-apps (e.g. 47 SaaS apps in AutomationBench)


class EnvPlugin(ABC):
    meta: PoolEntryMeta

    @abstractmethod
    def inspect_schema(self, config: dict[str, Any]) -> str:
        """Return exact schema / construction guide for World-Builder Agent (runs inside container)."""

    @abstractmethod
    def validate_and_digest(self, world_dir: Path, config: dict[str, Any]) -> tuple[bool, str, str]:
        """Validate persisted state in world_dir; return (ok, message_or_error, markdown_digest)."""

    @abstractmethod
    def build_mcp_server_spec(self, state_mount: str, config: dict[str, Any]) -> dict[str, Any]:
        """Return {server_name: {'type': 'local', 'command': [...]}} for OpenCode v2.3.2 mcp_config.json."""

    @abstractmethod
    def list_tool_signatures(self, config: dict[str, Any]) -> list[str]:
        """Return exact `server:tool(param1, param2, ...)` signatures for Task-Author Agent."""

    def state_storage_notes(self, config: dict[str, Any]) -> str:
        """Optional verifier hints (e.g. Zapier actions storage, SQLite path) for Task-Author Agent."""
        return ""
