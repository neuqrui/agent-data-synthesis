"""Central extensible Environment & MCP Pool Registry."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from env_registry.base import EnvPlugin
from env_registry.plugins.automationbench_plugin import AutomationBenchPlugin
from env_registry.plugins.sqlite_erp_plugin import SqliteErpPlugin
from env_registry.plugins.tau2_plugins import Tau2AirlinePlugin, Tau2RetailPlugin
from env_registry.plugins.wiki_kb_plugin import WikiKbPlugin


def build_pool() -> dict[str, EnvPlugin]:
    plugins: list[EnvPlugin] = [
        AutomationBenchPlugin(),
        SqliteErpPlugin(),
        WikiKbPlugin(),
        Tau2RetailPlugin(),
        Tau2AirlinePlugin(),
    ]
    return {p.meta.plugin_id: p for p in plugins}


ENV_POOL: dict[str, EnvPlugin] = build_pool()


def pool_catalog() -> list[dict[str, Any]]:
    return [asdict(p.meta) for p in ENV_POOL.values()]


def get_plugin(plugin_id: str) -> EnvPlugin:
    if plugin_id not in ENV_POOL:
        raise KeyError(f"Unknown plugin_id {plugin_id!r}; available: {sorted(ENV_POOL)}")
    return ENV_POOL[plugin_id]
