# Office Task Source Packages

数据集位于 [neuqrui/agent-data-synthesis-seeds](https://huggingface.co/datasets/neuqrui/agent-data-synthesis-seeds)，采用私有访问。它含 2,695 个已审查的源材料组包，共引用 4,072 份去重附件。798 组有一份附件，1,897 组有多份附件。清单保存主辅关系、来源 URL、SHA-256 和用途。附件保留 `review_pending` 的许可状态。

压缩数据按 512 MiB 切分为连续分片，`SHA256SUMS` 保存每片校验值。获得数据集读取权限后，从 GitHub 项目根目录运行 `bash data-synthesis/run.sh` 会按需下载、校验和解压。用 `bash scripts/download-seeds.sh` 可以单独下载。解压后的清单位于 `datasets/seed-screen/source_packages.jsonl`；清单内路径相对于文件所在目录，材料可随项目迁移。
