# JobBench

官方 main split 的 65 道任务。Agent 产出交付物，由单独的模型按 rubric 评分。 [上游](https://github.com/Job-Bench/job-bench-eval)

[任务索引](task_ids.txt)

题目安装到 `generated/benchmarks/public-suites/benchmark/.runtime/JobBench/data/dataset/`。也可以用 `JOBBENCH_DATA` 指向已准备好的相同 split。

Judge 连接通过 `BOYUE_BASE_URL`、`BOYUE_API_KEY` 和 `JOBBENCH_JUDGE_MODEL` 设置。

## 安装和检查

在项目根目录运行以下命令。模型连接和运行参数参见 [统一评测指南](../README.md#跑评测)。

```bash
bash benchmarks/JobBench/run.sh --setup
bash benchmarks/JobBench/run.sh --check-data
```
