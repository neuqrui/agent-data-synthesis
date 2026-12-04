# Office30 + MCP30 Benchmark

这套 benchmark 冻结了原来用 `qwen3_safe` 评测的 60 道题，Office 和 MCP 各 30 道。每题目录含 Harbor 题面、参考附件、初始环境和程序化评分器。 [Office30 任务](tasks/office30) · [MCP30 任务](tasks/mcp30)

- **Office30** 根据参考材料产出办公文件，由任务中的断言给交付文件评分。
- **MCP30** 在隔离的模拟业务环境里使用 MCP 工具，由 `verify.py` 检查最终状态和交付物。

`manifest.jsonl` 固定任务 ID、相对路径和文件内容摘要。`holdout-ids.txt` 可用于从合成轨迹的训练导出中排除这 60 道题。

## 跑评测

在项目根目录运行。镜像和 Office 模板的准备方式同 [项目 README](../README.md#在新服务器准备)。Office30 使用 Office runtime 和 synth 镜像。MCP30 还使用 `office-mcp-synth:1`。

```bash
python3 -B benchmarks/run_benchmark.py --check-data

python3 -B benchmarks/run_benchmark.py \
  --suite all \
  --model qwen-bench \
  --base-url http://127.0.0.1:8000/v1 \
  --output generated/benchmark-qwen
```

默认 **单轮最多输出 32,768 token**、temperature 为 **0.7**、开启 thinking、使用 6 个 worker。可以用 `--suite office30` 或 `--suite mcp30` 单独运行其中一组，用 `--limit 1` 做冒烟测试，或用 `--max-tokens` 覆盖单轮输出上限。Office 和 MCP 的默认单题超时分别为 1,800 秒和 1,200 秒。模型的总上下文包含输入和输出。

每组的 `results.jsonl` 和 `trajectories.jsonl` 写在 `--output` 下面的对应组目录。对比多个模型时给每个模型独立的输出目录。使用远程 HTTPS 网关时，可以用 `--api-key-env` 指定保存密钥的环境变量名。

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
