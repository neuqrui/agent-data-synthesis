"""Verify the General Work release, unpack train and eval separately and check RL inputs."""
import argparse
import hashlib
import json
import tarfile
from pathlib import Path
from tempfile import TemporaryDirectory

import pyarrow.parquet as pq
from examples.office_grpo.mcp_grpo import prepare
from splits import ARCHIVES, FILES, evaluation_ids, training_ids

ROOT = Path(__file__).resolve().parents[1]


def unpack(root):
    checks = {name: digest for digest, name in
              (line.split() for line in (root / "SHA256SUMS").read_text().splitlines())}
    if checks.keys() != FILES:
        raise ValueError("Unexpected release manifest")
    for name in FILES:
        with (root / name).open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != checks[name]:
                raise ValueError(f"Checksum mismatch for {name}")
    for name, prefix in ARCHIVES.items():
        with tarfile.open(root / name) as archive:
            for item in archive:
                parts = Path(item.name).parts
                if not item.isfile() or not parts or parts[0] != prefix or ".." in parts:
                    raise ValueError(item.name)
                archive.extract(item, root, filter="data")


def validate(root):
    order, ids = training_ids(root)
    manifest = {json.loads(x)["task_dir"] for x in (root / "manifest.jsonl").read_text().splitlines()}
    packages = {str(p.parent.relative_to(root)) for p in (root / "train").glob("*/*/task.toml")}
    if packages != manifest:
        raise ValueError("Training archive differs from manifest")
    with TemporaryDirectory() as tmp:
        rebuilt = Path(tmp) / "train.parquet"
        prepare(root / "manifest.jsonl", root / "train", rebuilt, len(ids))
        if not pq.read_table(rebuilt).equals(pq.read_table(root / "rl/train.parquet")):
            raise ValueError("RL Parquet differs from the task instructions")
    for suite, expected in evaluation_ids().items():
        tasks = sorted((root / "eval" / suite).glob("*/task.toml"))
        if {p.parent.name for p in tasks} != expected:
            raise ValueError(f"Unexpected {suite} split")
        (root / f"{suite}.txt").write_text("".join(f"{p.parent.resolve()}\n" for p in tasks))
        print(f"{suite}: {len(tasks)} tasks, 0 seen in SFT, 0 in RL")
    print(f"Verified {len(order)} SFT rows and {len(ids)} RL tasks")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path, nargs="?", default=ROOT / "generated/general-work")
    parser.add_argument("--check-only", action="store_true", help="Use previously extracted tasks")
    args = parser.parse_args()
    if not args.check_only:
        unpack(args.root)
    validate(args.root)
