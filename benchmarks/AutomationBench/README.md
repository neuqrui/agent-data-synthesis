# AutomationBench

600 道任务，覆盖销售、客服、运营、营销、HR 和财务。程序按任务断言给出严格通过率。 [上游](https://github.com/zapier/AutomationBench)

[任务索引](task_ids.txt)

安装后的题目定义在 `generated/benchmarks/public-suites/benchmark/AutomationBench/source/automationbench/domains/`。

保留本地的 [逐题落盘补丁](launcher.patch)。运行时设置 `AB_INCREMENTAL=1` 会写入 `incremental/`。默认单轮输出 32,768 token，使用 16 个 worker。

## 安装和检查

在项目根目录运行以下命令。模型连接和运行参数参见 [统一评测指南](../README.md#跑评测)。

```bash
bash benchmarks/AutomationBench/run.sh --setup
bash benchmarks/AutomationBench/run.sh --check-data
```
