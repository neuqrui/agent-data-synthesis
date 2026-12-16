#!/usr/bin/env python3
"""Evaluate OfficeQA-Pro (133 questions) using OpenCode inside training Docker (office-synth:1)
and grade with the exact official OfficeQA-Pro scorer (officeqa.reward.score_answer, tol=0.05)."""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PIPELINE_DIR = ROOT / 'data-synthesis/office-task-pipeline'
BENCH = Path(os.environ.get("OFFICEQA_BENCH", ROOT / "generated/benchmarks/public-suites/benchmark")).resolve()
OQA_DIR = BENCH / "OfficeQA-Pro"
RUNTIME = BENCH / os.environ.get("RUNTIME", ".runtime") / "OfficeQA-Pro"
CORPUS_DIR = RUNTIME / "data/corpus/jsons"
INDEX_PATH = RUNTIME / "index.sqlite3"
MCP_SCRIPT = Path(__file__).with_name("officeqa_mcp.py")
sys.path.insert(0, str(PIPELINE_DIR))
sys.path.insert(0, str(OQA_DIR))

import pipeline  # noqa: E402
from officeqa.reward import extract_final_answer, score_answer  # noqa: E402

SYSTEM_PROMPT = """You are an autonomous analytical agent running inside a Docker workspace at /work.
You have read-only access to the full historical U.S. Treasury Bulletin corpus in /work/corpus/ (697 parsed JSON files named treasury_bulletin_YYYY_MM.json).
Each JSON file has structure {"document": {"elements": [{"id": ..., "type": "text"|"table"|..., "content": "...", "bbox": [{"page_id": ...}]}, ...]}}.

Rules:
- Use bash/python3/grep/rg to locate the exact relevant Treasury Bulletin JSON file(s) and inspect tables/text carefully.
- Always use Python for any arithmetic, unit conversions, percentages, or rounding—never do mental math.
- Pay strict attention to exact units (millions, billions, nominal vs real, percent, etc.), calendar vs fiscal year, and rounding requested by the question.
- When you have verified the final answer:
  1. Write ONLY the concise final answer to /work/answer.txt (plain text).
  2. Also include <FINAL_ANSWER>your concise final answer</FINAL_ANSWER> at the end of your final response.
"""



SYSTEM_PROMPT_WITH_TOOLS = """You are an autonomous analytical agent running inside a Docker workspace at /work.
You have access to:
1. Official OfficeQA-Pro MCP tools (server `officeqa`):
   - `search_corpus`: full-text BM25 search over all 697 U.S. Treasury Bulletin documents (returns exact filenames, page numbers, and element_ids).
   - `read_document`: read a specific Treasury Bulletin document by filename, page, or element_id.
   - `web_search`: search the web when the local corpus is insufficient.
   - `submit_answer`: submit your concise final answer (automatically writes /work/answer.txt).
2. Full Docker shell / python3 / file tools (and read-only raw JSON files in /work/corpus/).

CRITICAL RULES (to avoid output truncation and calculation errors):
- NEVER batch multiple `read_document` calls into a single `execute` loop returning a giant JSON object — OpenCode truncates large tool outputs!
- Call `read_document` for AT MOST ONE page or ONE `element_id` per call, OR filter/extract ONLY the specific matching table/lines inside your script before returning so tool output stays compact (< 8KB).
- Always use Python for arithmetic, unit conversions, percentages, and rounding—never do mental math.
- Double-check exact units (thousands vs millions vs billions, nominal vs real, percent), calendar vs fiscal year, and requested rounding before submitting.
- When verified, call `submit_answer` with ONLY the concise final answer (matching the requested format/units) AND end your final response with <FINAL_ANSWER>...</FINAL_ANSWER>.
"""


def build_prompt_with_tools(question: str) -> str:
    return (
        "Answer the following financial/historical question using the `officeqa` MCP tools "
        "(`search_corpus`, `read_document`, `web_search`, `submit_answer`) and Python in `/work`.\n\n"
        f"Question:\n{question}\n\n"
        "Instructions:\n"
        "1. Use `search_corpus` to locate the relevant Treasury Bulletin document(s), page numbers, and element IDs.\n"
        "2. Read AT MOST ONE page or element_id per `read_document` call (NEVER return 5+ full pages in a single JS loop, or the output will be truncated).\n"
        "3. Use Python to compute and double-check the exact answer, units (millions vs billions, etc.), time range, and rounding.\n"
        "4. Call `submit_answer` with ONLY the concise final answer AND end your response with `<FINAL_ANSWER>...</FINAL_ANSWER>`.\n"
    )


