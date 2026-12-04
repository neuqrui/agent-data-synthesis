# Agent Data Synthesis

从已审核的材料组包生成 Office 文件任务，或用现有 MCP Server 和组包生成可重置的业务世界与工具任务。两条路线共用审题、推理和轨迹复核。Office 的模板匹配、Designer 和 Writer 沿用 [K2-Horizon §5.9](https://arxiv.org/html/2611.21003v1#S5.SS9) 的阶段设计。MCP 的环境插件和业务世界结构见 [MCP 设计](docs/mcp-design.md)。

## 数据合成流程图

```mermaid
flowchart TB
    seeds["已审核的材料组包<br/>清单 + 原始附件"]

    subgraph synthesis["1 · synthesize · 合成并审题"]
        office["Office · OpenCode Agent<br/>元模板匹配 → Designer → Writer"]
        mcp["MCP · 直调 LLM + 程序校验<br/>复用 MCP Server → 重建业务世界 → 生成场景并出题"]
        check["共享审题 Agent · 合成模型<br/>检查可解性、交付、评分和泄露，修订候选任务"]
        approved["程序验收通过<br/>Harbor 任务包 + 审核清单"]
        office --> check
        mcp --> check
        check -->|"结构检查、初态零分"| approved
    end

    subgraph inference["2 · infer · 推理和评分"]
        solver["OpenCode 解题 Agent · 独立推理模型<br/>读取附件，按任务调用 MCP 工具"]
        results["程序评分<br/>完整轨迹 + 最终交付或状态 + 原始分数"]
        solver --> results
    end

    subgraph auditing["3 · audit · 复核"]
        audit["复核 Agent · 默认复用合成模型<br/>对照题面、评分器、轨迹和前后状态"]
        replay["仅修改评分器<br/>程序重放原轨迹并记录复核分"]
        rerun["修改题面或初始环境<br/>生成修订任务清单"]
        training["审核通过且达阈值<br/>训练轨迹 JSONL"]
        blocked["评分绕过、证据不足或缺少分数<br/>保留复核记录"]
        audit -->|"分数合理"| training
        audit -->|"评分器缺陷"| replay
        replay -->|"重放验收通过"| training
        replay -->|"重放验收失败"| blocked
        audit -->|"任务或环境缺陷"| rerun
        audit -->|"排除"| blocked
    end

    seeds --> office
    seeds --> mcp
    approved --> solver
    results --> audit
    rerun -.->|"用修订任务重新推理"| solver
```

## 在新服务器准备

需要 Linux、Docker、Git 和 Python 3.11+。Office 首次运行会下载固定版本的上游模板。MCP 还需要安装 Python 依赖。

```bash
python3 -m pip install -r data-synthesis/workflow/requirements.txt
```

用 `bash scripts/download-seeds.sh` 匿名下载已有的公开组包，或通过已有的受控渠道迁移 `datasets/`，保留清单与附件的相对路径。两条路线都读取同一份组包清单。详情见 [材料组包说明](docs/dataset-card.md)。

- **Office 镜像**。用 `bash data-synthesis/docker/build.sh` 构建 `office-runtime:1` 和 `office-synth:1`。
- **MCP 镜像**。可从原服务器用 `docker save` 导出现有的 `office-runtime:1`、`office-synth:1` 和 `office-mcp-synth:1`，在新服务器用 `docker load` 导入。也可以用下面的命令从获准使用的 engine-only 构建目录重建。该目录要含小写的 `automationbench/` 与 `tau2/`，使用与原镜像一致的引擎代码，不包含评测题库或轨迹。

```bash
docker build -t office-mcp-synth:1 \
  -f data-synthesis/docker/mcp/Dockerfile /path/to/engine-only-context
```

镜像标签可通过 `OFFICE_RUNTIME_IMAGE`、`OFFICE_SYNTH_IMAGE`、`MCP_SYNTH_IMAGE` 覆盖。阶段之间保持同一组标签和镜像版本。材料附件、密钥、模型调用日志、world、任务包和轨迹放在 Git 忽略的目录。真实 API 密钥由服务器注入环境变量。OpenCode 运行需要网关支持流式 Chat Completions 和工具调用。MCP 的快速构建和快速出题也会调用非流式 Chat Completions。

设置实际的 OpenAI 兼容网关地址及模型 ID。密钥变量 `SYNTH_KEY` 与 `INFER_KEY` 需在环境中已设好，两个地址可以使用同一家网关。使用本地 vLLM 时用形如 `http://127.0.0.1:8000/v1` 的地址，并省略相应的 `--api-key-env`。

```bash
export SYNTH_URL='https://your-gateway.example/v1'
export SYNTH_MODEL='your-glm-5.3-model-id'
export INFER_URL='https://your-inference-gateway.example/v1'
export INFER_MODEL='your-separate-solver-model-id'
export RUN_DIR=generated/glm53-mcp
```

默认用标准 OpenAI 兼容请求。只有网关明确支持相应格式时才加 `--api-style glm` 或 `--api-style vllm`。首次可用少量候选验证模型、工具调用、镜像和材料都能跑通。每个批次选一个 `--route`，两条路线并跑时使用各自的 `--run-dir`。

## 1. 合成并审题

```bash
python3 -B data-synthesis/workflow/run.py synthesize \
  --run-dir "$RUN_DIR" --route mcp --count 1000 \
  --packages datasets/seed-screen/source_packages.jsonl \
  --base-url "$SYNTH_URL" --model "$SYNTH_MODEL" --api-key-env SYNTH_KEY \
  --workers 4
```

将 `--route mcp` 换成 `--route office` 即走 Office。Office 复用组包和元模板生成 Harbor 题。MCP 用 GLM 重建 world、生成场景、出题，再复用原有 MCP Server 和环境插件运行结构校验。两条路线都把候选题交给同一个审题 Agent。它检查输入、可解性、交付契约、评分规则和答案泄露，并可修改任务副本。程序再检查格式、初态零分和可得的 Office 参考成品，通过后才发布。

`--count` 是**通过审题的任务数**。默认最多处理三倍数量的候选，可提高 `--max-candidates` 并复跑同一条命令。已通过的任务直接复用。候选用尽时命令返回非零并保留现有产出。主输出为 `synthesis/approved_tasks.jsonl` 和 `synthesis/tasks/`，审题证据在 `synthesis/candidates/`。

## 2. 用另一模型推理和评分

```bash
python3 -B data-synthesis/workflow/run.py infer \
  --run-dir "$RUN_DIR" \
  --base-url "$INFER_URL" --model "$INFER_MODEL" --api-key-env INFER_KEY \
  --workers 4
```

从审核清单读取任务并校验文件摘要。OpenCode Agent 获得题面、附件和任务配置的工具。MCP 初态拷贝到每题独立的状态目录。Office 用交付文件评分，MCP 用解题后的状态与交付文件评分。输出 `inference/results.jsonl`、`inference/trajectories.jsonl` 和每题的运行记录。重跑保留完整且有分数的结果，失败的尝试归档后重试。

## 3. Agent 复核分数和轨迹完整性

```bash
python3 -B data-synthesis/workflow/run.py audit \
  --run-dir "$RUN_DIR" \
  --base-url "$SYNTH_URL" --model "$SYNTH_MODEL" --api-key-env SYNTH_KEY \
  --workers 4
```

复核 Agent 读任务、评分器、完整轨迹、初始环境、最终交付和状态，检查初态拿分、错误通过、有效解被扣分、无关写入未扣分、权重偏差、任务与评分错位、环境缺陷、答案泄露和评分绕过。Agent 可以提交可重放验证的任务修订；本步骤示例复用合成模型，也可单独指定审计模型。

- 只改评分器时，程序在原状态和交付上重放，保存原分与复核分。原轨迹得分不变时，修复需用初态或单项反例证明有实际效果。
- 修改题面或初始环境时，原轨迹退出训练导出，修订进入 `audit/rerun_tasks.jsonl`。用第二阶段命令加 `--rerun-audit` 重新推理，再用第三阶段命令加同一参数复核。
- 确认有绕过、证据不足或缺少有效分数的轨迹保留审计记录，排除在训练导出之外。审计不能穷举所有可绕过路径。

主输出为 `audit/audit_results.jsonl`、`audit/repaired_tasks/` 和 `audit/audited_trajectories.jsonl`。训练轨迹只取审核通过且达到 `--min-reward` 的结果，默认阈值 1.0。有留出评测时，提供 `--exclude-ids path/to/heldout-ids.txt`，每行一个任务 ID。

## 项目结构

```text
data-synthesis/
  workflow/               三阶段入口、共享审题与轨迹复核、Agent 提示词
  office-task-pipeline/   Office 模板匹配、Designer、Writer、评分和公用推理导出
  mcp-world-pipeline/     world 构建、场景生成、出题、环境注册表和 MCP Server
  docker/                 Office 和 MCP 的容器镜像定义
  seed-pilot/             原始材料采集和下载工具
  seed-screen/            组包筛查工具
docs/                      材料说明和 MCP 设计
examples/                  人工构造的 Office 小样
scripts/                   组包下载与固定版本模板准备
```

已有的单阶段工具保留用于调试。正式批次用三条命令与同一个运行目录交接。
