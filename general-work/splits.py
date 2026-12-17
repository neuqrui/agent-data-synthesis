"""Contract for the public split, keyed by the historical evaluation IDs."""
import csv
import json
from pathlib import Path

import pyarrow.parquet as pq

ROUTES = {"office": (442, 207, 207), "mcp": (806, 242, 191)}
SUITES = {"office30": 30, "mcp23": 23}
ARCHIVES = {"tasks.tar.gz": "train", "eval.tar.gz": "eval"}
FILES = {"office.jsonl.gz", "mcp.jsonl.gz", "manifest.jsonl", "sft_order.json",
         "sft.parquet", "rl/train.parquet", *ARCHIVES}


def evaluation_ids():
    suites = {suite: set() for suite in SUITES}
    with (Path(__file__).parent / "results/scores.csv").open() as stream:
        for row in csv.DictReader(stream):
            if row["suite"] in suites:
                suites[row["suite"]].add(row["id"])
    if any(len(suites[k]) != n for k, n in SUITES.items()) or suites["office30"] & suites["mcp23"]:
        raise ValueError("Unexpected evaluation ID list")
    return suites


def training_ids(root):
    excluded = set.union(*evaluation_ids().values())
    sft = pq.read_table(root / "sft.parquet", columns=["task_id"])["task_id"].to_pylist()
    rl = [row["ground_truth"] for row in pq.read_table(
        root / "rl/train.parquet", columns=["reward_model"])["reward_model"].to_pylist()]
    if sft != json.loads((root / "sft_order.json").read_text()):
        raise ValueError("Unexpected SFT order")
    if rl != [json.loads(line)["task_id"] for line in (root / "manifest.jsonl").read_text().splitlines()]:
        raise ValueError("Unexpected RL order")
    for stage, ids, n in [("SFT", sft, 449), ("RL", rl, 398)]:
        if excluded.intersection(ids):
            raise ValueError(f"Evaluation task in {stage}")
        if len(ids) != n or len(set(ids)) != n:
            raise ValueError(f"Unexpected {stage} membership")
    if not set(rl) <= set(sft):
        raise ValueError("RL tasks missing from SFT")
    return sft, set(rl)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    training_ids(parser.parse_args().root)
