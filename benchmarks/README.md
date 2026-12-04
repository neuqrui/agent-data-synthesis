# Benchmarks

同一个入口支持以下 9 套评测。可以重复传 `--suite` 选多套。`local` 是默认的 Office30 和 MCP30，`public` 选择 7 套公开基准，`all` 运行全部。各套保留原来的任务、Agent 和评分口径。

- **Office30、MCP30**（`office30`、`mcp30`）各 30 道自研任务。
- **AutomationBench**（`automationbench`）600 道任务，按每题的严格通过结果评分。 [评测目录](AutomationBench/)
- **OfficeQA Pro**（`officeqa-pro`）133 道题，使用原答案评分器。首次准备需接受 Hugging Face 数据集的访问条款并设置 `HF_TOKEN`。 [评测目录](OfficeQA-Pro/)
- **JobBench**（`jobbench`）官方 main split 的 65 道任务，使用单独的 rubric judge。 [评测目录](JobBench/)
- **SkillsBench**（`skillsbench`）v1.1 的 79 道任务，完整评测每题三次。任务环境使用 Docker。 [评测目录](SkillsBench/)
- **Tau3-Banking**（`tau3-banking`）97 道任务，需用户模拟与评审 API。 [评测目录](Tau3-Banking/)
- **BFCL-V4**（`bfcl-v4`）官方 `all_scoring` 的 5,217 条用例，完整运行需联网搜索 API。 [评测目录](BFCL-V4/)
- **Harvey-LAB**（`harvey-lab`）固定的 120 道任务，需 Podman 和评审 API。 [评测目录](Harvey-LAB/)

## 准备公开基准

