"""Lightweight Hybrid Rubric Judge for audited MCP and Office tasks (v2 schema).

Evaluates tests/rubric.json items against:
- MCP tasks: post-rollout MCP world-state diff + created/modified workspace files
- Office tasks: created/modified files in solver/workspace/deliveries/ (including
  .docx, .xlsx, .pptx via stdlib zipfile+XML, .pdf via pypdf if installed, and text files)
using a local OpenAI-compatible LLM server (e.g. Qwen3.8-27B on GPU 1 :8035).
"""

from __future__ import annotations

import json
import math
from pathlib import Path
import re
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from typing import Any


def _item_key(obj: Any) -> str | None:
    if not isinstance(obj, dict):
        return None
    for k in ("id", "key", "uuid", "message_id", "ticket_id", "page_id", "channel_id", "name", "email"):
        v = obj.get(k)
        if isinstance(v, (str, int)) and str(v):
            return f"{k}={v}"
    return None


def _diff_json(before: Any, after: Any, max_depth: int = 4) -> Any:
    """Return a compact structural diff containing added/modified elements in `after`."""
    if before == after:
        return None
    if max_depth <= 0 or type(before) is not type(after):
        return after

    if isinstance(after, dict):
        diff: dict[str, Any] = {}
        for k, v_after in after.items():
            if k not in before:
                diff[k] = v_after
            else:
                sub = _diff_json(before[k], v_after, max_depth - 1)
                if sub is not None:
                    diff[k] = sub
        return diff or None

    if isinstance(after, list):
        before_by_key = {}
        keyable = True
        for x in before:
            k = _item_key(x)
            if k is None or k in before_by_key:
                keyable = False
                break
            before_by_key[k] = x
        if keyable and all(_item_key(x) is not None for x in after):
            changed = []
            for x in after:
                k = _item_key(x)
                if k not in before_by_key:
                    changed.append({"_diff": "ADDED", **x})
                elif before_by_key[k] != x:
                    changed.append({"_diff": "MODIFIED", **x})
            return changed or None
        if len(after) >= len(before) and after[: len(before)] == before:
            added = after[len(before) :]
            return added or None
        return after

    return after


