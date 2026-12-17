# General Work · Qwen3.5-4B

[第 5 章](https://neuqrui.github.io/Agentic-rl-recipe/#practice-overview) · [原始材料](https://huggingface.co/datasets/neuqrui/agent-data-synthesis-seeds) · [27B 数据与任务包](https://huggingface.co/datasets/neuqrui/general-work-qwen38-27b) · [数据卡](DATASET.md) · [训练日志和逐题分数](results/)

**公开训练集**包含 449 条示范（Office 207、MCP 242）和 398 个 RL 任务（Office 207、MCP 191）。MCP 23 与 Office 30 单独存放在 eval.tar.gz，与两个训练集均无 task ID 重叠。

**历史结果**对应原始 472 条 SFT v3，其中有 23 条与 MCP 评测任务同 ID。公开版尚未重新训练。4B Base 是初始模型。SFT v3 指第 3 个 epoch 结束的 Step 177。LenPen96K 从这份权重开始，RL 步数从头计数。

## 先复算结果

以下命令都从仓库根目录执行。复算只需要 Python 标准库。

```bash
python3 general-work/eval/summarize.py
python3 general-work/eval/compare.py --before step31 --after step98
python3 general-work/metrics/windows.py --out generated/chapter-5-curves
```

| 模型 | OfficeQA-Pro 标准 | OpenCode v3-fix | MCP 均分 · 满分 | Office 均分 · 完成 · 完成均分 |
|---|---:|---:|---:|---:|
| 4B Base | 32/133 | 6/133 | 0.3220 · 3/23 | 0.2963 · 19/30 · 0.4678 |
| 4B SFT v3 | 40/133 | 16/133 | **0.7685 · 15/23** | 0.2271 · 11/30 · 0.6195 |
| LenPen96K Step 31 | 45/133 | **23/133** | 0.7347 · 13/23 | 0.2564 · 10/30 · **0.7693** |
| LenPen96K Step 98 | **47/133** | 20/133 | 0.7425 · 9/23 | **0.3981 · 21/30** · 0.5687 |

[scores.csv](results/scores.csv) 只保留模型、评测、题目 ID、执行状态和分数。每个模型有 133 + 133 + 23 + 30 条。未提交和缺失分数按零计，Office 完成均分仅汇总 completed。SFT v3 的 Office 总分 6.8141 除以 30 后四舍五入为 0.2271，历史汇总为 0.2272。MCP 23 全部见于 SFT，均未进入 RL。Office 30 与两阶段训练集均无 ID 重叠。

两种 OfficeQA-Pro 设置的状态有不同含义。标准流程的 scored 表示存在有效评分。OpenCode 的 completed、timeout、failed 分别表示进程正常结束、超时、运行失败。汇总时以逐题 reward 计分，分母固定为 133。旧版 v3-fix 挂载的评测目录包含答案表。532 份运行日志中有 1 份出现题表文件名，该题得 0 分。这里保留原始实验的得分，公开代码已缩小挂载范围，未重跑评测。

## 1　原始资料与任务合成

用 `bash scripts/download-seeds.sh` 下载 2,695 个材料包。按[合成指南](../README.md)分别用独立目录运行 office 和 mcp 两条路线。先用 synthesize 生成任务和评分器，再用 infer 连接 Qwen3.8-27B，最后用 audit 复核。当前通用流水线支持其他出题模型。公开训练集的划分和筛选规则见[数据卡](DATASET.md)。

- [Office](../data-synthesis/office-task-pipeline/) 负责任务模板、文件处理、OpenCode 执行和轨迹导出。[MCP](../data-synthesis/mcp-world-pipeline/) 提供业务世界和服务适配器。
- [run_audit_400.py](run_audit_400.py) 是送入 RL 前的二次审题工具。它会在指定的任务副本内写回评分规则，使用 host 网络访问本机的 27B 服务。对新数据可用 `AUDIT_PORTS=8035 python3 general-work/run_audit_400.py --root /path/to/copy --limit 4`，副本根目录下应有 office 和 mcp。历史训练包已完成审题，无需重复运行。

## 2　还原训练数据

用 Python 3.12、PyArrow 和 Hugging Face CLI。下载时保留 rl 子目录。首次解包使用干净目录。只加载自己信任的任务包，并在独立的 Linux 环境中运行代码。

```bash
python3 -m pip install pyarrow huggingface_hub
export WORK_DATA="$PWD/generated/general-work"
hf download neuqrui/general-work-qwen38-27b --repo-type dataset --local-dir "$WORK_DATA"
bash general-work/run.sh prepare
python3 general-work/rebuild_sft.py "$WORK_DATA"
```

[prepare.py](prepare.py) 校验 SHA-256、按逐题结果检查 53 个评测 ID 与两阶段训练数据的交集。脚本从 398 个环境重建 RL 输入，与 rl/train.parquet 逐列比对，输出 office30.txt 与 mcp23.txt。[rebuild_sft.py](rebuild_sft.py) 从 442 条 Office 和 806 条 MCP 记录中恢复示范，逐列核对 sft.parquet。新生成的轨迹可用 [prepare_sft_data.py](examples/office_sft/prepare_sft_data.py) 转换，额外安装 pandas。

## 3　Multi-turn SFT

训练端使用 Linux、NVIDIA GPU、CUDA、Git、uv、Docker 和 iproute2。先按[镜像说明](../README.md#在新服务器准备)准备 Office、MCP 镜像和环境引擎。下列脚本会在独立目录检出 [Uni-Agent](https://github.com/verl-project/uni-agent/tree/fbed8b542c190049ee8daab1dacb37eebaf83f1b) 和 [verl](https://github.com/verl-project/verl/tree/2bc6ac46043e31855cea194236ff7548c91817c8)，应用[补丁](patches/)并链接本目录的 examples。两阶段分别用 2 张和 4 张 H200，27B 服务另行部署。

```bash
bash general-work/setup.sh
CUDA_VISIBLE_DEVICES=0,1 MODEL_PATH=/models/Qwen3.5-4B bash general-work/run.sh sft
```

脚本默认使用 uv 锁定环境，已有匹配的 torchrun 环境可设 `USE_UV=0`。训练输入是 sft.parquet，FSDP2 全参数 BF16，每个 batch 8 条，最大 98,304 tokens，右截断。保留思考和工具调用，[仅监督 assistant 输出](examples/office_sft/qwen35_multiturn_dataset.py)。固定版本的 sampler 和 DataLoader 使用 drop_last，449 条样本每轮更新 56 步，3 轮后产生 sft-449/global_step_168/huggingface。脚本使用独立输出目录，防止误用历史模型。

## 4　LenPen96K

```bash
bash general-work/run.sh setup-rl
export RUBRIC_JUDGE_URL=http://127.0.0.1:8035/v1
export RUN_DIR="$WORK_DATA/lenpen96k-449"
bash general-work/run.sh config
CUDA_VISIBLE_DEVICES=0,1,2,3 KEEP_CHECKPOINTS=100 TOTAL_STEPS=98 bash general-work/run.sh rl
```

运行前让单独的 Qwen3.8-27B Judge 以同名模型提供 Chat Completions 服务。默认读取上一步权重，可用 MODEL_PATH 指定其他本地目录。原运行每步保存，滚动保留 10 个 checkpoint。这里提高保留数以便同时评测 Step 31 和 98，需预留磁盘空间。历史配置的预算为 3 个 epoch，上面的命令在报告覆盖的 98 步停止。SwanLab 默认写入本地，云端运行时通过环境提供 SWANLAB_MODE 和身份凭据。

- [Runner](examples/office_grpo/mcp_grpo.py) 为每次执行重置环境，接入 Uni-Agent Gateway，选取工作段，排除标题和压缩摘要分支。8 个 prompt 各采样 8 次，并发 32。prompt 与 response 的上限分别为 8,192 和 88,064 tokens，单次生成上限 8,192。
- [混合评分](examples/office_grpo/rubric_judge.py) 按任务配置组合程序分和 Rubric 分。[长度与轮数惩罚](examples/office_grpo/length_turn_penalty.py) 在计算 GRPO 优势前处理同组达标样本，扣分上限为 0.1。更新使用 token-mean。
- [训练启动配置](run.sh) 包含实际超参。[框架补丁](patches/) 涵盖空 reasoning 字段、DP 批次填充、奖励处理与 SwanLab 恢复。

## 5　冻结评测

先按 [OfficeQA-Pro](../benchmarks/OfficeQA-Pro/) 的要求准备语料与工具。下面的命令以一个 checkpoint 为例。评测环境需安装支持 Qwen3.5 的 vLLM 和项目流水线依赖。两个服务分别在独立终端启动，使用同一组 MODEL 和 MODEL_PATH。

```bash
bash benchmarks/OfficeQA-Pro/run.sh --setup
bash benchmarks/OfficeQA-Pro/run.sh --check-data
export MODEL=qwen35-4b-sft449
export MODEL_PATH="$WORK_DATA/sft-449/global_step_168/huggingface"
CUDA_VISIBLE_DEVICES=0 bash general-work/eval/serve.sh standard
CUDA_VISIBLE_DEVICES=1 bash general-work/eval/serve.sh opencode
```

标准服务使用 131,072 tokens 上下文，OpenCode 使用 262,144。OpenCode 容器需要能访问宿主机，默认绑定到主路由接口。请在隔离的训练网络执行，避免向公网暴露模型服务。v3-fix 允许使用网络检索，域内任务采用离线模式。标准 OfficeQA-Pro 先建立索引，OpenCode 随后以只读方式加载索引和语料。复现脚本只挂载所需的评测实现文件，题目及参考答案表留在宿主机。

```bash
export STANDARD_BASE_URL=http://127.0.0.1:8011/v1
export BASE_URL="http://$(ip -4 route get 1.1.1.1 | awk '{for(i=1;i<=NF;i++) if($i=="src") print $(i+1)}'):8012/v1"
MODEL=qwen35-4b-sft449 bash general-work/eval/run.sh sft-449
```

每个模型使用独立标签和新输出目录。四组原始结果放在 `$WORK_DATA/results/<标签>/`。重新汇总时可多次传入 `--run 标签 目录`，并用 `--csv 新路径` 生成新的逐题 CSV。

## 6　训练曲线

[sft.csv](results/sft.csv) 记录 TensorBoard 的 177 步，[rl.csv](results/rl.csv) 记录 [SwanLab 运行 9x5qpga7](https://swanlab.cn/@67r/uni-agent-mcp-grpo/runs/9x5qpga7) 的 98 步。原始分和调整后得分都读取 length_turn_penalty 下的指标。报告同时展示逐步记录和 10 步后向移动平均。

```bash
python3 -m pip install tensorboard swanlab==0.8.4
python3 general-work/metrics/export.py --sft /path/to/events-directory \
    --rl /path/to/run.swanlab --out generated/exported-metrics
```

### 异步采样与稳定性

[stability.csv](results/stability.csv) 按运行和 step 保留 205 条记录，列名沿用 SwanLab 的指标名。四次运行的 step 独立计数。

| Run | 步数 | 实验设置 |
| --- | ---: | --- |
| oyiofo3u | 15 | DAPO，学习率 1e-5 |
| tj1foggo | 74 | MCP 191，40K 上下文，单轮 4K |
| pf8jzkui | 18 | 混合任务，262K 上下文，单轮 8K |
| 9x5qpga7 | 98 | LenPen96K，主实验 |

对参与更新的轨迹，记更新前的策略版本为 v，轨迹起止版本为 a、b。三个指标分别为 `trajectory_spans` = b − a + 1、`trajectory_staleness` = v − b 和 `trajectory_staleness_worst` = v − a。每步分别保留平均值和最大值。跨步统计时对每个 step 等权平均。

淘汰事件只在记录到事件的 step 填值。按派发时间淘汰的 prompt 见 `off_policy/evicted_samples`，执行失败另记在 `rollout_failure/evicted_samples`。主实验的长度惩罚前后得分请读取 rl.csv，stability.csv 中的 `critic/score/mean` 是 verl 的独立统计项。

从本地 SwanLab 文件重新导出时，可重复传入 `--run`。

```bash
python3 general-work/metrics/stability.py \
    --run oyiofo3u /path/to/dapo.swanlab --run tj1foggo /path/to/mcp.swanlab \
    --run pf8jzkui /path/to/long.swanlab --run 9x5qpga7 /path/to/lenpen.swanlab \
    --out generated/exported-metrics/stability.csv
```
