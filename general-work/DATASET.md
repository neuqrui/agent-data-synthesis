---
pretty_name: General Work · Qwen3.8-27B
tags:
- agentic-rl
- tool-use
- synthetic
configs:
- config_name: default
  data_files:
  - split: train
    path: sft.parquet
---

# General Work · Qwen3.8-27B

我们用 OpenCode 和 Qwen3.8-27B 采集了 1,278 条办公文件处理与业务工具调用记录。数据集默认展示用于 Qwen3.5-4B SFT v3 的 472 条多轮示范。RL 阶段从任务初态重新采样，每个任务包含指令、环境和评分器。

[原始材料与来源说明](https://huggingface.co/datasets/neuqrui/agent-data-synthesis-seeds/tree/d9b1d6dd76c00fec31e9c28418e4c02339b75efd) · [复现代码](https://github.com/neuqrui/agent-data-synthesis/tree/main/general-work) · [实验报告](https://neuqrui.github.io/Agentic-rl-recipe/#practice-overview)

| 路线 | 27B 记录 | completed | SFT | RL | 域内评测 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Office | 449 | 336 | 207 | 207 | 30 |
| MCP | 829 | 572 | 265 | 191 | 23 |

## 文件与关联方式

- `office.jsonl.gz` 和 `mcp.jsonl.gz` 包含完整采集批次，保留失败和未交付记录。按行读取 gzip JSONL，使用 `task_id` 关联任务。`reward` 是程序原始评分，`reviewed_reward` 是 Office 复核分，缺失时为 null。`selected_sft` 和 `selected_rl` 记录实际训练集成员资格。
- `sft_order.json` 保存 SFT 的行序。`sft.parquet` 包含 task_id、messages、tools、enable_thinking、model、assistant_turns 和 source。messages 中保留推理、工具调用与工具返回，tools 存为 JSON 字符串。已去掉运行目录和机器特有的路径信息。
- `tasks.tar.gz` 内的 `train/{office,mcp}/` 是经过审题的 398 个训练任务，`eval/{office30,mcp23}/` 是两套域内评测。每个任务包含 task.toml、instruction.md、environment 和 tests。按 `manifest.jsonl` 的顺序生成 RL Parquet。相同 ID 可对应审题前后的不同版本。
- `SHA256SUMS` 覆盖上述六个数据文件。使用代码仓库的 prepare.py 校验、解包并检查划分，rebuild_sft.py 可从原始生成记录还原示范并逐列核对。

## 评测与使用范围

Office 30 的 task ID 与两阶段训练集都不重叠。MCP 23 的全部 ID 已出现在 SFT 中，均未进入 RL。它衡量熟悉任务上的表现，只对 RL 留出。OfficeQA-Pro 单独从上游获取，包内不提供其语料和答案。

原始资料的来源和使用条件见材料清单。模型生成的解法、评分器和业务世界可能含有错误。任务包包含可执行代码，在隔离环境内运行，避免挂载个人文件或凭据。
