# Tau3-Banking

97 道 Banking Knowledge 任务，使用原任务成功率评分。 [上游](https://github.com/sierra-research/tau2-bench)

[任务索引](task_ids.txt)

题目和知识库安装到 `generated/benchmarks/public-suites/benchmark/Tau3-Banking/source/data/tau2/domains/banking_knowledge/`。

需要用户模拟和评审 API、embedding API，以及可用的 `bubblewrap` 用户命名空间。

## 安装和检查

在项目根目录运行以下命令。模型连接和运行参数参见 [统一评测指南](../README.md#跑评测)。

```bash
bash benchmarks/Tau3-Banking/run.sh --setup
bash benchmarks/Tau3-Banking/run.sh --check-data
```
