# BFCL-V4

官方 `all_scoring` 的 5,217 条用例，包含记忆任务的前置用例，按官方权重计算准确率。 [上游](https://github.com/ShishirPatil/gorilla/tree/6ea57973c7a6097fd7c5915698c54c17c5b1b6c8/berkeley-function-call-leaderboard)

[任务索引](task_ids.txt)

测试数据安装到 `generated/benchmarks/public-suites/benchmark/BFCL-V4/source/bfcl_eval/data/`。

完整运行时设置 `SERPAPI_API_KEY` 或 `SERPER_API_KEY`，供联网搜索用例使用。

## 安装和检查

在项目根目录运行以下命令。模型连接和运行参数参见 [统一评测指南](../README.md#跑评测)。

```bash
bash benchmarks/BFCL-V4/run.sh --setup
bash benchmarks/BFCL-V4/run.sh --check-data
```
