# Onboarding a New Environment & MCP Server into the Pool

To add a new offline environment (e.g., `AppWorld`, `Toolathlon-Gym`, a GitHub MCP server with a local SQLite/JSON/filesystem backend):

1. **Adapter (`adapters/<name>_mcp.py`)**: If the backend is not already a stdio MCP server, wrap its tools with `mcp.server.mcpserver.MCPServer`, persisting mutations atomically to a path inside `/var/run/mcp_state/` and writing OpenAI tool schemas to `--schema-out`.
2. **Plugin (`env_registry/plugins/<name>_plugin.py`)**: Subclass `EnvPlugin` (see `wiki_kb_plugin.py` or `tau2_plugins.py` for ~80-line examples) and implement:
   - `meta: PoolEntryMeta` (plugin_id, source, role_slots, domain_tags, state_artifacts)
   - `inspect_schema(config)`
   - `validate_and_digest(world_dir, config)`
   - `build_mcp_server_spec(state_mount, config)`
   - `list_tool_signatures(config)`
3. **Register (`env_registry/pool.py`)**: Add one line instantiating your plugin inside `build_pool()`.

Once registered, **World-Builder Agent**, **Task-Author Agent**, **Fail-Fast Gate**, **OpenCode Solver**, and **Trajectory Export** pick it up automatically with ZERO changes to the main pipeline!
