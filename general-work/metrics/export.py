"""Export just the numeric series used by the report. Never publish run metadata."""
import argparse
import csv
from pathlib import Path

SFT = ["train/loss", "train/grad_norm", "train/lr", "train/global_tokens"]
RL = ["length_turn_penalty/raw_reward_mean", "length_turn_penalty/shaped_reward_mean",
      "length_turn_penalty/mean", "length_turn_penalty/applied_ratio", "response_length/mean",
      "num_turns/mean", "actor/entropy", "actor/grad_norm"]


def save(out, keys, series):
    steps = sorted(series[keys[0]])
    if not steps or any(sorted(series[k]) != steps for k in keys):
        raise ValueError("empty or misaligned metric series")
    with out.open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["step", *keys])
        writer.writerows([s, *(series[k][s] for k in keys)] for s in steps)


def swanlab(path, keys=RL):
    from swanlab.proto.swanlab.record.v1.record_pb2 import Record
    from swanlab.sdk.internal.core_python.store import DataStoreReader
    reader = DataStoreReader()
    reader.open(path)
    data = {k: {} for k in keys}
    try:
        while (raw := reader.scan()) is not None:
            rec = Record.FromString(raw)
            if rec.HasField("scalar") and rec.scalar.key in data:
                v = rec.scalar
                data[v.key][v.step] = v.value.number
    finally:
        reader.close()
    return data


def tensorboard(path):
    from tensorboard.backend.event_processing.event_accumulator import EventAccumulator
    events = EventAccumulator(str(path), size_guidance={"scalars": 0})
    events.Reload()
    return {k: {item.step: item.value for item in events.Scalars(k)} for k in SFT}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--sft", type=Path, help="TensorBoard events directory")
    parser.add_argument("--rl", type=Path, help="SwanLab 0.8.4 local .swanlab file")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    if args.rl:
        save(args.out / "rl.csv", RL, swanlab(args.rl))
    if args.sft:
        save(args.out / "sft.csv", SFT, tensorboard(args.sft))
