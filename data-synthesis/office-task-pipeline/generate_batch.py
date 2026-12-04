#!/usr/bin/env python3
"""Run the full K2 office task synthesis pipeline (classify -> Designer -> Writer -> Checker) in batch."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
from pathlib import Path
import re
import subprocess
import sys
import threading

from pipeline import PIPELINE_ROOT, check_endpoint, load_teacher_config, seed_files


from verifier_precheck import precheck_tasks

def read_rows(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def append_row(path: Path, row: dict) -> None:
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")
        handle.flush()



class EndpointPool:
    """Dynamically assign each starting task to the least-loaded vLLM endpoint."""

    def __init__(self, endpoints: list[str]) -> None:
        self._endpoints = list(endpoints)
        self._inflight = {url: 0 for url in self._endpoints}
        self._rr = 0
        self._lock = threading.Lock()

    def acquire(self) -> str:
        with self._lock:
            min_load = min(self._inflight.values())
            n = len(self._endpoints)
            for offset in range(n):
                idx = (self._rr + offset) % n
                url = self._endpoints[idx]
                if self._inflight[url] == min_load:
                    self._inflight[url] += 1
                    self._rr = (idx + 1) % n
                    return url
            url = self._endpoints[0]
            self._inflight[url] += 1
            return url

    def release(self, url: str) -> None:
        with self._lock:
            self._inflight[url] = max(0, self._inflight[url] - 1)


def process_package(out_runs: Path, args, row: dict, base_url: str) -> dict:
    run = out_runs / row["id"]
    run.mkdir(parents=True, exist_ok=True)
    if args.classify_only:
        command = [
            sys.executable, "-B", str(PIPELINE_ROOT / "pipeline.py"), "classify",
            "--seed-packages", str(args.packages), "--seed-id", row["id"],
            "--out", str(run), "--model", args.model, "--base-url", base_url,
        ]
    else:
        command = [
            sys.executable, "-B", str(PIPELINE_ROOT / "pipeline.py"), "generate",
            "--seed-packages", str(args.packages), "--seed-id", row["id"],
            "--out", str(run), "--model", args.model, "--base-url", base_url,
        ]
        if row.get("template_id"):
            command.extend(["--template-id", row["template_id"]])
        if args.check:
            command.append("--check")
        if args.checker_model:
            command.extend(["--checker-model", args.checker_model])
        if args.checker_base_url:
            command.extend(["--checker-base-url", args.checker_base_url])
        if getattr(args, "timeout", None):
            for stage in ("classify", "stage1", "stage2"):
                command.extend([f"--timeout-{stage}", str(args.timeout)])

    with (run / "generate.log").open("ab") as log:
        rc = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=False).returncode

    # Inspect classify outputs and manifest for exact status & template metadata
    assignments_path = run / "classify" / "workspace" / "assignments.json"
    all_templates: list[str] = []
    if assignments_path.is_file():
        try:
            all_templates = [a["template_id"] for a in json.loads(assignments_path.read_text(encoding="utf-8")).get("assignments", [])]
        except Exception:
            pass
    manifest_path = run / "manifest.json"
    manifest = {}
    if manifest_path.is_file():
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except Exception:
            pass

    selected_template = (
        row.get("template_id")
        or (manifest.get("seed_package") or {}).get("template_id")
        or (all_templates[0] if all_templates else None)
    )
    if args.classify_only:
        if rc != 0:
            status = "failed"
        elif (run / "classify" / "workspace" / ".no_file").is_file():
            status = "no_file"
        elif not all_templates:
            status = "no_fit"
        else:
            status = "classified"
    else:
        if rc != 0:
            status = "failed"
        elif manifest.get("mode") == "classify_only":
            status = manifest.get("status", "no_fit")
        elif (run / "harbor_task" / "task.toml").is_file():
            status = "generated"
        else:
            status = "failed"

    return {
        "id": row["id"],
        "template_id": selected_template,
        "all_templates": all_templates,
        "base_url": base_url,
        "status": status,
    }


def detect_disk_completed(out_runs: Path, *, classify_only: bool, require_check: bool) -> set[str]:
    """Discover already-finalized runs on disk even if generation_results.jsonl was interrupted."""
    done: set[str] = set()
    if not out_runs.is_dir():
        return done
    for run in out_runs.iterdir():
        if not run.is_dir():
            continue
        if classify_only:
            ws = run / "classify" / "workspace"
            if (ws / ".done_classify").is_file() or (ws / ".no_file").is_file():
                done.add(run.name)
            continue
        manifest_path = run / "manifest.json"
        if not manifest_path.is_file():
            continue
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if manifest.get("mode") == "classify_only" and manifest.get("status") in {"no_fit", "no_file"}:
            done.add(run.name)
            continue
        if (run / "harbor_task" / "task.toml").is_file():
            if not require_check:
                done.add(run.name)
            else:
                rep_rel = manifest.get("checker_report")
                if rep_rel and (run / rep_rel).is_file():
                    try:
                        if json.loads((run / rep_rel).read_text(encoding="utf-8")).get("status") == "passed":
                            done.add(run.name)
                    except Exception:
                        pass
    return done


def main():
    teacher = load_teacher_config()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", type=lambda p: Path(p).resolve(), required=True)
    parser.add_argument("--out", type=lambda p: Path(p).resolve(), required=True)
    parser.add_argument("--model", default=teacher["model"])
    parser.add_argument("--base-url", default=teacher["base_url"])
    parser.add_argument("--base-urls", help="comma-separated endpoints for sticky per-task routing")
    parser.add_argument("--seed-id", action="append", help="choose specific package IDs; repeat for several")
    parser.add_argument("--limit", type=int, default=0, help="0 considers every selected package")
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--classify-only", action="store_true", help="only run K2 sandbox classify stage")
    parser.add_argument("--check", action="store_true", help="require Checker before export")
    parser.add_argument("--checker-model", default=None, help="optional separate model for Checker")
    parser.add_argument("--checker-base-url", default=None, help="optional separate base URL for Checker")
    parser.add_argument("--precheck-review-endpoints", default="",
                        help="local 27B URLs for one-call review of suspicious freshly synthesized verifiers")
    args = parser.parse_args()

    endpoints = [u.strip() for u in args.base_urls.split(",") if u.strip()] if args.base_urls else [args.base_url]
    for url in endpoints:
        check_endpoint(url)
    if args.checker_base_url:
        check_endpoint(args.checker_base_url)
    if args.workers < 1 or args.limit < 0:
        parser.error("--workers must be positive and --limit nonnegative")

    rows = read_rows(args.packages)
    ids = {row["id"] for row in rows}
    if len(ids) != len(rows) or not all(re.fullmatch(r"[0-9a-f]{20}", key) for key in ids):
        parser.error("package IDs must be unique 20-digit lowercase hexadecimal identifiers")
    if args.seed_id:
        if set(args.seed_id) - ids:
            parser.error("unknown --seed-id")
        rows = [row for row in rows if row["id"] in args.seed_id]
    if args.limit:
        rows = rows[:args.limit]
    for row in rows:
        seed_files(row, args.packages)

    args.out.mkdir(parents=True, exist_ok=True)
    results_path = args.out / ("classify_results.jsonl" if args.classify_only else "generation_results.jsonl")
    terminal_ok = {"classified", "no_fit", "no_file"} if args.classify_only else {"generated", "no_fit", "no_file"}
    already_done = {
        row["id"] for row in read_rows(results_path) if row.get("status") in terminal_ok
    } if results_path.exists() else set()
    already_done |= detect_disk_completed(
        args.out / "runs", classify_only=args.classify_only, require_check=args.check
    )
    todo = [(idx, row) for idx, row in enumerate(rows) if row["id"] not in already_done]

    decisions = Counter()
    if already_done:
        decisions["skipped_existing"] = len(rows) - len(todo)
    print(
        json.dumps({
            "mode": "k2_classify_only" if args.classify_only else "k2_full_pipeline",
            "total": len(rows),
            "skipped_existing": decisions["skipped_existing"],
            "remaining": len(todo),
            "workers": args.workers,
            "endpoints": len(endpoints),
        }),
        flush=True,
    )

    endpoint_pool = EndpointPool(endpoints)

    def run_with_balanced_endpoint(row: dict) -> dict:
        base_url = endpoint_pool.acquire()
        try:
            return process_package(args.out / "runs", args, row, base_url)
        finally:
            endpoint_pool.release(base_url)

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = [
            pool.submit(run_with_balanced_endpoint, row)
            for _, row in todo
        ]
        for future in as_completed(futures):
            result = future.result()
            append_row(results_path, result)
            decisions[result["status"]] += 1
            print(json.dumps(result, ensure_ascii=False), flush=True)

    if not args.classify_only:
        runs = args.out / "runs"
        packaged = [runs / row["id"] / "harbor_task" for _, row in todo]
        packaged = [task for task in packaged if (task / "tests/assertions.json").is_file()]
        if packaged:
            _, summary = precheck_tasks(
                packaged, runs, args.out / "verifier-precheck/results.jsonl",
                workers=min(args.workers, 12), review_endpoints=args.precheck_review_endpoints,
            )
            print(json.dumps({"verifier_precheck": summary}, ensure_ascii=False), flush=True)
    print(json.dumps({"summary": dict(decisions)}, ensure_ascii=False), flush=True)
    if decisions["failed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
