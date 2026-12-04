# Harvey-LAB

固定的 120 道任务，按原 rubric 逐项验收并统计全通过率。 [上游](https://github.com/harveyai/harvey-labs/tree/813305193c0c61f712252e35db2c9bf8c3fc2a5e)

[任务索引](task_ids.txt)

题目和材料安装到 `generated/benchmarks/public-suites/benchmark/.runtime/Harvey-LAB/tasks/`。

任务环境使用 Podman。完整评分还需要 rubric judge 和交付文件匹配 API。

## 安装和检查

在项目根目录运行以下命令。模型连接和运行参数参见 [统一评测指南](../README.md#跑评测)。

```bash
bash benchmarks/Harvey-LAB/run.sh --setup
bash benchmarks/Harvey-LAB/run.sh --check-data
```
