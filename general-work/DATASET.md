---
pretty_name: General Work · Qwen3.8-27B
tags:
- agentic-rl
- tool-use
- synthetic
configs:
- config_name: sft
  default: true
  data_files:
  - split: train
    path: sft.parquet
- config_name: rl
  data_files:
  - split: train
    path: rl/train.parquet
---

# General Work · Qwen3.8-27B

我们用 OpenCode 和 Qwen3.8-27B 采集 Office 文件处理与 MCP 业务操作轨迹。公开训练集包含 **449 条多轮 SFT 示范**和 **398 个可重置的 RL 任务**。两阶段训练集均按 task ID 排除了 MCP 23 和 Office 30。评测环境单独存放在 eval.tar.gz。

[原始材料](https://huggingface.co/datasets/neuqrui/agent-data-synthesis-seeds/tree/d9b1d6dd76c00fec31e9c28418e4c02339b75efd) · [复现代码](https://github.com/neuqrui/agent-data-synthesis/tree/main/general-work) · [实验报告](https://neuqrui.github.io/Agentic-rl-recipe/#practice-overview)

| 路线 | 公开 27B 记录 | completed | SFT | RL | 独立评测 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Office | 442 | 334 | 207 | 207 | 30 |
| MCP | 806 | 549 | 242 | 191 | 23 |
| 合计 | 1,248 | 883 | 449 | 398 | 53 |

## 训练集

- `office.jsonl.gz` 和 `mcp.jsonl.gz` 保存 27B 生成记录，包括失败和未交付的尝试。按行读取 gzip JSONL，使用 `task_id` 关联任务。`reward` 是程序原始评分，`reviewed_reward` 是 Office 复核分，缺失时为 null。`selected_sft` 和 `selected_rl` 表示是否入选对应的公开训练集。
- `sft.parquet` 是默认配置，共 10,249 个 assistant 回合。`messages` 保留推理、工具调用与工具返回，`tools` 为 JSON 字符串。已去掉运行目录和机器特有的路径信息。`sft_order.json` 保存筛选后的样本顺序。
- `rl/train.parquet` 包含任务指令和任务 ID。按 `manifest.jsonl` 将指令关联至 `tasks.tar.gz` 内的 `train/{office,mcp}/`。RL 从初态重新执行，任务经二次审题，评分规则可能与采集示范时不同。

## 评测集与历史结果

`eval.tar.gz` 仅含 `eval/office30/` 和 `eval/mcp23/`。训练与评测任务均包含 task.toml、instruction.md、environment 和 tests。OfficeQA-Pro 另从上游获取。

第 5 章历史实验使用 472 条 SFT v3 示范，其中 23 条与 MCP 评测任务同 ID。公开 SFT 集已移除这 23 条。Office 30 原本就未进入 SFT。RL 的 398 个训练 ID 与两个评测集均无重叠。原始 1,278 条生成记录中另有 7 条未进入 SFT 的 Office 评测尝试，和 23 条 MCP 记录一起从公开轨迹中排除。历史训练曲线与分数对应原实验，清理后的版本尚未重新训练。

## 校验与使用

`SHA256SUMS` 覆盖全部八个数据文件。使用代码仓库的 prepare.py 校验、解包、核对 RL 数据与任务划分，rebuild_sft.py 可从生成记录还原示范并逐列核对。

原始资料的来源和使用条件见材料清单。任务包包含可执行代码，请在隔离环境内运行，避免挂载个人文件或凭据。
