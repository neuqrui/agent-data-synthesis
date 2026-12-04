#!/usr/bin/env python3
"""Strict, quote-grounded LLM double-check for office_verifier text assertions.

1) Runs deterministic office_verifier first on every completed run.
2) ONLY failed prose/structure/negative assertions are eligible for LLM review:
     {"doc_contains_all", "doc_not_contains", "doc_sections_in_order", "doc_contains_metric"}
   Hard table/numeric/file/formula assertions remain 100% deterministic Python.
3) Sends ONLY the failed text assertions + candidate deliverable text (NO reference
   answer prose, preventing reference-vs-candidate confusion).
4) Every `equivalent_pass: true` override MUST include a verbatim `candidate_quote`
   copied from the candidate text; Python verifies the quote appears in the candidate
   deliverable before accepting the override.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
from pathlib import Path
import re
import sys
import urllib.request
from typing import Any

PIPELINE_ROOT = Path(__file__).resolve().parent
if str(PIPELINE_ROOT) not in sys.path:
    sys.path.insert(0, str(PIPELINE_ROOT))

import office_verifier

TEXT_CHECKABLE_TYPES = {
    "doc_contains_all",
    "doc_not_contains",
    "doc_sections_in_order",
    "doc_contains_metric",
}

SYSTEM_PROMPT = """You are a strict, evidence-based auditor reviewing ONLY failed text/structure/negative assertions from a deterministic office-document verifier.

You will receive:
1) FAILED TEXT ASSERTIONS (id, type, description, exact deterministic failure detail).
2) CANDIDATE DELIVERABLE TEXT (the submission being graded).

For EACH failed assertion id, decide `equivalent_pass` (true/false):
- Set `equivalent_pass: true` ONLY IF the CANDIDATE DELIVERABLE TEXT genuinely satisfies the assertion's substance and failed solely due to brittle literal matching:
  * `doc_contains_all`: equivalent wording, unit, or notation for the missing item(s) is clearly present in the candidate (e.g., "million barrels per day" vs "mb/d", "Table 10b" vs "10btab", "1.01 million" vs "1,014 thousand" when numerically equivalent, or exact same concept worded naturally). If ALL missing patterns are genuinely covered in substance, true; if ANY required number, date, entity, or fact is genuinely missing or wrong, false!
  * `doc_not_contains`: the forbidden term ONLY appears in an explicit negation/warning explaining NOT to cite or use that outdated regulation/filename/placeholder (or in a "superseded/do-not-use" comparison note). If it is cited as valid/current or left as an unfilled placeholder, false!
  * `doc_sections_in_order`: all required sections exist in the right logical order, just with synonymous heading wording. If a required section is missing or out of order, false!
  * `doc_contains_metric`: the exact metric value (in equivalent unit/rounding) IS present in the candidate in the right semantic context, just with synonymous surrounding keywords. If the number is wrong or missing, false!
- Whenever `equivalent_pass: true`, you MUST copy a verbatim substring (10-140 chars) directly from CANDIDATE DELIVERABLE TEXT into `candidate_quote` proving it. If you cannot provide a verbatim quote from CANDIDATE DELIVERABLE TEXT, you MUST set `equivalent_pass: false` and `candidate_quote: ""`.