def build_prompt(question: str) -> str:
    return (
        "Answer the following financial/historical question using ONLY the U.S. Treasury Bulletin "
        "corpus mounted read-only at `/work/corpus/`.\n\n"
        f"Question:\n{question}\n\n"
        "Instructions:\n"
        "1. Search `/work/corpus/treasury_bulletin_*.json` with Python/grep/rg to find the relevant "
        "document(s) and inspect the exact tables/elements.\n"
        "2. Compute and verify the exact answer in Python, respecting all requested units, time ranges, and rounding.\n"
        "3. Save ONLY the concise final answer to `/work/answer.txt` AND end your final message with "
        "`<FINAL_ANSWER>...</FINAL_ANSWER>`.\n"
    )


def extract_last_assistant_text(jsonl_path: Path) -> str:
    if not jsonl_path.is_file():
        return ""
    texts: list[str] = []
    with jsonl_path.open("r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                ev = json.loads(line)
            except Exception:
                continue
            # OpenCode JSON event stream: type=="text" with part.text, or assistant message
            part = ev.get("part") if isinstance(ev, dict) else None
            if isinstance(part, dict) and part.get("type") == "text" and isinstance(part.get("text"), str):
                texts.append(part["text"])
            elif isinstance(ev, dict) and isinstance(ev.get("text"), str):
                texts.append(ev["text"])
    return "\n".join(texts)


def extract_prediction(workspace: Path, jsonl_path: Path) -> tuple[str, str]:
    ans_file = workspace / "answer.txt"
    if ans_file.is_file():
        raw = ans_file.read_text(encoding="utf-8", errors="ignore").strip()
        if raw:
            m = re.search(r"<FINAL_ANSWER>(.*?)</FINAL_ANSWER>", raw, re.DOTALL | re.IGNORECASE)
            pred = m.group(1).strip() if m else raw
            if pred:
                return pred, "answer.txt"
    full_text = extract_last_assistant_text(jsonl_path)
    if full_text:
        matches = re.findall(r"<FINAL_ANSWER>(.*?)</FINAL_ANSWER>", full_text, re.DOTALL | re.IGNORECASE)
        if matches:
            pred = matches[-1].strip()
            if pred:
                return pred, "xml_tag"
        extracted = extract_final_answer(full_text).strip()
        if extracted:
            return extracted, "fallback_text"
    return "", "none"


def run_one(item: dict, args: argparse.Namespace, out_dir: Path) -> dict:
    uid = item["uid"]
    question = item["question"]
    ground_truth = item["answer"]
    res_file = out_dir / "results" / f"{uid}.json"
    if args.resume and res_file.is_file():
        return json.loads(res_file.read_text(encoding="utf-8"))
    task_dir_chk = out_dir / "runs" / uid
    if args.skip_started and task_dir_chk.exists():
        return {"uid": uid, "status": "skipped_started", "reward": 0.0, "submitted": False, "pred_source": "skip", "elapsed_s": 0.0, "ground_truth": ground_truth, "prediction": ""}

    task_dir = out_dir / "runs" / uid
    solver_dir = task_dir / "solver"
    workspace = solver_dir / "workspace"
    logs_dir = task_dir / "logs"
    workspace.mkdir(parents=True, exist_ok=True)
    logs_dir.mkdir(parents=True, exist_ok=True)

    overrides = {
        "limit": {"context": args.context_limit, "output": args.turn_tokens},
        "body": {
            "max_tokens": args.turn_tokens,
            "temperature": args.temperature,
            "top_p": args.top_p,
            "top_k": args.top_k,
        }
    }
    t0 = time.time()
    status = "completed"
    error = None
    try:
        extra_mounts = ["-v", f"{CORPUS_DIR}:/work/corpus:ro"]
        mcp_servers = None
        sys_prompt = SYSTEM_PROMPT
        user_prompt = build_prompt(question)
        if args.with_officeqa_tools:
            extra_mounts.extend([
                "-v", f"{INDEX_PATH}:/work/index.sqlite3:ro",
                "-v", f"{MCP_SCRIPT}:/opt/officeqa_mcp.py:ro",
                "-v", f"{OQA_DIR}/evaluate.py:/opt/officeqa_code/evaluate.py:ro",
                "-v", f"{OQA_DIR}/officeqa:/opt/officeqa_code/officeqa:ro",
            ])
            mcp_servers = {
                "officeqa": {
                    "type": "local",
                    "command": [
                        "python3",
                        "/opt/officeqa_mcp.py",
                        "--corpus", "/work/corpus",
                        "--index", "/work/index.sqlite3",
                        "--answer-file", "/work/answer.txt",
                    ],
                }
            }
            sys_prompt = SYSTEM_PROMPT_WITH_TOOLS
            user_prompt = build_prompt_with_tools(question)
        pipeline.run_opencode(
            solver_dir,
            user_prompt,
            args.model,
            args.timeout,
            logs_dir,
            runtime="docker",
            base_url=args.base_url,
            workspace=workspace,
            extra_mounts=tuple(extra_mounts),
            system_prompt=sys_prompt,
            stage_name=f"oqa-{uid}",
            model_overrides=overrides,
            offline=not args.allow_network,
            mcp_servers=mcp_servers,
            image=args.image,
        )
    except Exception as exc:
        status = "timeout" if "timed out" in str(exc).lower() else "failed"
        error = str(exc)

    elapsed = round(time.time() - t0, 2)
    pred, source = extract_prediction(workspace, logs_dir / "solver.jsonl")
    submitted = bool(pred)
    reward = float(score_answer(ground_truth, pred, tolerance=0.05)) if submitted else 0.0

    rec = {
        "uid": uid,
        "status": status,
        "error": error,
        "elapsed_s": elapsed,
        "ground_truth": ground_truth,
        "prediction": pred,
        "pred_source": source,
        "submitted": submitted,
        "reward": reward,
    }
    res_file.parent.mkdir(parents=True, exist_ok=True)
    res_file.write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
    return rec


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--timeout", type=int, default=2400)
    ap.add_argument("--concurrency", type=int, default=12)
    ap.add_argument("--turn-tokens", type=int, default=8192)
    ap.add_argument("--context-limit", type=int, default=262144)
    ap.add_argument("--disable-prune", action="store_true")
    ap.add_argument("--temperature", type=float, default=0.6)
    ap.add_argument("--top-p", type=float, default=0.95)
    ap.add_argument("--top-k", type=int, default=20)
    ap.add_argument("--image", default="office-synth:1")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--shard-idx", type=int, default=0)
    ap.add_argument("--num-shards", type=int, default=1)
    ap.add_argument("--reverse", action="store_true")
    ap.add_argument("--skip-started", action="store_true")
    ap.add_argument("--with-officeqa-tools", action="store_true")
    ap.add_argument("--allow-network", action="store_true")
    args = ap.parse_args()

    if args.disable_prune:
        os.environ["OPENCODE_DISABLE_PRUNE"] = "1"
    else:
        os.environ.pop("OPENCODE_DISABLE_PRUNE", None)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    if not CORPUS_DIR.is_dir() or (args.with_officeqa_tools and not INDEX_PATH.is_file()):
        raise FileNotFoundError("Run OfficeQA-Pro setup and the standard evaluation to build the corpus index.")
    with (OQA_DIR / "data" / "officeqa_pro.csv").open(encoding="utf-8") as f:
        questions = list(csv.DictReader(f))
    if args.limit > 0:
        questions = questions[: args.limit]
    if args.num_shards > 1:
        questions = [q for idx, q in enumerate(questions) if idx % args.num_shards == args.shard_idx]
    if args.reverse:
        questions = list(reversed(questions))

    print(
        f"[OQA-OpenCode-Docker] model={args.model} n={len(questions)} "
        f"timeout={args.timeout}s concurrency={args.concurrency} image={args.image}",
        flush=True,
    )

    records: list[dict] = []
    t_start = time.time()
    with ThreadPoolExecutor(max_workers=args.concurrency) as ex:
        futs = {ex.submit(run_one, q, args, out_dir): q["uid"] for q in questions}
        for i, fut in enumerate(as_completed(futs), 1):
            rec = fut.result()
            records.append(rec)
            cor = sum(1 for r in records if r["reward"] >= 0.999)
            sub = sum(1 for r in records if r["submitted"])
            to = sum(1 for r in records if r["status"] == "timeout")
            print(
                f"[{i:3d}/{len(questions)}] {rec['uid']} status={rec['status']} "
                f"rew={rec['reward']:.1f} src={rec['pred_source']} t={rec['elapsed_s']:.0f}s | "
                f"LIVE acc={cor}/{i} ({cor/i*100:.2f}%) sub={sub}/{i} to={to}",
                flush=True,
            )

    records.sort(key=lambda r: r["uid"])
    n = len(records)
    cor = sum(1 for r in records if r["reward"] >= 0.999)
    sub = sum(1 for r in records if r["submitted"])
    to = sum(1 for r in records if r["status"] == "timeout")
    summary = {
        "model": args.model,
        "harness": "opencode-docker",
        "image": args.image,
        "timeout_s": args.timeout,
        "total": n,
        "correct": cor,
        "accuracy": round(cor / n, 6) if n else 0.0,
        "submitted": sub,
        "submit_rate": round(sub / n, 6) if n else 0.0,
        "acc_on_submitted": round(cor / sub, 6) if sub else 0.0,
        "timeouts": to,
        "wall_seconds": round(time.time() - t_start, 1),
        "tasks": records,
    }
    if args.num_shards == 1 and not args.skip_started:
        (out_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"[DONE] {args.model}: correct={cor}/{n} ({cor/n*100:.2f}%), "
        f"submitted={sub}/{n} ({sub/n*100:.1f}%), acc_on_sub={(cor/sub*100 if sub else 0):.2f}%, "
        f"timeouts={to}, wall={summary['wall_seconds']}s",
        flush=True,
    )


if __name__ == "__main__":
    main()
