"""Recompute the training windows and trailing means used in Chapter 5."""
import argparse
import csv
import json
import math
from pathlib import Path
from statistics import mean

from export import RL, SFT


def read(path, keys, n):
    with path.open() as source:
        rows = list(csv.DictReader(source))
    if [int(row["step"]) for row in rows] != list(range(1, n + 1)):
        raise ValueError(f"Expected exactly steps 1 to {n} in {path}")
    values = {key: [float(row[key]) for row in rows] for key in keys}
    if not all(math.isfinite(x) for series in values.values() for x in series):
        raise ValueError(f"Nonfinite value in {path}")
    return values


def window(values, start, end):
    return {key: mean(series[start - 1:end]) for key, series in values.items()}


def moving_average(values, path):
    # At the beginning of the run, use all available steps.
    with path.open("x", newline="") as stream:
        writer = csv.DictWriter(stream, ["step", *values.keys()], lineterminator="\n")
        writer.writeheader()
        for step in range(1, len(next(iter(values.values()))) + 1):
            writer.writerow({"step": step, **window(values, max(1, step - 9), step)})


def report(source, out):
    sft = read(source / "sft.csv", SFT, 177)
    rl = read(source / "rl.csv", RL, 98)
    raw = rl["length_turn_penalty/raw_reward_mean"]
    shaped = rl["length_turn_penalty/shaped_reward_mean"]
    penalty = rl["length_turn_penalty/mean"]
    for step, (x, y, delta) in enumerate(zip(raw, shaped, penalty), 1):
        if not math.isclose(x - y, delta, abs_tol=1e-7) or not 0 <= delta <= 0.10:
            raise ValueError(f"Inconsistent reward at step {step}")
    result = {"sft_epoch_loss": [window(sft, start, start + 58)["train/loss"] for start in (1, 60, 119)],
              "rl": {f"{a}-{b}": window(rl, a, b) for a, b in [(1, 10), (89, 98), (1, 98)]}}
    print(json.dumps(result, indent=2))
    if out:
        out.mkdir(parents=True, exist_ok=True)
        moving_average(sft, out / "sft-ma10.csv")
        moving_average(rl, out / "rl-ma10.csv")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=Path(__file__).resolve().parents[1] / "results")
    parser.add_argument("--out", type=Path, help="Optional output directory for the smoothed curves")
    args = parser.parse_args()
    report(args.source, args.out)
