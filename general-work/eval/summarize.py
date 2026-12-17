"""Aggregate full denominators. The published CSV contains no text, answers or traces."""
import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from decimal import Decimal, ROUND_HALF_UP


def average(total, n, decimals=4):
    return float((total / n).quantize(Decimal(1).scaleb(-decimals), rounding=ROUND_HALF_UP))

COUNTS = {"officeqa-pro": 133, "opencode": 133, "mcp23": 23, "office30": 30}
FIELDS = ["model", "suite", "id", "status", "reward"]


def read_run(model, root):
    for suite in COUNTS:
        folder = root / suite
        if suite in ("officeqa-pro", "opencode"):
            data = json.loads((folder / "summary.json").read_text())["tasks"]
        else:
            data = map(json.loads, (folder / "results.jsonl").read_text().splitlines())
        for row in data:
            key = row.get("task_id") or row["uid"]
            valid = row.get("reward") is not None
            status = row.get("status", "scored" if valid else "missing")
            yield dict(model=model, suite=suite, id=key, status=status,
                       reward=row["reward"] if valid else "")


def summarize(rows):
    runs = defaultdict(dict)
    by_suite = {}
    for row in rows:
        group = runs[row["model"]].setdefault(row["suite"], {})
        if row["id"] in group:
            raise ValueError(f"Duplicate task {row['id']}")
        score = Decimal(str(row["reward"] or 0))
        if not score.is_finite() or not 0 <= score <= 1:
            raise ValueError(row)
        if row["suite"] in ("mcp23", "office30") and row["status"] != "completed" and score:
            raise ValueError("Unexpected nonzero score on an unfinished task")
        group[row["id"]] = row["status"], score
    if not runs:
        raise ValueError("Empty result set")
    for model, run in runs.items():
        for suite, n in COUNTS.items():
            scores = run[suite]
            if len(scores) != n or scores.keys() != by_suite.setdefault(suite, set(scores)):
                raise ValueError(f"Check task set for {model}/{suite}")
            completed = [x for status, x in scores.values() if status == "completed"]
            total = sum(x for _, x in scores.values())
            if n == 133:
                if any(x not in (0, 1) for _, x in scores.values()):
                    raise ValueError("OfficeQA-Pro expects binary scores")
                run[suite] = dict(correct=int(total), accuracy=average(100*total, n, 2),
                                  status_counts=dict(Counter(state for state, _ in scores.values())))
            else:
                run[suite] = dict(mean=average(total, n), perfect=sum(x == 1 for _, x in scores.values()),
                                  completed=len(completed), completed_mean=average(sum(completed), len(completed)) if completed else None)
        if by_suite["officeqa-pro"] != by_suite["opencode"]:
            raise ValueError("Mismatched OfficeQA subsets")
    return dict(runs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", action="append", nargs=2, metavar=("MODEL", "DIR"))
    parser.add_argument("--csv", type=Path, default=Path(__file__).resolve().parents[1] / "results/scores.csv")
    args = parser.parse_args()
    if args.run:
        rows = [row for model, root in args.run for row in read_run(model, Path(root))]
        summary = summarize(rows)
        with args.csv.open("x", newline="") as stream:
            writer = csv.DictWriter(stream, FIELDS, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    else:
        with args.csv.open() as stream:
            summary = summarize(csv.DictReader(stream))
    print(json.dumps(summary, indent=2))
