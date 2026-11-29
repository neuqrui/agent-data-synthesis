# Office Task Source Packages

候选数据版本包含 2,695 个已通过源材料审查的组包，共引用 4,072 份去重文件。798 组为单附件，1,897 组含多个附件。每组含主辅关系、来源、SHA-256 和附件在任务里的用途。元模板匹配及生成任务在组包完成后运行。

当前附件许可状态为 `review_pending`。公开发布前需按附件来源核对许可条款，筛掉不可再分发的文件并同步移除引用它们的组包。版本发布后，数据卡应更新实际文件数、来源和相应许可。现有 GitHub 项目仅提供可运行的自造数据和生成结果示例。

## 建议上传布局

在完成复核的数据副本中维护以下层级，JSONL 的附件路径相对清单所在目录。

```text
datasets/
  seed-screen/source_packages.jsonl
  raw-seeds/blobs/...
  raw-seeds-datagov/blobs/...
```

使用已确认的 Hugging Face 仓库名及复核后的目录上传。将完成审核的版本固定到数据集提交 SHA 以便复现。参见 [Hugging Face Dataset 上传说明](https://huggingface.co/docs/hub/en/datasets-upload-guide-llm)。

```bash
hf auth login
hf upload "$HF_DATASET" ./release/datasets datasets --repo-type dataset
hf upload "$HF_DATASET" ./release/README.md README.md --repo-type dataset
```

接收方在 GitHub 项目根目录恢复数据层级。

```bash
hf download "$HF_DATASET" --repo-type dataset \
  --revision "$DATASET_SHA" --include 'datasets/**' --local-dir .
```
