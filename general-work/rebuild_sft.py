"""Reconstruct the ordered 472 demonstrations from the two exported OpenCode logs."""
import argparse
import gzip
import json
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
from examples.office_sft.prepare_sft_data import build_parser, convert_inline_row


def rebuild(root):
    order = json.loads((root / "sft_order.json").read_text())
    opts = build_parser().parse_args(["--input", ".", "--output", "."])
    rows = {}
    rl = set()
    for route, total, n in [("office", 449, 207), ("mcp", 829, 265)]:
        selected = 0
        with gzip.open(root / (route + ".jsonl.gz"), "rt") as log:
            for i, item in enumerate(map(json.loads, log), 1):
                if item["selected_rl"]:
                    rl.add(item["task_id"])
                if item["selected_sft"]:
                    item["source"] = "opencode_db"
                    row = convert_inline_row(item, opts)
                    del row["run_dir"]
                    rows[item["task_id"]] = row
                    selected += 1
        if (i, selected) != (total, n):
            raise ValueError(f"Unexpected {route} split")
    if rl != {json.loads(line)["task_id"] for line in (root / "manifest.jsonl").read_text().splitlines()}:
        raise ValueError("RL membership mismatch")
    if set(rows) != set(order) or len(order) != 472:
        raise ValueError("SFT membership mismatch")
    reference = pq.read_table(root / "sft.parquet")
    table = pa.Table.from_pylist([rows[key] for key in order], schema=reference.schema)
    for col in table.column_names:
        if not table[col].equals(reference[col]):
            raise ValueError(f"Mismatch in {col}")
    pq.write_table(table, root / "sft.rebuilt.parquet", compression="zstd")
    print(f"Verified {len(table)} SFT rows and {len(rl)} RL task IDs")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path, nargs="?", default=Path(__file__).resolve().parents[1] / "generated/general-work")
    rebuild(parser.parse_args().root)
