# 可扩展多源 Env & MCP Pool × 全 3-Agent 确定性任务合成 Pipeline

这篇文档记录 MCP 环境与出题组件的原始设计。实际启动方式以[三阶段 README](../README.md)为准。

> **设计原则：质量优先、完全可扩展、100% 纯程序 `verify.py`（零 Rubric / 零 LLM Judge）、零评测数据污染。**
> 彻底解耦「底层可重置环境（Environment）」与「协议暴露层（MCP Server）」，通过统一的 `env_registry/` 插件池支持持续接入多个不同来源的开源模拟环境与 MCP 服务，并由 **3 个真正的 OpenCode Agent**（World-Builder Agent → Task-Author Agent → Reference Solver Agent）高质量端到端生成世界、题目与 SFT 轨迹。

---

## 1. 总体架构：多源 Env & MCP Pool + 全 3-Agent 闭环

```mermaid
flowchart LR
    subgraph POOL["可扩展多源 Env & MCP Pool (env_registry/)"]
        P1["Source 1: AutomationBench<br/>47 SaaS 模拟引擎<br/>(native + api_fetch 双模式)"]
        P2["Source 2: SQLite ERP<br/>自定义多表业务/账本库"]
        P3["Source 3: Wiki-KB<br/>全文可检索/可写政策知识库"]
        P4["Source 4: Tau2 Retail & Airline<br/>电商订单退换 / 航旅订票引擎"]
        P5["Source 5: 原始真实文件库<br/>source_packages.jsonl (.pdf/.xlsx/.csv)"]
        PN["Future Plugins...<br/>AppWorld / Toolathlon / Git / 任意离线 MCP"]
    end

    POOL -->|"pool_cli.py list-pool / schema"| A1["Agent-1: World-Builder Agent<br/>(OpenCode Agent)<br/>自主浏览 Pool 选 3~4 互补环境<br/>实读参考文件 + 写建库脚本<br/>自跑 validate-world 到 100% 合法"]
    A1 -->|"world_manifest.json +<br/>各插件状态 + world_digest.md"| A2["Agent-2: Task-Author Agent<br/>(OpenCode Agent)<br/>实读世界与 PDF/Excel 精确数值<br/>写「去保姆化」自然跨环境题面<br/>+ 确定性 verify.py + 自跑 gate-check"]
    A2 -->|"标准 harbor_task<br/>(初态 verify 必 FAIL)"| A3["Agent-3: Reference Solver Agent<br/>(OpenCode Agent)<br/>同时挂载多源 MCP<br/>状态隔离在 /var/run/mcp_state<br/>实跑解题 + verify.py 验真"]
    A3 -->|"reward=1.0 + 反作弊审计"| EXP["export_trajectories.py<br/>合并完整 MCP Schema<br/>导出统一 SFT JSONL"]
```

---

## 2. 可扩展「Env & MCP Pool」设计（`env_registry/`）

每个环境来源都封装为一个标准 `EnvPlugin`（定义在 `env_registry/base.py`），统一实现 5 个方法：
1. `meta: PoolEntryMeta`：声明 `plugin_id`、`source`、`role_slots`、`domain_tags`、`state_artifacts`、`supports_modes`；
2. `inspect_schema(config)`：输出该环境的精确 Pydantic / SQL / Markdown 结构规范，供 Agent-1 查阅；
3. `validate_and_digest(world_dir, config)`：强类型校验持久化状态文件合法性，并生成精确 `world_digest.md` 片段；
4. `build_mcp_server_spec(state_mount, config)`：生成标准 OpenCode v2.3.2 `mcp_config.json` 条目；
5. `list_tool_signatures(config)` & `state_storage_notes(config)`：输出精确 `server:tool(param1, param2, ...)` 签名及状态存储说明，供 Agent-2 编写不出错的 `verify.py`。

### 首批已入池的 5 大来源（全部在 `office-mcp-synth:1` 中零报错验证）
| Plugin ID | 来源 | 状态产物 | MCP Adapter | 暴露工具数 |
|---|---|---|---|---:|
| `automationbench_saas` | AutomationBench 纯引擎（零评测数据） | `world_state.json` | `adapters/automationbench_mcp.py` | 47 App / 549 工具（`native`）或 3 元工具（`api_fetch`） |
| `sqlite_erp` | 本地 SQLite 关系型业务库 | `erp.sqlite` | `adapters/sqlite_erp_mcp.py` | 4（`db_list_tables / describe / query / execute`） |
| `wiki_kb` | 本地全文可检索/可写 Markdown 政策库 | `wiki_kb/*.md` | `adapters/wiki_kb_mcp.py` | 4（`kb_list_docs / search / read / write`） |
| `tau2_retail` | Tau2 电商订单/库存/退换货纯引擎 | `tau2_retail.json` | `adapters/tau2_mcp.py` | 16（订单查询/取消/退换/改地址等） |
| `tau2_airline` | Tau2 航旅航班/预订/改签纯引擎 | `tau2_airline.json` | `adapters/tau2_mcp.py` | 14（航班搜索/订票/改签/退票/补偿等） |

