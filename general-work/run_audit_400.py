#!/usr/bin/env python3
"""Parallel OpenCode auditor for 400 Office + MCP tasks using Qwen3.8-27B."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
PROMPT_PATH = ROOT / "data-synthesis/office-task-pipeline/task_and_verifier_audit_prompt.md"
DEFAULT_LOG_DIR = ROOT / "generated/general-work/audit-logs"
PORTS = [int(p) for p in os.environ.get("AUDIT_PORTS", "8035").split(",")]

def wait_ports(ports: list[int], timeout_s: int = 300) -> list[int]:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        ready = []
        for p in ports:
            try:
                with urlopen(f"http://127.0.0.1:{p}/v1/models", timeout=3) as f:
                    data = json.load(f)
                if any(m.get("id") == "Qwen3.8-27B" for m in data.get("data", [])):
                    ready.append(p)
            except Exception:
                pass
        if len(ready) == len(ports):
            return ready
        print(f"[wait_ports] ready={ready}/{ports}", flush=True)
        time.sleep(5)
    ready = []
    for p in ports:
        try:
            with urlopen(f"http://127.0.0.1:{p}/v1/models", timeout=3) as f:
                if any(m.get("id") == "Qwen3.8-27B" for m in json.load(f).get("data", [])):
                    ready.append(p)
        except Exception:
            pass
    if not ready:
        raise RuntimeError("No Qwen3.8-27B endpoints became ready!")
    return ready


def validate_outputs(task_dir: Path) -> tuple[bool, str]:
    rp = task_dir / "audit_report.json"
    rb = task_dir / "tests" / "rubric.json"
    if not rp.is_file():
        return False, "missing audit_report.json"
    if not rb.is_file():
        return False, "missing tests/rubric.json"
    try:
        rep = json.loads(rp.read_text(encoding="utf-8"))
        rub = json.loads(rb.read_text(encoding="utf-8"))
    except Exception as exc:
        return False, f"invalid json: {exc}"
    if rep.get("status") not in ("PASS", "FIXED", "DROP_UNSALVAGEABLE"):
        return False, "bad status: " + str(rep.get("status"))
    hw = rub.get("hybrid_weights") or {}
    wa = float(hw.get("assertion", -1))
    wr = float(hw.get("rubric", -1))
    if abs((wa + wr) - 1.0) > 1e-3:
        return False, f"hybrid_weights sum != 1.0: {hw}"
    items = rub.get("items")
    if not isinstance(items, list):
        return False, "rubric.json items not list"
    if items:
        wsum = sum(float(it.get("weight", 0)) for it in items)
        if abs(wsum - 1.0) > 1e-2:
            return False, f"rubric item weights sum={wsum:.3f} != 1.0"
    elif wr > 1e-6:
        return False, f"items empty but rubric weight={wr}"
    return True, "ok"


def audit_one(task_type: str, task_dir: Path, port: int, system_prompt: str, log_dir: Path, timeout_s: int) -> dict:
    task_id = f"{task_type}/{task_dir.name}"
    ok, _ = validate_outputs(task_dir)
    if ok:
        rep = json.loads((task_dir / "audit_report.json").read_text(encoding="utf-8"))
        rub = json.loads((task_dir / "tests" / "rubric.json").read_text(encoding="utf-8"))
        return {
            "task_id": task_id, "task_type": task_type, "skipped": True, "ok": True,
            "status": rep.get("status"), "hybrid_weights": rub.get("hybrid_weights"),
            "rubric_items": len(rub.get("items", [])), "elapsed_s": 0.0,
        }

    t0 = time.time()
    tmp_home = Path(tempfile.mkdtemp(prefix=f"audit-oc-{task_dir.name[:24]}-", dir="/tmp"))
    oc_cfg = {
        "$schema": "https://opencode.ai/config.json",
        "model": "audit/Qwen3.8-27B",
        "providers": {
            "audit": {
                "name": "Audit27B",
                "package": "@opencode/ai/providers/openai-compatible",
                "settings": {"baseURL": f"http://127.0.0.1:{port}/v1", "apiKey": "local"},
                "models": {
                    "Qwen3.8-27B": {
                        "name": "Qwen3.8-27B",
                        "capabilities": {"tools": True, "input": ["text"], "output": ["text"]},
                        "limit": {"context": 65536, "output": 16384, "input": 49152},
                        "compatibility": {"maxTokensField": "max_tokens", "reasoningField": "reasoning_content"},
                        "body": {
                            "temperature": 0.2,
                            "chat_template_kwargs": {"enable_thinking": True, "reasoning_effort": "low"},
                        },
                    }
                },
            }
        },
        "permissions": [
            {"action": "shell", "resource": "*", "effect": "allow"},
            {"action": "edit", "resource": "*", "effect": "allow"},
            {"action": "read", "resource": "*", "effect": "allow"},
            {"action": "webfetch", "resource": "*", "effect": "deny"},
        ],
        "policies": [
            {"action": "provider.use", "resource": "*", "effect": "deny"},
            {"action": "provider.use", "resource": "audit", "effect": "allow"},
            {"action": "skill.use", "resource": "*", "effect": "deny"},
            {"action": "plugin.use", "resource": "*", "effect": "deny"},
            {"action": "websearch.use", "resource": "*", "effect": "deny"},
            {"action": "mcp.use", "resource": "*", "effect": "deny"},
        ],
        "agents": {"task-auditor": {"system": system_prompt}},
    }
    (tmp_home / "opencode.json").write_text(json.dumps(oc_cfg, indent=2), encoding="utf-8")
    if task_type == "office":
        user_msg = (
            "Audit and repair this `office` task package mounted at `/work`. Be concise and finish within 6–10 tool turns:\n"
            "1. In 1–2 shell commands, read `/work/instruction.md`, `/work/tests/assertions.json`, `/work/tests/rubric.md`, and spot-check key headers/numbers in `/work/environment/reference_files/` (or `/work/reference_files/`).\n"
            "2. Classify every assertion in `tests/assertions.json` into KEEP_ASSERTION, RELAX_ASSERTION, or CONVERT_TO_RUBRIC: keep structured file/sheet/column/numeric/formula/count checks as assertions; convert ONLY brittle free-text/prose keyword checks (and key qualitative rubric criteria from `rubric.md`) into concise atomic Yes/No items in `/work/tests/rubric.json` (version 2, `hybrid_weights` summing to 1.0, item weights summing to 1.0). Sync `hybrid_weights` in `tests/assertions.json` to match `tests/rubric.json`.\n"
            "3. Apply only high-confidence fixes to `tests/assertions.json` (and `instruction.md` only if genuinely ambiguous/leaking), and write `/work/tests/rubric.json`.\n"
            "4. Run ONE short Python check in `/tmp` verifying: (a) empty deliveries dir scores `0.0` with `tests/office_verifier.py` / `tests/verify.py`, (b) a minimal empty/shell file scores `< 0.2`, (c) `tests/assertions.json` and `tests/rubric.json` are valid JSON with exact normalized weights. Do NOT waste turns fabricating giant multi-sheet `.xlsx`/`.docx` positive files from scratch; set `valid_positive` to `{\"reward\": null, \"passed\": true, \"note\": \"skipped full synthetic office binary\"}` if no `completed_work/` exists.\n"
            "5. Write `/work/audit_report.json` and stop immediately. Do NOT modify `/work/opencode.json`."
        )
    else:
        user_msg = (
            "Audit and repair this `mcp` task package mounted at `/work`. Be concise and finish within 8–12 tool turns:\n"
            "1. In 1–2 shell commands, inspect `/work/instruction.md`, `/work/tests/verify.py`, and key initial state in `/work/environment/`.\n"
            "2. Classify every check in `tests/verify.py` into KEEP_ASSERTION, RELAX_ASSERTION, or CONVERT_TO_RUBRIC: keep DB/SaaS state/numeric/entity/recipient/guard checks as assertions; convert ONLY brittle free-text/email/Slack prose keyword checks to lightweight atomic Yes/No items in `/work/tests/rubric.json` (if assertions are already clean, use `items: []` and `hybrid_weights: {assertion: 1.0, rubric: 0.0}`).\n"
            "3. Apply high-confidence fixes to `tests/verify.py` (and `instruction.md` only if genuinely defective) and write `/work/tests/rubric.json`.\n"
            "4. Run ONE concise Python test script in `/tmp` verifying `tests/verify.py` on initial state (== 0.0), minimal valid positive (== 1.0), near-miss counterexample (< 1.0), and shell-only (< 0.2), plus `tests/rubric.json` schema, then clean `/tmp`.\n"
            "5. Write `/work/audit_report.json` and stop immediately. Do NOT modify `/work/opencode.json`."
        )
    cname = f"audit-{os.getpid()}-{int(t0*1000) % 1000000}-{abs(hash(task_id)) % 10000}"
    cmd = [
        "docker", "run", "--rm", "--name", cname,
        "--network", "host",
        "-e", "HOME=/tmp/home",
        "-e", "XDG_DATA_HOME=/tmp/home",
        "-e", "OPENCODE_DISABLE_AUTOUPDATE=1",
        "-e", "OPENCODE_DISABLE_MODELS_FETCH=1",
        "-v", f"{task_dir}:/work",
        "-v", f"{tmp_home}:/tmp/home",
        "-v", f"{tmp_home}/opencode.json:/work/opencode.json:ro",
        "-w", "/work",
        "office-synth:1",
        "opencode", "run", "--standalone", "--auto", "--format", "json",
        "--model", "audit/Qwen3.8-27B", "--agent", "task-auditor", user_msg,
    ]
    tlog = log_dir / "tasks" / f"{task_type}__{task_dir.name}.log"
    tlog.parent.mkdir(parents=True, exist_ok=True)
    rc = -1
    err = None
    try:
        with tlog.open("w", encoding="utf-8") as lf:
            proc = subprocess.run(cmd, stdout=lf, stderr=subprocess.STDOUT, timeout=timeout_s)
            rc = proc.returncode
    except subprocess.TimeoutExpired:
        subprocess.run(["docker", "rm", "-f", cname], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        err = f"timeout({timeout_s}s)"
    except Exception as exc:
        err = str(exc)
    finally:
        # Clean up mount-point empty file if docker created one
        oc_in_work = task_dir / "opencode.json"
        if oc_in_work.exists() and oc_in_work.stat().st_size == 0:
            oc_in_work.unlink(missing_ok=True)
        shutil.rmtree(tmp_home, ignore_errors=True)

    elapsed = round(time.time() - t0, 1)
    ok, vmsg = validate_outputs(task_dir)
    out = {
        "task_id": task_id, "task_type": task_type, "port": port, "rc": rc,
        "ok": ok, "validation": vmsg, "error": err, "elapsed_s": elapsed,
    }
    if ok:
        rep = json.loads((task_dir / "audit_report.json").read_text(encoding="utf-8"))
        rub = json.loads((task_dir / "tests" / "rubric.json").read_text(encoding="utf-8"))
        out["status"] = rep.get("status")
        out["hybrid_weights"] = rub.get("hybrid_weights")
        out["rubric_items"] = len(rub.get("items", []))
        out["files_modified"] = rep.get("files_modified", [])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--log-dir", type=Path, default=DEFAULT_LOG_DIR)
    ap.add_argument("--workers-per-gpu", type=int, default=8)
    ap.add_argument("--timeout", type=int, default=600)
    ap.add_argument("--limit", type=int, default=0, help="0 = all 400 tasks; >0 = balanced pilot")
    args = ap.parse_args()

    ports = wait_ports(PORTS)
    print(f"[start] Ready 27B ports: {ports} ({len(ports)} GPUs)", flush=True)
    system_prompt = PROMPT_PATH.read_text(encoding="utf-8")

    mcp_dirs = sorted([d for d in (args.root / "mcp").iterdir() if d.is_dir()])
    off_dirs = sorted([d for d in (args.root / "office").iterdir() if d.is_dir()])
    if args.limit > 0:
        n_mcp = (args.limit + 1) // 2
        n_off = args.limit - n_mcp
        tasks = [("mcp", d) for d in mcp_dirs[:n_mcp]] + [("office", d) for d in off_dirs[:n_off]]
    else:
        # Interleave mcp & office for balanced load
        tasks = []
        for i in range(max(len(mcp_dirs), len(off_dirs))):
            if i < len(mcp_dirs): tasks.append(("mcp", mcp_dirs[i]))
            if i < len(off_dirs): tasks.append(("office", off_dirs[i]))

    max_workers = len(ports) * args.workers_per_gpu
    print(f"[start] Auditing {len(tasks)} tasks with {max_workers} parallel workers across {len(ports)} GPUs...", flush=True)
    summary_path = args.log_dir / "audit_summary.jsonl"
    args.log_dir.mkdir(parents=True, exist_ok=True)

    done = 0; ok_cnt = 0; t_start = time.time()
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futs = {
            pool.submit(audit_one, tt, td, ports[i % len(ports)], system_prompt, args.log_dir, args.timeout): (tt, td)
            for i, (tt, td) in enumerate(tasks)
        }
        with summary_path.open("a", encoding="utf-8") as sf:
            for fut in as_completed(futs):
                res = fut.result()
                done += 1
                if res.get("ok"): ok_cnt += 1
                sf.write(json.dumps(res, ensure_ascii=False) + "\n")
                sf.flush()
                tid = res.get("task_id", "")
                print(f"[{done:3d}/{len(tasks)}] {tid:68s} ok={res.get('ok')} status={res.get('status')} rub={res.get('rubric_items')} hw={res.get('hybrid_weights')} ({res.get('elapsed_s')}s) {res.get('validation', '')}", flush=True)
    print(f"[DONE] {ok_cnt}/{len(tasks)} valid in {(time.time()-t_start)/60:.1f} min!", flush=True)


if __name__ == "__main__":
    main()
