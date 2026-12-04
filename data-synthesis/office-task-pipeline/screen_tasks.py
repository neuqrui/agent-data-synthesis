#!/usr/bin/env python3
"""Screen Harbor office tasks with one fast LLM call per task to filter out vision/internet tasks.

Writes into --output-dir:
  - task_screen.jsonl:    full classification for every discovered task
  - non_vision_tasks.txt: task_dir paths where needs_vision=false and needs_internet=false
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any
from urllib.request import ProxyHandler, Request, build_opener

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from infer import discover_tasks, probe_endpoint_model, task_key  # noqa: E402
from pipeline import credential_env  # noqa: E402

SYSTEM_PROMPT = """You classify office-agent benchmark tasks for a text-only, offline coding/office agent.
Return ONLY a JSON object with these exact keys:
{
  "needs_vision": true or false,
  "needs_internet": true or false,
  "deliverable_types": ["xlsx", "docx", ...],
  "reason": "short one-sentence explanation"
}

Rules for needs_vision:
- true if the task requires creating or visually checking slide decks (PPTX), graphic/layout-heavy PDFs (one-pagers, brochures, posters, dashboards with visual layout), geographic maps/choropleths, charts/plots/diagrams, or inspecting images/scanned PDFs.
- false if the task is primarily data/table processing (XLSX, CSV, TSV, JSON), financial/statistical reconciliation, structured text reports (DOCX, MD, TXT) without charts/maps/visual design requirements, or writing code/scripts.

Rules for needs_internet:
- true if the task requires downloading external datasets, map boundaries, web pages, or assets not provided in reference_files.
- false if all required data is in reference_files.
"""


def build_user_prompt(task_dir: Path) -> str:
    instruction = (task_dir / "instruction.md").read_text(encoding="utf-8")
    refs_dir = task_dir / "environment" / "reference_files"
    ref_names = (
        sorted(str(p.relative_to(refs_dir)) for p in refs_dir.rglob("*") if p.is_file())
        if refs_dir.is_dir()
        else []
    )
    shape_path = task_dir / "tests" / "deliverable_shape.md"
    shape_excerpt = shape_path.read_text(encoding="utf-8")[:1200] if shape_path.is_file() else ""
    parts = [
        f"Reference files: {json.dumps(ref_names, ensure_ascii=False)}",
        "",
        "=== instruction.md ===",
        instruction[:6000],
    ]
    if shape_excerpt:
        parts.extend(["", "=== deliverable_shape.md (excerpt) ===", shape_excerpt])
    return "\n".join(parts)


def parse_json_response(raw: str) -> dict[str, Any]:
    text = raw.strip()
    if "</think>" in text:
        text = text.split("</think>", 1)[1].strip()
    if text.startswith("```"):
        lines = text.splitlines()
        text = "\n".join(line for line in lines if not line.strip().startswith("```")).strip()
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end >= start:
        text = text[start : end + 1]
    return json.loads(text)


def screen_one(task_dir: Path, base_url: str, model: str, timeout: int) -> dict[str, Any]:
    key = task_key(task_dir)
    url = base_url.rstrip("/") + "/chat/completions"
    headers = {"Content-Type": "application/json"}
    key_env = credential_env(base_url)
    if key_env and os.environ.get(key_env):
        headers["Authorization"] = f"Bearer {os.environ[key_env]}"

    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_user_prompt(task_dir)},
        ],
        "temperature": 0.0,
        "max_tokens": 256,
        "chat_template_kwargs": {"enable_thinking": False},
    }
    opener = build_opener(ProxyHandler({})) if not key_env else build_opener()
    req = Request(url, data=json.dumps(body).encode("utf-8"), headers=headers, method="POST")

    try:
        with opener.open(req, timeout=timeout) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        content = payload["choices"][0]["message"].get("content") or ""
        parsed = parse_json_response(content)
        return {
            "task_id": key,
            "task_dir": str(task_dir.resolve()),
            "needs_vision": bool(parsed.get("needs_vision", True)),
            "needs_internet": bool(parsed.get("needs_internet", False)),
            "deliverable_types": parsed.get("deliverable_types") or [],
            "reason": str(parsed.get("reason") or ""),
            "error": None,
        }
    except Exception as exc:
        return {
            "task_id": key,
            "task_dir": str(task_dir.resolve()),
            "needs_vision": None,
            "needs_internet": None,
            "deliverable_types": [],
            "reason": "",
            "error": str(exc),
        }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tasks", type=Path, required=True, help="Harbor tasks root directory")
    parser.add_argument("--output-dir", type=Path, required=True, help="Directory for task_screen.jsonl and non_vision_tasks.txt")
    parser.add_argument("--base-url", default="http://127.0.0.1:8010/v1", help="OpenAI-compatible vLLM endpoint")
    parser.add_argument("--model", default=None, help="Served model name (auto-detected from /models if omitted)")
    parser.add_argument("--workers", type=int, default=16)
    parser.add_argument("--timeout", type=int, default=60)
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()

    tasks = discover_tasks(args.tasks.resolve())
    if args.limit is not None:
        tasks = tasks[: args.limit]
    if not tasks:
        raise SystemExit(f"No Harbor tasks found under {args.tasks}")

    model, _ = probe_endpoint_model(args.base_url, args.model)
    print(f"Screening {len(tasks)} tasks with model={model} url={args.base_url} workers={args.workers}", flush=True)

    results: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(screen_one, td, args.base_url, model, args.timeout) for td in tasks]
        for fut in as_completed(futures):
            results.append(fut.result())

    results.sort(key=lambda r: r["task_id"])
    args.output_dir.mkdir(parents=True, exist_ok=True)
    jsonl_path = args.output_dir / "task_screen.jsonl"
    txt_path = args.output_dir / "non_vision_tasks.txt"

    kept: list[str] = []
    counts = Counter()
    ext_counts = Counter()
    with jsonl_path.open("w", encoding="utf-8") as fh:
        for row in results:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            if row["error"]:
                counts["error"] += 1
            elif row["needs_vision"]:
                counts["needs_vision"] += 1
            elif row["needs_internet"]:
                counts["needs_internet"] += 1
            else:
                counts["kept_non_vision"] += 1
                kept.append(row["task_dir"])
                for ext in row.get("deliverable_types") or []:
                    ext_counts[str(ext).lower().lstrip(".")] += 1

    txt_path.write_text("\n".join(kept) + ("\n" if kept else ""), encoding="utf-8")
    summary = {
        "total": len(results),
        "counts": dict(counts),
        "kept_deliverable_types": dict(ext_counts.most_common(12)),
        "task_screen_jsonl": str(jsonl_path.resolve()),
        "non_vision_tasks_txt": str(txt_path.resolve()),
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
