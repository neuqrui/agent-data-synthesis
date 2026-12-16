"""Verify and unpack General Work, validate split provenance and rebuild RL parquet."""
import argparse
import hashlib
import json
import tarfile
from pathlib import Path

import pyarrow.parquet as pq
from examples.office_grpo.mcp_grpo import prepare

ROOT = Path(__file__).resolve().parents[1]
FILES = {"manifest.jsonl", "sft_order.json", "sft.parquet", "tasks.tar.gz", "office.jsonl.gz", "mcp.jsonl.gz"}


def unpack(root):
    checks = {}
    for line in (root / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split()
        checks[name] = digest
    if checks.keys() != FILES:
        raise ValueError("Unexpected release manifest")
    for name in FILES:
        with (root / name).open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != checks[name]:
                raise ValueError(f"Checksum mismatch for {name}")
    with tarfile.open(root / "tasks.tar.gz") as archive:
        for item in archive:
            if not item.isfile() or item.name.split("/")[0] not in {"train", "eval"}:
                raise ValueError(item.name)
            archive.extract(item, root, filter="data")


def validate(root):
    sft = pq.read_table(root / "sft.parquet", columns=["task_id"])["task_id"].to_pylist()
    if len(set(sft)) != 472 or sft != json.loads((root / "sft_order.json").read_text()):
        raise ValueError("Unexpected SFT membership or order")
    prepare(root / "manifest.jsonl", root / "train", root / "rl/train.parquet", 398)
    ids = {json.loads(x)["task_id"] for x in (root / "manifest.jsonl").read_text().splitlines()}
    if not ids <= set(sft):
        raise ValueError("Unexpected RL tasks")
    for suite, n, seen in [("office30", 30, 0), ("mcp23", 23, 23)]:
        tasks = sorted((root / "eval" / suite).glob("*/task.toml"))
        task_ids = {p.parent.name for p in tasks}
        if len(tasks) != n or ids & task_ids or len(set(sft) & task_ids) != seen:
            raise ValueError(f"Unexpected {suite} split")
        (root / f"{suite}.txt").write_text("".join(f"{p.parent.resolve()}\n" for p in tasks))
        print(f"{suite}: {n} tasks, {seen} seen in SFT, 0 in RL")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path, nargs="?", default=ROOT / "generated/general-work")
    parser.add_argument("--check-only", action="store_true", help="Use previously extracted tasks")
    args = parser.parse_args()
    if not args.check_only:
        unpack(args.root)
    validate(args.root)
