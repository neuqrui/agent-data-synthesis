# OfficeQA-Pro

133 道 OfficeQA Pro 问题。评分用原评分器，数值误差容差为 0.05。 [上游](https://huggingface.co/datasets/databricks/officeqa)

[任务索引](task_ids.txt)

安装前在 Hugging Face 接受数据集访问条款并设置 `HF_TOKEN`。安装后的题目表在 `generated/benchmarks/public-suites/benchmark/OfficeQA-Pro/data/`，本目录的 `data` 链接指向安装后的文档语料。

保留本地的 [输出上限补丁](launcher.patch)。默认单轮输出 32,768 token，temperature 0，只保留最近两轮交互，使用 12 个 worker。

## 安装和检查

在项目根目录运行以下命令。模型连接和运行参数参见 [统一评测指南](../README.md#跑评测)。

```bash
bash benchmarks/OfficeQA-Pro/run.sh --setup
bash benchmarks/OfficeQA-Pro/run.sh --check-data
```
