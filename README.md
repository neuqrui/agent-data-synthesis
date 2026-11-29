# Agent Data Synthesis

从办公材料合成可评测任务。流程参考 [K2-Horizon §5.9.1–5.9.2](https://arxiv.org/html/2611.21003v1#S5.SS9)：先匹配 57 个元模板，再让 Designer 设计变体、`cast.py` 抽样、Writer 写题，最后导出 Harbor 任务。三个模型阶段都在 OpenCode Docker 中运行。

## 下载后一键运行

需要 Git、Docker 和 Python 3.11+。全量下载使用 `curl`、`zstd` 和 GNU tar。运行时会提示输入 [OpenRouter API key](https://openrouter.ai/keys)，并在下载私有数据时使用本机 Hugging Face 登录凭据或提示输入获准访问的 [HF read token](https://huggingface.co/settings/tokens)。

```bash
git clone https://github.com/neuqrui/agent-data-synthesis.git
cd agent-data-synthesis
bash data-synthesis/run.sh
```

脚本会拉取固定版本的上游模板，准备两个 OpenCode / Office 镜像，从 [Hugging Face Dataset](https://huggingface.co/datasets/neuqrui/agent-data-synthesis-seeds) 下载并校验材料，然后批量生成。只想试跑一次可执行 `bash data-synthesis/run.sh --demo`，它使用仓库里的两份自造 CSV。加 `--limit 10` 可限制全量材料里本次处理的组包数，加 `--workers 4` 可调整并行数。用同一输出目录重跑会继续使用已有模板匹配和已完成阶段。

默认从 OpenRouter 调用 [Kimi K2.6](https://openrouter.ai/moonshotai/kimi-k2.6)。有支持 K2.6 的 Moonshot API key 时，也可设置 `MOONSHOT_API_KEY` 后运行，将从 Moonshot 直接调用同一模型。推理会向所选 API 服务发送附件摘录和工具结果，并可能产生费用。

| 阶段 | 上下文 | 单轮输出上限 | 思考 |
| --- | ---: | ---: | --- |
| 匹配模板 | 65,536 | 1,800 | 关闭 |
| Designer | 262,144 | 32,768 | 开启 |
| Writer | 262,144 | 65,535 | 开启 |

Designer 和 Writer 的超时分别为 60 和 70 分钟。输出预算可在 [teacher.toml](data-synthesis/office-task-pipeline/teacher.toml) 调整。

## 每个组包生成什么

正式任务写到 `generated/batch/runs/<组包 ID>/`，试跑写到 `generated/demo/runs/<组包 ID>/`。可先点开[自造样题](examples/generated-demo/README.md)看各个文件。

| 阶段 | 文件 | 内容 |
| --- | --- | --- |
| Designer | `stage1/outputs/design_space.json` | 根据附件提取的变体轴 |
| 采样和 Designer | `stage1/outputs/design_brief.md` | 选中的变体及写作简报 |
| Writer | `stage2/outputs/prompt.md`、`rubric.md` | 解题题面与加权评分规则 |
| Writer | `stage2/outputs/deliverable_shape.md`、`reference_files/` | 交付规格和随题附件 |
| Writer | `stage2/outputs/completed_work/` | 任务模式需要时生成的参考成品 |
| 导出 | `harbor_task/`、`manifest.json` | 下游任务目录与生成记录 |

两个镜像位于 [GHCR](https://github.com/neuqrui/agent-data-synthesis/pkgs/container/agent-data-synthesis)，标签分别为 `runtime-1` 与 `synth-1`。全量材料与再分发状态见[数据说明](docs/dataset-card.md)。模板、提示词与采样器由启动脚本从[上游固定版本](https://github.com/ifm-ai/file-manipulation-pipeline/tree/c0bcfb24c0ed093303d5990839db9c820537bd9c)拉取。
