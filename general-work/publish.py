"""Publish only the reviewed release files, never live workspaces or run logs."""
import argparse
import hashlib
from pathlib import Path

from huggingface_hub import HfApi, CommitOperationAdd

HERE = Path(__file__).resolve().parent
REPO = "neuqrui/general-work-qwen38-27b"
FILES = {"office.jsonl.gz", "mcp.jsonl.gz", "manifest.jsonl", "sft_order.json", "sft.parquet", "tasks.tar.gz"}


def publish(root, upload):
    sums = root / "SHA256SUMS"
    checks = {name: digest for digest, name in (line.split() for line in sums.read_text().splitlines())}
    if checks.keys() != FILES or sums.is_symlink():
        raise ValueError("Unexpected manifest")
    for name, digest in checks.items():
        path = root / name
        if path.is_symlink():
            raise ValueError(name)
        with path.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                raise ValueError(name)
    paths = {name: root / name for name in FILES}
    paths.update({"README.md": HERE / "DATASET.md", "SHA256SUMS": sums})
    print(REPO, sorted(paths))
    if upload:
        api = HfApi(endpoint="https://huggingface.co")
        if api.whoami()["name"] != REPO.split("/")[0]:
            raise ValueError("Log in as the dataset owner")
        api.create_repo(REPO, repo_type="dataset", exist_ok=True)
        print(api.create_commit(repo_id=REPO, repo_type="dataset",
                                operations=[CommitOperationAdd(path_in_repo=k, path_or_fileobj=v) for k, v in paths.items()],
                                commit_message="Publish General Work demonstrations, tasks and split provenance"))
        listing = {f.rfilename: f.size for f in api.dataset_info(REPO, files_metadata=True).siblings}
        for name, path in paths.items():
            if listing.get(name) != path.stat().st_size:
                raise ValueError(f"Remote size mismatch for {name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--upload", action="store_true")
    parser.add_argument("root", type=Path, nargs="?", default=HERE.parent / "generated/general-work")
    args = parser.parse_args()
    publish(args.root, args.upload)