def _truncate(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[:limit] + f"\n...[truncated {len(text) - limit} chars]"


def _extract_docx_text(path: Path) -> str:
    with zipfile.ZipFile(path) as zf:
        parts = []
        for name in sorted(zf.namelist()):
            if name in ("word/document.xml",) or re.match(r"word/(header|footer)\d*\.xml$", name):
                root = ET.fromstring(zf.read(name))
                texts = [el.text for el in root.iter() if el.tag.endswith("}t") and el.text]
                if texts:
                    parts.append(" ".join(texts))
        return "\n".join(parts)


def _extract_pptx_text(path: Path) -> str:
    with zipfile.ZipFile(path) as zf:
        slides = sorted(
            [n for n in zf.namelist() if re.match(r"ppt/slides/slide\d+\.xml$", n)],
            key=lambda s: int(re.search(r"slide(\d+)\.xml$", s).group(1)),
        )
        parts = []
        for s in slides[:40]:
            root = ET.fromstring(zf.read(s))
            texts = [el.text for el in root.iter() if el.tag.endswith("}t") and el.text]
            if texts:
                parts.append(f"[{Path(s).stem}] " + " | ".join(texts))
        return "\n".join(parts)


def _extract_xlsx_text(path: Path) -> str:
    with zipfile.ZipFile(path) as zf:
        shared: list[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in root:
                if si.tag.endswith("}si"):
                    t = "".join(el.text or "" for el in si.iter() if el.tag.endswith("}t"))
                    shared.append(t)
        sheets = sorted(
            [n for n in zf.namelist() if re.match(r"xl/worksheets/sheet\d+\.xml$", n)],
            key=lambda s: int(re.search(r"sheet(\d+)\.xml$", s).group(1)),
        )
        parts = []
        for sh in sheets[:15]:
            root = ET.fromstring(zf.read(sh))
            rows_out = []
            for row in root.iter():
                if not row.tag.endswith("}row"):
                    continue
                vals = []
                for c in row:
                    if not c.tag.endswith("}c"):
                        continue
                    t_attr = c.attrib.get("t", "")
                    v_el = next((ch for ch in c if ch.tag.endswith("}v")), None)
                    f_el = next((ch for ch in c if ch.tag.endswith("}f")), None)
                    if t_attr == "s" and v_el is not None and v_el.text and v_el.text.isdigit():
                        idx = int(v_el.text)
                        vals.append(shared[idx] if idx < len(shared) else v_el.text)
                    elif t_attr == "inlineStr":
                        vals.append("".join(el.text or "" for el in c.iter() if el.tag.endswith("}t")))
                    elif v_el is not None and v_el.text:
                        vals.append(f"{v_el.text} (={f_el.text})" if f_el is not None and f_el.text else v_el.text)
                    elif f_el is not None and f_el.text:
                        vals.append(f"={f_el.text}")
                if vals:
                    rows_out.append(" | ".join(vals[:20]))
                if len(rows_out) >= 60:
                    break
            if rows_out:
                parts.append(f"[{Path(sh).stem}]\n" + "\n".join(rows_out))
        return "\n\n".join(parts)


def _extract_pdf_text(path: Path) -> str:
    try:
        import pypdf  # type: ignore
        reader = pypdf.PdfReader(str(path))
        return "\n".join((page.extract_text() or "") for page in reader.pages[:25])
    except Exception:
        return f"[PDF file present: {path.name}, size={path.stat().st_size} bytes]"


def _read_artifact_text(path: Path) -> str:
    ext = path.suffix.lower()
    text_exts = {".md", ".txt", ".json", ".csv", ".tsv", ".html", ".xml", ".yaml", ".yml", ".py"}
    try:
        if ext in text_exts:
            return path.read_text(encoding="utf-8", errors="replace").strip()
        if ext == ".docx":
            return _extract_docx_text(path).strip()
        if ext == ".pptx":
            return _extract_pptx_text(path).strip()
        if ext == ".xlsx":
            return _extract_xlsx_text(path).strip()
        if ext == ".pdf":
            return _extract_pdf_text(path).strip()
    except Exception as exc:
        return f"[Error reading {path.name}: {exc}]"
    return ""


def extract_mcp_evidence(task_dir: Path, run_dir: Path, max_chars: int = 18000) -> dict[str, Any]:
    """Collect post-rollout MCP world-state diff and/or Office delivery artifacts."""
    evidence: dict[str, Any] = {
        "world_state_diff": None,
        "workspace_files": {},
        "has_any_change": False,
    }

    init_ws = task_dir / "environment" / "world_state.json"
    final_ws = run_dir / "mcp_state" / "world_state.json"
    if final_ws.is_file():
        try:
            after = json.loads(final_ws.read_text(encoding="utf-8", errors="replace"))
            before = (
                json.loads(init_ws.read_text(encoding="utf-8", errors="replace"))
                if init_ws.is_file()
                else {}
            )
            diff = _diff_json(before, after)
            if diff:
                evidence["world_state_diff"] = diff
                evidence["has_any_change"] = True
        except Exception as exc:
            evidence["world_state_diff_error"] = str(exc)

    workspace = run_dir / "solver" / "workspace"
    if workspace.is_dir():
        ref_names = set()
        env_dir = task_dir / "environment"
        if env_dir.is_dir():
            for p in env_dir.rglob("*"):
                if p.is_file():
                    ref_names.add(p.name)

        # Prioritize deliveries/ first (especially for Office tasks)
        all_files = sorted(
            [p for p in workspace.rglob("*") if p.is_file()],
            key=lambda p: (0 if str(p.relative_to(workspace)).startswith("deliveries/") else 1, str(p)),
        )
        supported_exts = {".md", ".txt", ".json", ".csv", ".tsv", ".html", ".xml", ".yaml", ".yml", ".py",
                          ".docx", ".xlsx", ".pptx", ".pdf"}
        files_collected: dict[str, str] = {}
        for p in all_files:
            rel = str(p.relative_to(workspace))
            if rel.startswith(".") or "/." in rel:
                continue
            if p.name in ref_names and not rel.startswith("deliveries/"):
                continue
            if p.suffix.lower() not in supported_exts:
                continue
            content = _read_artifact_text(p)
            if content:
                files_collected[rel] = _truncate(content, 5000)
                evidence["has_any_change"] = True
                if len(files_collected) >= 8:
                    break
        if files_collected:
            evidence["workspace_files"] = files_collected

    serialized = json.dumps(evidence, ensure_ascii=False, indent=2)
    if len(serialized) > max_chars:
        if evidence.get("world_state_diff") is not None:
            evidence["world_state_diff"] = _truncate(
                json.dumps(evidence.get("world_state_diff"), ensure_ascii=False),
                max(4000, max_chars - 6000),
            )
        else:
            per_file = max(1500, (max_chars - 2000) // max(1, len(evidence["workspace_files"])))
            evidence["workspace_files"] = {
                k: _truncate(v, per_file) for k, v in evidence["workspace_files"].items()
            }
    return evidence


def _build_judge_prompt(task_instruction: str, items: list[dict[str, Any]], evidence: dict[str, Any]) -> list[dict[str, str]]:
    item_specs = []
    for it in items:
        item_specs.append({
            "id": it["id"],
            "role": it.get("role", "positive"),
            "target": it.get("target"),
            "criterion": it.get("criterion", ""),
            "pass_condition": it.get("pass_condition", ""),
            "fail_examples": it.get("fail_examples", []),
        })

    system_msg = (
        "You are a strict, objective rubric grader for enterprise agent tasks. "
        "Grade each atomic rubric item independently as true (YES) or false (NO) "
        "based ONLY on the post-rollout evidence provided. "
        "Accept equivalent phrasings and paraphrases when pass_condition is met; "
        "fail if the required target/artifact is missing, empty, or contradicts the criterion. "
        "Respond with ONLY a valid JSON object matching: "
        '{"results": [{"id": "<item_id>", "passed": true, "reason": "<brief <=20 words>"}]}'
    )

    user_msg = (
        f"## Task Summary (excerpt)\n{_truncate(task_instruction.strip(), 1800)}\n\n"
        f"## Post-Rollout Evidence (MCP World-State Diff & Created/Delivered Files)\n"
        f"```json\n{json.dumps(evidence, ensure_ascii=False, indent=2)}\n```\n\n"
        f"## Rubric Items to Grade\n"
        f"```json\n{json.dumps(item_specs, ensure_ascii=False, indent=2)}\n```\n\n"
        "Return ONLY the JSON object with `results` covering every item id."
    )
    return [
        {"role": "system", "content": system_msg},
        {"role": "user", "content": user_msg},
    ]


def _extract_json_object(text: str) -> dict[str, Any]:
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    try:
        obj = json.loads(text)
        if isinstance(obj, dict):
            return obj
    except json.JSONDecodeError:
        pass
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        obj = json.loads(text[start : end + 1])
        if isinstance(obj, dict):
            return obj
    raise ValueError(f"Could not parse JSON object from judge response: {text[:300]}")


def _call_judge_llm(
    messages: list[dict[str, str]],
    judge_url: str,
    judge_model: str,
    timeout: int = 60,
    max_retries: int = 2,
) -> dict[str, Any]:
    url = judge_url.rstrip("/")
    if not url.endswith("/chat/completions"):
        if url.endswith("/v1"):
            url = f"{url}/chat/completions"
        else:
            url = f"{url}/v1/chat/completions"

    payload = {
        "model": judge_model,
        "messages": messages,
        "temperature": 0.0,
        "max_tokens": 1536,
        "chat_template_kwargs": {"enable_thinking": False},
    }
    body = json.dumps(payload).encode("utf-8")
    last_err: Exception | None = None
    for attempt in range(max_retries + 1):
        try:
            req = urllib.request.Request(
                url,
                data=body,
                headers={"Content-Type": "application/json", "Authorization": "Bearer EMPTY"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = json.loads(resp.read().decode("utf-8"))
            content = raw["choices"][0]["message"].get("content") or ""
            return _extract_json_object(content)
        except Exception as exc:
            last_err = exc
            if attempt < max_retries:
                time.sleep(0.5 * (attempt + 1))
    raise RuntimeError(f"Rubric judge LLM call failed after {max_retries + 1} attempts: {last_err}")


def score_rubric_v2(
    task_dir: Path,
    run_dir: Path,
    assertion_score: float,
    assertion_all_passed: bool,
    judge_url: str | None,
    judge_model: str = "Qwen3.8-27B",
    timeout: int = 60,
) -> dict[str, Any]:
    """Compute hybrid reward combining deterministic assertion_score and tests/rubric.json."""
    rubric_path = task_dir / "tests" / "rubric.json"
    if not judge_url or not rubric_path.is_file():
        return {
            "mode": "assertion_only",
            "final_score": float(assertion_score),
            "all_passed": bool(assertion_all_passed),
            "assertion_score": float(assertion_score),
            "rubric_score": None,
            "weights": {"assertion": 1.0, "rubric": 0.0},
            "items": [],
        }

    rubric = json.loads(rubric_path.read_text(encoding="utf-8"))
    items = rubric.get("items") or []
    hw = rubric.get("hybrid_weights") or {"assertion": 1.0, "rubric": 0.0}
    w_a = float(hw.get("assertion", 1.0))
    w_r = float(hw.get("rubric", 0.0))

    if not items or w_r <= 0.0:
        return {
            "mode": "pure_assertion",
            "final_score": float(assertion_score),
            "all_passed": bool(assertion_all_passed),
            "assertion_score": float(assertion_score),
            "rubric_score": None,
            "weights": {"assertion": 1.0, "rubric": 0.0},
            "items": [],
        }

    evidence = extract_mcp_evidence(task_dir, run_dir)
    if not evidence.get("has_any_change"):
        graded = [
            {
                "id": it["id"],
                "role": it.get("role", "positive"),
                "weight": float(it.get("weight", 1.0)),
                "passed": False if (it.get("target") or {}).get("required_nonempty", True) else True,
                "reason": "No post-rollout MCP state changes or workspace artifacts found.",
            }
            for it in items
        ]
    else:
        instruction = (task_dir / "instruction.md").read_text(encoding="utf-8", errors="replace")
        messages = _build_judge_prompt(instruction, items, evidence)
        parsed = _call_judge_llm(messages, judge_url=judge_url, judge_model=judge_model, timeout=timeout)
        by_id = {
            str(r.get("id")): r
            for r in (parsed.get("results") or [])
            if isinstance(r, dict) and r.get("id") is not None
        }
        graded = []
        for it in items:
            res = by_id.get(str(it["id"]), {})
            graded.append({
                "id": it["id"],
                "role": it.get("role", "positive"),
                "weight": float(it.get("weight", 1.0)),
                "passed": bool(res.get("passed", False)),
                "reason": str(res.get("reason", "missing from judge output")),
            })

    pos = [g for g in graded if g["role"] != "guard"]
    guards = [g for g in graded if g["role"] == "guard"]

    if pos:
        total_w = sum(g["weight"] for g in pos)
        rubric_score = sum(g["weight"] for g in pos if g["passed"]) / total_w if total_w > 0 else 0.0
    else:
        rubric_score = 1.0

    guard_failed = any(not g["passed"] for g in guards)
    if guard_failed and rubric.get("guard_policy") == "multiply_0.5_on_guard_fail":
        rubric_score *= 0.5

    w_sum = w_a + w_r
    if w_sum > 0 and not math.isclose(w_sum, 1.0, abs_tol=1e-4):
        w_a, w_r = w_a / w_sum, w_r / w_sum

    final_score = max(0.0, min(1.0, w_a * float(assertion_score) + w_r * float(rubric_score)))
    all_passed = bool(assertion_all_passed) and all(g["passed"] for g in graded)

    result = {
        "mode": "hybrid",
        "final_score": float(final_score),
        "all_passed": all_passed,
        "assertion_score": float(assertion_score),
        "rubric_score": float(rubric_score),
        "guard_failed": guard_failed,
        "weights": {"assertion": w_a, "rubric": w_r},
        "items": graded,
    }
    try:
        (run_dir / "rubric_verification.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    except Exception:
        pass
    return result