Output ONLY valid compact JSON:
{"assertion_overrides":[{"id":"...","equivalent_pass":false,"candidate_quote":"","reason":"<=18 words"}],"summary":"one short sentence <=25 words"}"""


def probe_model(base_url: str) -> str:
    url = base_url.rstrip("/") + "/models"
    with urllib.request.urlopen(url, timeout=15) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    models = data.get("data") or []
    if not models:
        raise RuntimeError(f"No models returned by {url}")
    return str(models[0]["id"])


def extract_dir_text(directory: Path, max_chars: int = 45000) -> tuple[str, str]:
    """Return (formatted_excerpt, full_concatenated_text)."""
    if not directory.is_dir():
        return "(directory not found)", ""
    parts: list[str] = []
    full_parts: list[str] = []
    used = 0
    files = sorted(p for p in directory.rglob("*") if p.is_file() and not p.name.startswith("."))
    for idx, p in enumerate(files):
        try:
            txt = office_verifier.extract_document_text(p)
        except Exception as exc:
            txt = f"(extract error: {exc})"
        full_parts.append(txt)
        header = f"=== FILE: {p.relative_to(directory)} ===\n"
        remaining_files = max(1, len(files) - idx)
        budget = max(1200, (max_chars - used) // remaining_files)
        snippet = txt[:budget]
        block = header + snippet + ("\n...[truncated]" if len(txt) > budget else "")
        parts.append(block)
        used += len(block)
    return "\n\n".join(parts), "\n\n".join(full_parts)


def collect_targeted_snippets(full_cand_text: str, failed_items: list[dict[str, Any]], max_chars: int = 5000) -> str:
    snippets: list[str] = []
    for item in failed_items:
        detail = str(item.get("detail") or "")
        quoted = re.findall(r"'([^']{2,60})'", detail)
        for q in quoted[:4]:
            m = re.search(re.escape(q), full_cand_text, re.IGNORECASE)
            if m:
                ctx = full_cand_text[max(0, m.start() - 120) : m.end() + 120].replace("\n", " ")
                snippets.append(f"[{item['id']}] match {q!r}: ...{ctx}...")
    return "\n".join(snippets)[:max_chars]


def _norm_ws(s: str) -> str:
    return re.sub(r"\s+", " ", office_verifier.normalize_text(s)).strip().lower()


def quote_is_grounded(quote: str, full_cand_norm: str) -> bool:
    q = _norm_ws(quote)
    if len(q) < 6:
        return False
    if q in full_cand_norm:
        return True
    tokens = [t for t in re.split(r"[^a-z0-9£$%./-]+", q) if len(t) >= 2]
    if len(tokens) >= 3:
        for i in range(len(tokens) - 2):
            phrase = " ".join(tokens[i : i + 3])
            if phrase in full_cand_norm:
                return True
    return False


def call_llm(base_url: str, model: str, user_prompt: str, *, temperature: float = 0.0, max_tokens: int = 2048) -> dict[str, Any]:
    url = base_url.rstrip("/") + "/chat/completions"
    payload = {
        "model": model,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "chat_template_kwargs": {"enable_thinking": False},
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer local"},
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    content = (body["choices"][0]["message"].get("content") or "").strip()
    if "```" in content:
        m = re.search(r"```(?:json)?\s*(\{.*\})\s*```", content, re.S)
        if m:
            content = m.group(1)
    start = content.find("{")
    end = content.rfind("}")
    if start >= 0 and end > start:
        content = content[start : end + 1]
    return json.loads(content, strict=False)


def compute_score(results: list[dict[str, Any]], override_map: dict[str, bool]) -> tuple[float, int, list[str]]:
    pos_total = 0.0
    pos_earned = 0.0
    neg_penalty = 0.0
    passed_cnt = 0
    rescued_ids: list[str] = []
    for r in results:
        w = float(r.get("weight", 1.0))
        is_neg = bool(r.get("negative"))
        passed = bool(r["passed"])
        if not passed and r.get("type") in TEXT_CHECKABLE_TYPES and override_map.get(r["id"]):
            passed = True
            rescued_ids.append(r["id"])
        if passed:
            passed_cnt += 1
        if is_neg:
            if not passed:
                neg_penalty += w
        else:
            pos_total += w
            if passed:
                pos_earned += w
    if pos_total <= 0 or pos_earned <= 0:
        score = 0.0
    else:
        score = round(max(0.0, pos_earned - neg_penalty) / pos_total, 4)
    return score, passed_cnt, rescued_ids


def check_one_run(
    run_dir: Path,
    runs_root: Path,
    base_url: str,
    model: str,
    *,
    write_manifest: bool = False,
) -> dict[str, Any]:
    mp = run_dir / "manifest.json"
    manifest = json.loads(mp.read_text(encoding="utf-8"))
    tid = run_dir.name.split("-")[0]
    task_root = runs_root / tid
    spec_path = task_root / "harbor_task/tests/assertions.json"
    deliv_dir = run_dir / "solver/workspace/deliveries"

    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    rep = office_verifier.verify_deliveries(spec, deliv_dir)
    failed_all = [r for r in rep["results"] if not r["passed"]]
    failed_text = [r for r in failed_all if r.get("type") in TEXT_CHECKABLE_TYPES]
    failed_hard = [r for r in failed_all if r.get("type") not in TEXT_CHECKABLE_TYPES]

    if not failed_text:
        reason = "All assertions passed." if not failed_all else f"No text failures ({len(failed_hard)} hard table/file failures kept)."
        out = {
            "task_id": tid,
            "programmatic_reward": rep["partial_credit"],
            "double_check_reward": rep["partial_credit"],
            "passed_count": rep["passed_count"],
            "dc_passed_count": rep["passed_count"],
            "total_count": rep["total_count"],
            "failed_text_count": 0,
            "failed_hard_count": len(failed_hard),
            "rescued_ids": [],
            "rejected_ungrounded": [],
            "llm_called": False,
            "summary": reason,
            "assertion_overrides": [],
        }
        if write_manifest:
            manifest["llm_double_check"] = {
                "model": model,
                "double_check_reward": out["double_check_reward"],
                "dc_passed_count": out["dc_passed_count"],
                "total_count": out["total_count"],
                "rescued_ids": [],
                "rejected_ungrounded": [],
                "llm_called": False,
                "summary": reason,
            }
            tmp = mp.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            os.replace(tmp, mp)
        return out

    failed_brief = [
        {
            "id": f["id"],
            "type": f["type"],
            "weight": f.get("weight", 1.0),
            "description": str(f.get("description") or "")[:180],
            "detail": str(f.get("detail") or "")[:240],
        }
        for f in failed_text
    ]
    cand_excerpt, full_cand = extract_dir_text(deliv_dir, max_chars=45000)
    full_cand_norm = _norm_ws(full_cand)
    targeted = collect_targeted_snippets(full_cand, failed_text)

    user_prompt = (
        f"Task ID: {tid}\n"
        f"FAILED TEXT ASSERTIONS TO AUDIT ({len(failed_brief)}):\n"
        f"{json.dumps(failed_brief, ensure_ascii=False, indent=1)}\n\n"
        f"TARGETED SNIPPETS IN CANDIDATE:\n{targeted or '(none)'}\n\n"
        f"CANDIDATE DELIVERABLE TEXT:\n{cand_excerpt}"
    )

    verdict = call_llm(base_url, model, user_prompt)
    override_map: dict[str, bool] = {}
    rejected_ungrounded: list[str] = []
    for o in verdict.get("assertion_overrides") or []:
        if not isinstance(o, dict) or not o.get("id"):
            continue
        aid = str(o["id"])
        want_pass = bool(o.get("equivalent_pass"))
        if want_pass:
            quote = str(o.get("candidate_quote") or "")
            if quote_is_grounded(quote, full_cand_norm):
                override_map[aid] = True
            else:
                override_map[aid] = False
                rejected_ungrounded.append(aid)
                o["equivalent_pass"] = False
                o["grounding_rejected"] = True
        else:
            override_map[aid] = False

    dc_reward, dc_passed, rescued_ids = compute_score(rep["results"], override_map)
    out = {
        "task_id": tid,
        "programmatic_reward": rep["partial_credit"],
        "double_check_reward": dc_reward,
        "passed_count": rep["passed_count"],
        "dc_passed_count": dc_passed,
        "total_count": rep["total_count"],
        "failed_text_count": len(failed_text),
        "failed_hard_count": len(failed_hard),
        "rescued_ids": rescued_ids,
        "rejected_ungrounded": rejected_ungrounded,
        "llm_called": True,
        "summary": verdict.get("summary") or "",
        "assertion_overrides": verdict.get("assertion_overrides") or [],
    }
    if write_manifest:
        manifest["llm_double_check"] = {
            "model": model,
            "double_check_reward": dc_reward,
            "dc_passed_count": dc_passed,
            "total_count": rep["total_count"],
            "rescued_ids": rescued_ids,
            "rejected_ungrounded": rejected_ungrounded,
            "llm_called": True,
            "summary": out["summary"],
        }
        tmp = mp.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(tmp, mp)
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description="Quote-grounded LLM double-check for text assertions.")
    ap.add_argument("--infer-dir", required=True)
    ap.add_argument("--runs-root", default="/data/home/Yichen/liuqirui/agent-data-synthesis/generated/batch/runs")
    ap.add_argument("--base-url", default="http://10.98.36.100:8008/v1")
    ap.add_argument("--model", default=None)
    ap.add_argument("--max-score", type=float, default=1.01, help="Check completed runs with score < max-score (default: all)")
    ap.add_argument("--workers", type=int, default=12)
    ap.add_argument("--write-manifest", action="store_true")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    infer_dir = Path(args.infer_dir)
    runs_root = Path(args.runs_root)
    model = args.model or probe_model(args.base_url)

    targets: list[Path] = []
    for rd in sorted(infer_dir.iterdir()):
        mp = rd / "manifest.json"
        if not mp.is_file():
            continue
        m = json.loads(mp.read_text(encoding="utf-8"))
        if m.get("status") != "completed":
            continue
        pv = m.get("programmatic_verification") or {}
        sc = pv.get("partial_credit")
        if sc is not None and float(sc) < args.max_score:
            targets.append(rd)

    print(f"Auditing {len(targets)} completed runs with {model} @ {args.base_url} (workers={args.workers})", flush=True)
    results: list[dict[str, Any]] = []
    errors: list[tuple[str, str]] = []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futs = {
            pool.submit(check_one_run, rd, runs_root, args.base_url, model, write_manifest=args.write_manifest): rd
            for rd in targets
        }
        for idx, fut in enumerate(as_completed(futs), 1):
            rd = futs[fut]
            try:
                res = fut.result()
                results.append(res)
                if idx % 20 == 0 or idx == len(targets):
                    print(f"  progress: {idx}/{len(targets)} (errors={len(errors)})", flush=True)
            except Exception as exc:
                errors.append((rd.name.split("-")[0], str(exc)))
                print(f"  ERROR {rd.name}: {exc}", flush=True)

    results.sort(key=lambda r: (r["double_check_reward"], r["programmatic_reward"]), reverse=True)
    out_path = Path(args.out) if args.out else (infer_dir / "double_check.jsonl")
    out_path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in results) + ("\n" if results else ""), encoding="utf-8")
    print(f"Done: audited={len(results)}, errors={len(errors)}, wrote={out_path}", flush=True)


if __name__ == "__main__":
    main()