> 后续接入新来源（`AppWorld`、`Toolathlon-Gym`、本地 Git 等），只需按 `env_registry/README_ADD_SOURCE.md` 新增 1 个插件文件并在 `env_registry/pool.py` 注册 1 行，**`build_worlds.py`、`synth_tasks.py`、`infer.py`、`export_trajectories.py` 全部零改动自动支持**！

---

## 3. 全 3-Agent 高质量合成流水线

### Agent-1：World-Builder Agent（`build_worlds.py` → OpenCode）
- 运行于 `office-mcp-synth:1`，挂载 `/opt/mcp_pipe:ro` 与检索好的参考文件 `reference_files/`；
- 自主调用 `pool_cli.py list-pool` 浏览全部环境来源，按公司行业组合 **3~4 个互补插件**（写入 `world_manifest.json`）；
- 调用 `pool_cli.py schema <plugin_id>` 核对精确字段类型，并用 Python 实读参考文件真实数字；
- 编写并运行 `build_world.py` 生成跨系统外键对齐的数据、藏在 `wiki_kb/` 里的带数值阈值与豁免条款的政策文档（含 1 份已作废干扰版本）、以及同名客户/已关闭工单等干扰记录；
- **强制自检**：必须运行 `pool_cli.py validate-world /work` 返回 `ok: true` 并产出 `world_digest.md` 才算完成；
- **随公司生成 `N + 10` 业务场景种子（`scenario_seeds.json`）**：校验通过后，由 `pool_cli.py world-index /work` 抽取该公司的精简环境索引（各插件 App 计数、SQLite 表结构、Wiki 政策标题、参考文件简介，不放全量原始记录），据此一次性规划并生成 **`N + 10` 个互不重叠、高难度、长程跨多 App/环境的真实业务场景种子** 随公司落盘，天然防重（无需额外 Dedup Gate）。

### Agent-2：Task-Author Agent（`synth_tasks.py` → OpenCode）
- 从公司目录的 `scenario_seeds.json` 中**随机无放回抽取**未用过的种子（`used_seeds.json` 记录已抽 ID），再以只读方式挂载公司世界 `/world_ro:ro`，通过 `pool_cli.py tools /world_ro` 获取精确 MCP 工具参数签名与存储规则，并可用 Python 直接核算参考文件真值；
- **严格「去保姆化 + 高难度长程跨应用」规范（无需 4B 难度标定）**：
  - 禁止写 `Steps 1 / 2 / 3 / 4` 分步操作清单，写成真实主管/同事的 1~2 段自然业务委托；
  - 禁止把政策阈值、计算公式、豁免例外明写在 `instruction.md`（必须藏在 `wiki_kb` / Gmail / Slack / SQLite / 参考文件里）；
  - 提示词明确要求**高难度、长程、跨 2~4 个不同 App / 环境 / 软件**（多步检索、隐藏政策核验、跨系统对齐/核算、干扰项过滤与精准多系统写入，典型专家轨迹 8~18 次工具调用），且严禁泄露内部主键 ID；
- 为每道题输出标准 `harbor_task/`（含 `task.toml`、`instruction.md`、`environment/`、`environment/mcp_config.json`、`tests/verify.py`）；
- **强制自检**：每道题必须自跑 `pool_cli.py gate-check /work/tasks/<task_id>` 通过（所有插件状态校验合法 + 未解题初态 `verify.py` 必须 `all_passed == False`）。

### Agent-3：Reference Solver Agent（`infer.py` → OpenCode + 反作弊隔离）
- `infer.py` 自动将 `environment/` 下所有插件状态文件（无论未来扩展多少插件，零硬编码）隔离拷贝到容器外的 `run_dir/mcp_state`，挂载到 `/var/run/mcp_state`（不在 `/work` 内，防止 `ls /work` 暴露状态文件）；
- OpenCode v2.3.2 同时连接本题所有跨源 MCP Server（如 `saas` + `erp_db` + `wiki_kb` + `tau2_retail`），真实多步探索与写入；
- 跑完在容器内只读挂载执行 `tests/verify.py`，统计反作弊审计（`cheated_state_access == False`），并由 `export_trajectories.py` 自动合并所有 `mcp_tools_schema_*.json` 与 OpenCode `execute` schema 导出统一 SFT 轨迹。

---

## 4. 关键文件清单（均位于 `data-synthesis/mcp-world-pipeline/`）

- [Dockerfile](../data-synthesis/docker/mcp/Dockerfile)：MCP 镜像 `office-mcp-synth:1`，基于 `office-synth:1`。
- `env_registry/`：`base.py`、`pool.py`、`pool_cli.py`、`README_ADD_SOURCE.md`、`plugins/{automationbench,sqlite_erp,wiki_kb,tau2}_plugin(s).py`
- `adapters/`：`automationbench_mcp.py`、`sqlite_erp_mcp.py`、`wiki_kb_mcp.py`、`tau2_mcp.py`
- `company_profiles.yaml`、`retrieve_world_files.py`、`llm_client.py`
- `build_worlds.py`（Agent-1）、`synth_tasks.py`（Agent-2 + Agent-3 + 审计与导出）
- 对 `office-task-pipeline/{pipeline.py, infer.py, export_trajectories.py}` 的 3 处完全向后兼容增量扩展（插件无关状态拷贝 + OpenCode v2.3.2 MCP 支持 + 完整工具 schema 导出）
