# SkillsBench

v1.1 的 79 道任务。完整评测每道任务运行三次，用各题原有 verifier 评分。 [上游](https://github.com/benchflow-ai/skillsbench/tree/v1.1)

[任务索引](task_ids.txt)

任务安装到 `generated/benchmarks/public-suites/benchmark/.runtime/SkillsBench/tasks/`。运行任务环境需要 Docker。

## 安装和检查

在项目根目录运行以下命令。模型连接和运行参数参见 [统一评测指南](../README.md#跑评测)。

```bash
bash benchmarks/SkillsBench/run.sh --setup
bash benchmarks/SkillsBench/run.sh --check-data
```
