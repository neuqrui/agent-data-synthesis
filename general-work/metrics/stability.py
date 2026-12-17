"""Align selected SwanLab scalars by run and step, preserving sparse eviction events."""
import argparse
import csv
from pathlib import Path

from export import swanlab

DENSE = [
    "actor/lr", "actor/entropy", "actor/grad_norm", "critic/score/mean",
    "response_length/mean", "timing_s/step", "rollout_corr/kl",
    "training/rollout_actor_probs_pearson_corr",
    *(f"training/off_policy/trajectory_{field}/{agg}"
      for field in ("spans", "staleness", "staleness_worst") for agg in ("mean", "max")),
]
EVENTS = [
    "training/off_policy/evicted_samples",
    "training/off_policy/evicted_samples_staleness/mean",
    "training/rollout_failure/evicted_samples",
]


def rows(run, series):
    steps = sorted(series[DENSE[0]])
    if not steps or any(sorted(series[k]) != steps for k in DENSE):
        raise ValueError(f"{run}: empty or misaligned training steps")
    if any(set(series.get(k, {})).difference(steps) for k in EVENTS):
        raise ValueError(f"{run}: eviction outside recorded training steps")
    for step in steps:
        yield [run, step, *(series.get(k, {}).get(step) for k in DENSE + EVENTS)]


def save(path, runs):
    records = [row for run, series in runs for row in rows(run, series)]
    with path.open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["run", "step", *DENSE, *EVENTS])
        writer.writerows(records)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", nargs=2, action="append", required=True,
                        metavar=("ID", "FILE"), help="SwanLab run ID and .swanlab file")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    save(args.out, ((run, swanlab(path, DENSE + EVENTS)) for run, path in args.run))