各公开评测目录都包含 `task_ids.txt` 和 `run.sh`。从项目根目录运行 `--setup` 会下载固定版评测器和材料、应用本地补丁，并运行各套件自己的安装程序。默认下载路径是 Git 忽略的 `generated/benchmarks/public-suites/`，可用 `--public-suites-dir` 修改。安装后可以从各评测目录的本地 `data` 链接打开材料，命令也会打印实际路径。题目正文和受访问条款约束的语料随安装下载。 [上游固定版本](https://api.github.com/repositories/1435187943/commits/20b35783b959645bc018f89b38f44b88ecb7a37f)

先安装 `uv`。Ubuntu 上可按所选套件安装以下系统依赖，Harvey-LAB 使用 Podman，SkillsBench 使用 Docker。

```bash
sudo apt-get install -y git curl nodejs npm docker.io podman jq pandoc libreoffice \
  qpdf unzip fonts-liberation poppler-utils ripgrep bubblewrap socat build-essential
```

```bash
python3 -B benchmarks/run_benchmark.py --setup \
  --suite automationbench --suite officeqa-pro --suite jobbench --suite skillsbench

python3 -B benchmarks/run_benchmark.py --check-data \
  --suite automationbench --suite officeqa-pro --suite jobbench --suite skillsbench
```

JobBench 的 judge 通过 `BOYUE_BASE_URL`、`BOYUE_API_KEY` 和 `JOBBENCH_JUDGE_MODEL` 配置。复现 100 服务器口径时，将这三项指向单独部署的 `Qwen3.8-27B` judge。本地无鉴权的 judge 可用 `BOYUE_API_KEY=EMPTY`。可用 `JOBBENCH_DATA` 指向已准备好的、包含全部 65 道 main 任务的 `dataset/` 目录。模型的评测地址仍由命令行 `--base-url` 单独设置。

### 100 服务器的两处修改

- **OfficeQA Pro** 保留 `OFFICEQA_MAX_TOKENS`，同时传给模型请求和结果配置。统一入口默认设为 **32,768**，沿用历史的 temperature 0、最近两轮交互、0.05 评分容差和 12 个 worker。 [补丁](OfficeQA-Pro/launcher.patch)
- **AutomationBench** 保留 `AB_INCREMENTAL=1`，启用时把每题结果写到该次评测的 `incremental/`。统一入口默认单轮输出 **32,768**、16 个 worker。选 `--api-style vllm` 时沿用历史 `top_k=20`、`top_p=0.95`，可通过 `MODEL_EXTRA_BODY` 覆盖。 [补丁](AutomationBench/launcher.patch)

## Office30 和 MCP30 数据

这套 benchmark 冻结了原来用 `qwen3_safe` 评测的 60 道题，Office 和 MCP 各 30 道。每题目录含 Harbor 题面、参考附件、初始环境和程序化评分器。 [Office30 任务](tasks/office30) · [MCP30 任务](tasks/mcp30)

- **Office30** 根据参考材料产出办公文件，由任务中的断言给交付文件评分。
- **MCP30** 在隔离的模拟业务环境里使用 MCP 工具，由 `verify.py` 检查最终状态和交付物。

`manifest.jsonl` 固定任务 ID、相对路径和文件内容摘要。`holdout-ids.txt` 可用于从合成轨迹的训练导出中排除这 60 道题。

## 跑评测

在项目根目录运行。镜像和 Office 模板的准备方式同 [项目 README](../README.md#在新服务器准备)。Office30 使用 Office runtime 和 synth 镜像。MCP30 还使用 `office-mcp-synth:1`。

```bash
python3 -B benchmarks/run_benchmark.py --check-data

python3 -B benchmarks/run_benchmark.py \
  --suite local \
  --model qwen-bench \
  --base-url http://127.0.0.1:8000/v1 \
  --output generated/benchmark-qwen
```

合跑自研和公开评测时用 `--suite all`。冒烟测试可以限定套件并加 `--limit 1`。例如用同一个 vLLM 模型跑 AutomationBench 和 OfficeQA Pro：

```bash
python3 -B benchmarks/run_benchmark.py \
  --suite automationbench --suite officeqa-pro --limit 1 \
  --model qwen-bench --base-url http://127.0.0.1:8000/v1 --api-style vllm \
  --output generated/benchmark-qwen-smoke
```

Office30 和 MCP30 默认 **单轮最多输出 32,768 token**、temperature **0.7**、开启 thinking、使用 6 个 worker，默认单题超时分别为 1,800 秒和 1,200 秒。`--max-tokens` 可覆盖这两套以及 OfficeQA Pro、AutomationBench 的单轮输出上限。SkillsBench 和 JobBench 的原生入口也使用 32,768，其他公开套件保留各自的生成协议和预算。模型的总上下文包含输入和输出。

结果写入 `--output/<suite>/`。Office30 和 MCP30 生成 `results.jsonl`、`trajectories.jsonl`，公开套件保留各自的 `summary.json` 和详细产物。对比多个模型时给每个模型独立的输出目录。使用远程 HTTPS 网关时，用 `--api-key-env` 指定模型密钥的环境变量名。

## Qwen 的 safe-parser

[`qwen3_safe_reasoning_parser.py`](qwen3_safe_reasoning_parser.py) 是 vLLM 的服务端插件。Qwen 在思考后漏掉 `</think>` 就开始输出 `<tool_call>` 时，插件会把 `<tool_call>` 保留在正文里，交给 `qwen3_coder` 工具解析器。已有评测使用 vLLM 0.19.0。

```bash
vllm serve "$MODEL_PATH" \
  --served-model-name qwen-bench \
  --host 0.0.0.0 --port 8000 \
  --max-model-len 262144 \
  --enable-auto-tool-choice \
  --tool-call-parser qwen3_coder \
  --reasoning-parser-plugin "$PWD/benchmarks/qwen3_safe_reasoning_parser.py" \
  --reasoning-parser qwen3_safe
```

插件只需要部署在服务 Qwen 的 vLLM 端。评测端通过 OpenAI 兼容 API 接收工具调用。

## 保留评测题

三阶段流程导出训练轨迹时使用 `audit --exclude-ids benchmarks/holdout-ids.txt`。评测任务带参考附件和评分器，训练数据构建时不要把这个目录加入训练源。
