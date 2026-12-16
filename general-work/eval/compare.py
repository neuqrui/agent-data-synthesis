"""Paired changes behind the General Work evaluation table."""
import argparse
import csv
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

from summarize import summarize


def compare(rows, before, after):
    summarize(rows)
    for suite in ("officeqa-pro", "opencode", "office30", "mcp23"):
        pairs = defaultdict(dict)
        for row in rows:
            if row["suite"] == suite:
                pairs[row["model"]][row["id"]] = row
        if not (pairs.get(before) and pairs.get(after)):
            raise ValueError("Unknown checkpoint")
        groups = defaultdict(list)
        for uid, left in pairs[before].items():
            right = pairs[after][uid]
            values = tuple(Decimal(r["reward"] or "0") for r in (left, right))
            flags = tuple(r["status"] == "completed" for r in (left, right)) if suite == "office30" else tuple(v == 1 for v in values)
            groups[flags].append(values)
        print(suite, "completed" if suite == "office30" else "full credit", "n", before, after)
        for flags, values in sorted(groups.items()):
            print(flags, len(values), *(sum(scores) for scores in zip(*values)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", type=Path, default=Path(__file__).resolve().parents[1] / "results/scores.csv")
    parser.add_argument("--before", default="step31")
    parser.add_argument("--after", default="step98")
    args = parser.parse_args()
    with args.csv.open() as stream:
        compare(list(csv.DictReader(stream)), args.before, args.after)
