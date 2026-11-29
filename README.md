# Agent Data Synthesis

从公开办公材料生成可评测的办公任务。流程参考 [K2-Horizon §5.9.1–5.9.2](https://arxiv.org/abs/2611.21003) 的文件操作任务构造。源文件先筛选和组包，生成时才从 57 个元模板中匹配。Designer 读取附件并写设计空间，`cast.py` 用稳定的组包 ID 抽取变体。Writer 根据抽样简报写题面、评分规则、交付要求及参考附件，并生成可供下游评分的 Harbor 目录。

## 快速开始

需要 Docker、Python 3.11+ 和 [DeepSeek API key](https://platform.deepseek.com/)。Designer 和 Writer 通过 Docker 内的 OpenCode 2.3.2 调用 `deepseek-v4-pro`。单条试跑使用仓库内两份合成 CSV，无需下载全量数据。

```bash
git clone https://github.com/neuqrui/agent-data-synthesis.git
cd agent-data-synthesis
bash scripts/setup-upstream.sh
bash data-synthesis/docker/build.sh

read -rsp 'DeepSeek API key: ' DEEPSEEK_API_KEY; echo
export DEEPSEEK_API_KEY

python3 -B data-synthesis/office-task-pipeline/pipeline.py generate \
  --seed-packages examples/demo/source_packages.jsonl \
  --seed-id 23666325b09e603d7150 \
  --template-id b1_performance_analysis_presentation.md \
  --out generated/demo --stage stage1

python3 -B data-synthesis/office-task-pipeline/pipeline.py generate \
  --out generated/demo --stage stage2
```

省略 `--stage` 即可一次运行两阶段。`--model deepseek-flash` 可用于低成本试跑，该模式关闭思考，单轮输出上限为 16,384 token。实际推理会把附件摘录和工具结果提交至所配置的 DeepSeek 服务。生成运行可能产生 API 费用。

K2-Horizon §5.9.2 的 Designer 和 Writer 都用 Kimi K2.6。公开的 Forge 配置给出了阶段超时，论文与该配置都未给出两阶段的单轮输出上限、`temperature` 和 `top_p`。以下是本项目给 DeepSeek 设置的运行预算。代理主循环的每次模型请求都有输出上限，思考和回复共用这一预算。OpenCode 会在后续工具轮回传 `reasoning_content`。 [K2-Horizon §5.9.2](https://arxiv.org/html/2611.21003v1#S5.SS9.SSS2) · [上游 Forge 配置](https://github.com/ifm-ai/file-manipulation-pipeline/blob/c0bcfb24c0ed093303d5990839db9c820537bd9c/office-files-pipeline/office_files_pipeline/configs/instantiate/forge-mini.toml)

| 阶段 | 模型 | 上下文 | 输入预算 | 单轮 `max_tokens` | 思考强度 | 超时 |
| --- | --- | ---: | ---: | ---: | --- | ---: |
| Designer | `deepseek-v4-pro` | 262,144 | 229,376 | 32,768 | `high` | 60 分钟 |
| Writer | `deepseek-v4-pro` | 262,144 | 196,608 | 65,536 | `high` | 70 分钟 |

思考模式的采样由 DeepSeek 管理。阶段预算可在 [teacher.toml](data-synthesis/office-task-pipeline/teacher.toml) 修改。

## 每组数据生成什么

一个组包有一份主文件和零到三份辅助文件。每个匹配成功的组包在该批次生成一条任务。

| 阶段 | 文件 | 含义 |
| --- | --- | --- |
| Designer | `stage1/outputs/design_space.json` | 针对这一组附件的可变化设计轴 |
| 采样和 Designer | `stage1/outputs/design_brief.md` | `cast.py` 抽中的变体及附件使用简报 |
| Writer | `stage2/outputs/prompt.md` | 解题者收到的题面 |
| Writer | `stage2/outputs/rubric.md` | 带权重的评分准则及可核对的数据 |
| Writer | `stage2/outputs/deliverable_shape.md` | 交付格式、结构及内容要求 |
| Writer | `stage2/outputs/reference_files/` | 题面公开附件，按任务模式复制或加工 |
| Writer | `stage2/outputs/completed_work/` | 任务模式需要时生成的参考成品 |
| 导出 | `harbor_task/`、`manifest.json` | 下游任务目录和生成记录 |

仓库提供[自造数据的完整样题](examples/generated-demo/README.md)，可查看设计空间、简报、题面、评分规则和参考分析。这个样题手写用于展示格式，快跑命令可用同一组输入生成自己的任务。

## 全量数据和批处理

全量材料拟作为单独的 Hugging Face Dataset 发布。当前有 2,695 个组包和 4,072 份去重附件。[数据说明及上传、下载命令](docs/dataset-card.md)。有原交接归档时，可以仅把材料解压到仓库根目录。

```bash
tar --zstd -xf /path/to/office-task-handoff.tar.zst \
  --strip-components=1 office-task-handoff/datasets
```

批量入口先用宿主机上的 [OpenCode 2.3.2](https://github.com/anomalyco/opencode/releases/tag/v2.3.2) 匹配模板，之后各任务继续用 Docker 生成。`--match-only` 可预览匹配结果，移除 `--limit` 即对全量运行。每项结果记录在 `template_matches.jsonl` 和 `generation_results.jsonl`。

```bash
python3 -B data-synthesis/office-task-pipeline/generate_batch.py \
  --packages datasets/seed-screen/source_packages.jsonl \
  --out generated/batch --limit 10 --workers 2 --match-only

python3 -B data-synthesis/office-task-pipeline/generate_batch.py \
  --packages datasets/seed-screen/source_packages.jsonl \
  --out generated/batch --limit 10 --workers 2
```

在宿主机运行环境安装 `openpyxl` 后可给最终生成加 `--check`，在 Harbor 导出前做静态检查和独立模型审查。样题的训练验收还需要独立解题及评分验证。

## Docker 镜像

仓库包含两份 Dockerfile 和 [GHCR 发布工作流](.github/workflows/containers.yml)。`office-runtime` 提供办公文件库及解题基础环境。`office-synth` 继承它并加入 OpenCode 和 uv，Designer 与 Writer 各自启动独立容器。GitHub Actions 成功发布且 Packages 开放读取后可直接拉取。

```bash
export OFFICE_RUNTIME_IMAGE=ghcr.io/neuqrui/agent-data-synthesis:runtime-1
export OFFICE_SYNTH_IMAGE=ghcr.io/neuqrui/agent-data-synthesis:synth-1
docker pull "$OFFICE_RUNTIME_IMAGE"
docker pull "$OFFICE_SYNTH_IMAGE"
```

元模板和阶段资产由安装脚本从 [IFM 文件操作流水线](https://github.com/ifm-ai/file-manipulation-pipeline/tree/c0bcfb24c0ed093303d5990839db9c820537bd9c) 拉取固定版本，按上游许可使用。
