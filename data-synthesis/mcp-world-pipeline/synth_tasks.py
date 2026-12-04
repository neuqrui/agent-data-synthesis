#!/usr/bin/env python3
"""Stage 2 (Agent-2: Task-Author Agent) + Stage 3 (Agent-3: Reference Solver Agent + Deterministic Verify + Export).

All three stages use real OpenCode Agents for maximum realism, cross-environment difficulty, and zero hand-holding:
  - Agent-2 inspects the validated company world (`/world_ro`), actual reference files, and exact Pool MCP signatures,
    authors natural (non-step-by-step!) cross-env tasks with hidden policies + deterministic `verify.py`, and self-tests
    every task via `pool_cli.py gate-check` before finishing.
  - Agent-3 solves each gated `harbor_task` inside an isolated sandbox (`/var/run/mcp_state` hidden outside `/work`),
    runs pure deterministic `verify.py`, audits anti-cheat compliance, and exports unified SFT trajectories.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
import random
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
OFFICE_PIPE = HERE.parent / "office-task-pipeline"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(OFFICE_PIPE))

from export_trajectories import export_directory  # noqa: E402
from infer import probe_endpoint_model, run_task, sampling_overrides  # noqa: E402
from llm_client import EndpointPool, chat_completion, extract_json_block, extract_python_block  # noqa: E402
from pipeline import MCP_SYNTH_IMAGE as MCP_IMAGE, docker_user_args, run_opencode  # noqa: E402
from verifier_precheck import precheck_tasks  # noqa: E402

ADAPTERS_DIR = HERE / "adapters"

TASK_AUTHOR_SYSTEM = (
    "You are an expert benchmark designer authoring high-difficulty, unambiguous, 100% deterministically verifiable "
    "cross-environment enterprise agent tasks. You inspect the read-only company world at `/world_ro`, compute any exact "
    "ground-truth values from databases and reference files with Python (never guess numbers!), and produce natural, "
    "NON-HAND-HOLDING task instructions (NO Step 1/2/3/4 checklists!). STRICT EFFICIENCY RULE: NEVER read source files under `/opt/mcp_pipe/` or `/opt/engines/`, and NEVER `read` raw `/world_ro/world_state.json` in full (use `/world_ro/world_digest.md` instead!), and NEVER spawn MCP servers or probe scripts. Run 1 short Python script on `/world_ro/reference_files/` to extract & compute exact verified ground-truth numbers, write the task & verify.py cleanly, and finish in <= 8 turns. Every task MUST pass "
    "`python3 /opt/mcp_pipe/env_registry/pool_cli.py gate-check /work/tasks/<task_id>` before you finish."
)




def _probe_reference_files(world_dir: Path) -> str:
    """Fast 3s container pre-scan of reference_files/ (Excel sheet names/headers + PDF headlines) for Agent-2."""
    ref_dir = world_dir / "reference_files"
    if not ref_dir.is_dir():
        return ""
    script = """
import warnings
warnings.filterwarnings("ignore")
from pathlib import Path
ref = Path("/ref")
lines = []
for p in sorted(ref.iterdir()):
    if not p.is_file(): continue
    ext = p.suffix.lower()
    lines.append(f"### File: {p.name} ({p.stat().st_size} bytes)")
    try:
        if ext in (".xlsx", ".xlsm"):
            import openpyxl
            wb = openpyxl.load_workbook(p, read_only=True, data_only=True)
            lines.append(f"Sheets ({len(wb.sheetnames)}): {wb.sheetnames[:15]}")
            for sname in wb.sheetnames[:3]:
                ws = wb[sname]
                sample = []
                for i, row in enumerate(ws.iter_rows(values_only=True)):
                    vals = [str(v)[:40] for v in row[:8] if v is not None]
                    if vals:
                        sample.append(f"r{i+1}: " + " | ".join(vals))
                    if len(sample) >= 6:
                        break
                lines.append(f"  Sheet `{sname}` preview:\n    " + "\n    ".join(sample))
            wb.close()
        elif ext == ".pdf":
            import pdfplumber
            with pdfplumber.open(p) as pdf:
                lines.append(f"PDF pages: {len(pdf.pages)}")
                for pi in range(min(2, len(pdf.pages))):
                    txt = (pdf.pages[pi].extract_text() or "").strip()
                    lines.append(f"  Page {pi+1} excerpt: " + txt[:600].replace("\n", " "))
        elif ext in (".csv", ".tsv", ".md", ".txt", ".json"):
            txt = p.read_text(encoding="utf-8", errors="replace")
            lines.append("  Head: " + txt[:600].replace("\n", " "))
    except Exception as exc:
        lines.append(f"  (probe error: {exc})")
print("\n".join(lines)[:5000])
"""
    proc = subprocess.run(
        [
            "docker", "run", "--rm", "--network", "none", *docker_user_args(), "-e", "LOGURU_LEVEL=CRITICAL", "--entrypoint", "python3",
            "-v", f"{ref_dir.resolve()}:/ref:ro",
            MCP_IMAGE, "-c", script,
        ],
        capture_output=True, text=True, timeout=60, check=False,
    )
    return proc.stdout.strip()


def _author_prompt(
    world_manifest: dict[str, Any],
    scenarios: list[dict[str, Any]],
    file_probe: str = "",
) -> str:
    wid = world_manifest["world_id"]
    cname = world_manifest.get("company_name", wid)
    return f"""Design and package **{len(scenarios)}** challenging cross-environment task(s) for company world **{cname}** (`{wid}`).

### Read-Only World Location: `/world_ro`
- `/world_ro/world_manifest.json` — declared Env & MCP Pool plugins
- `/world_ro/world_digest.md` — ground-truth digest of all populated environments
- `/world_ro/wiki_kb/`, `/world_ro/erp.sqlite`, `/world_ro/world_state.json`, `/world_ro/tau2_*.json`, `/world_ro/reference_files/` (whichever exist)

{('### Pre-Scanned Reference Files Index (use openpyxl read_only=True / pdfplumber for exact cells):\n' + file_probe + '\n\n') if file_probe else ''}### Target Scenario Brief(s):
```json
{json.dumps(scenarios, indent=2, ensure_ascii=False)}
```

### Mandatory Authoring Workflow (execute in `/work`)
1. **Inspect Exact MCP Tool Signatures & Storage Rules**:
   Run: `python3 /opt/mcp_pipe/env_registry/pool_cli.py tools /world_ro`
   (If a scenario uses `"mcp_mode": "api_fetch"`, also run `python3 /opt/mcp_pipe/env_registry/pool_cli.py tools /world_ro --saas-mode api_fetch`.)
   Also inspect `/world_ro/world_digest.md` and read any relevant files in `/world_ro/reference_files/` or `/world_ro/wiki_kb/` with Python so every ground-truth calculation is 100% verified.

2. **Package Each Task Under `/work/tasks/<task_id>/`** (where `<task_id>` is `{wid}__<slug>`):
   For each scenario, create a complete `harbor_task` directory:
   - Copy ALL environment state artifacts from `/world_ro/` into `/work/tasks/<task_id>/environment/` (excluding `build_world.py`, `world_digest.md`, `profile.json`, `files_summary.json`). Include `world_manifest.json`!
   - Generate `environment/mcp_config.json` via:
     `python3 /opt/mcp_pipe/env_registry/pool_cli.py build-mcp-config /work/tasks/<task_id>/environment/world_manifest.json --state-mount /var/run/mcp_state --saas-mode <native|api_fetch> --out /work/tasks/<task_id>/environment/mcp_config.json`
   - Optionally write & run a lightweight `environment/patch.py` ONLY if you need to add 2-5 extra task-specific trigger/distractor records (if you run it during gate-check, remember `gate-check` applies `patch.py` automatically, or bake it into the copied state files and remove `patch.py`).
   - Write `task.toml`:
     ```toml
     name = "<task_id>"
     verify_mode = "deterministic"
     mcp_mode = "<native_or_api_fetch>"
     world_id = "{wid}"
     docker_image = "office-mcp-synth:1"
     ```
   - Write `instruction.md` (**CRITICAL QUALITY & ANTI-HAND-HOLDING RULES**):
     - **NO `Steps 1 / 2 / 3 / 4` recipe lists!** Write 1-2 crisp paragraphs in the natural voice of an operations lead / finance controller / VP delegating real work.
     - **Hide rules in the environment!** Do NOT copy policy thresholds, formulas, or exception clauses verbatim into `instruction.md` when they already live in `wiki_kb/`, Gmail, Slack, SQLite, or `reference_files/`. Tell the agent to follow company policy (without spoiling exact numbers or which exact doc/table to read first!).
     - **High-Difficulty, Long-Horizon, Cross-App / Cross-Software Requirement**: Every task MUST be genuinely challenging and long-horizon — requiring multi-step discovery, hidden policy/exception lookup, cross-system reconciliation across **at least 2 to 4 distinct apps/environments/software** (e.g., `wiki_kb` + multiple SaaS apps + `sqlite_erp` / `tau2_*` / `reference_files`), numerical/logical filtering over distractors, and precise multi-system state mutations (typical expert trajectory: 8–18 tool calls).
     - **Unambiguous End-State Conventions**: Still clearly state any concrete naming/format conventions needed for deterministic grading (e.g., target Slack channel name, Jira project key, SQLite status keyword, or `./deliveries/report.json` keys if a file deliverable is requested), and if `mcp_mode == "api_fetch"`, tell the agent which SaaS services the company uses and to use `api_search` before `api_fetch`.
     - **NEVER leak internal database primary keys or record UUIDs** unless a real colleague would naturally mention them.
   - Write `tests/verify.py` (**100% Deterministic Programmatic Verifier — ZERO LLM Rubric**):
     - Accepts `--workspace` and `--env-dir` via `argparse`.
     - **ONLY checks fields that the connected MCP tools can actually read/mutate** (follow the exact `storage_notes` printed by `pool_cli.py tools` — especially Zapier `world_state[app]["actions"][action_key][i]["params"]` vs typed lists!).
   - **FILE GROUND-TRUTH CONSISTENCY (CRITICAL)**: Real `reference_files/` are READ-ONLY authoritative ground truth — NEVER assume two unmodified real files contradict each other! Always reconcile the **verified numbers actually extracted from `reference_files/`** against the company's **internal stale/discrepant figures** in `wiki_kb`, `erp.sqlite`, `slack`, `gmail`, or `google_sheets` (and check both the exact extracted number and exact computed variance/ratio!).
   - **NEGATIVE CHECK BASELINE**: For negative checks (e.g. distractor rows in `audit_log` or `invoices`), verify that NO *new* rows or modifications occurred compared to the initial seeded count (do NOT assert `count == 0` if a seeded record already exists in `world_digest.md`!).
   - **ID REACHABILITY RULE (CRITICAL)**: If a target resource belongs to a service with no list/search endpoint in the enabled tools (e.g., `google_sheets` without `google_drive` requires `spreadsheet_id`), make sure that ID is either written inside a discoverable `wiki_kb` doc / Slack / Gmail / SQLite record, OR stated naturally in `instruction.md` (like a colleague sharing a sheet ID).
   - **WRITABLE-TOOL PROOF (CRITICAL — ZERO IMPOSSIBLE CHECKS)**: Every single positive check MUST verify either (a) a field that one of the listed MCP tools can ACTUALLY mutate (e.g., NEVER assert `intercom.conversation.state == 'closed'` if no close-conversation tool exists in the listed tools!), or (b) a file in `./deliveries/` written via harness tools.
   - **NO HIDDEN MAGIC STRINGS (CRITICAL)**: NEVER assert an invented literal code/tag/slug (such as `'SOURCE_PRIORITY_RESOLUTION'` or `'RECONCILED_OK'`) in `verify.py` unless that EXACT string appears verbatim in `instruction.md` or an active `wiki_kb` doc. For free-text `audit_log` / Slack / Gmail / ticket notes, assert case-insensitive semantic keywords + exact computed numbers (e.g., `'psnd'` AND `'3058.3'` AND any of `('ons', 'psa1', 'bulletin', 'appendix')`).
   - **SQLITE `fetchone()` SAFETY**: Always assign `row = cur.fetchone()` ONCE before inspecting it — NEVER write `dict(cur.fetchone()) if cur.fetchone() else {{}}` (calling `fetchone()` twice consumes the row and silently fails!). Also ensure every negative/untouched check ALREADY PASSES on the untouched initial state.
   - **GOOGLE SHEETS `cells` SCHEMA**: In `google_sheets`, `row['cells']` is keyed by `worksheet['headers']` names (e.g. `c.get('Metric')`, `c.get('Value')`), NEVER column letters `'A'/'B'`. Always read/write header-named keys!
   - **SUBSTANCE & NUMERIC PRECISION**: Never write vacuous checks like `len(replies) >= 1` alone — verify that replies/messages/rows contain the key computed values/entities/decisions (case-insensitive substring match), verify ALL SOP-mandated downstream writes (e.g., Xero/ERP/Sheets/deliveries), and for computed numeric metrics from `reference_files/` check within `±0.1%` relative tolerance!
     - Includes **4 to 7 checks**: BOTH **positive checks** (exact mutated records/amounts/statuses across all involved environments, allowing natural phrasing variance on free-text summaries via case-insensitive keyword checks) AND **negative/precision checks** (distractor/ineligible records strictly untouched + zero duplicate writes!).
     - Prints ONE final JSON line to stdout:
       `{{"all_passed": bool, "passed_count": int, "total_count": int, "partial_credit": float, "checks": [{{"name": str, "passed": bool, "detail": str}}]}}`

3. **Run Fail-Fast Gate on EVERY Task (MANDATORY)**:
   Run: `python3 /opt/mcp_pipe/env_registry/pool_cli.py gate-check /work/tasks/<task_id>`
   - MUST exit 0 and print `GATE_CHECK_OK` (confirming all plugins pass validation AND `verify.py` returns `all_passed: false` on the unsolved initial state).
   - If `environment/patch.py` was used and applied cleanly by `gate-check`, delete `environment/patch.py` after `gate-check` succeeds so the mutated initial state is baked cleanly into `environment/`.
   - Fix any errors until EVERY task passes `gate-check`!
"""




def sample_unused_seeds(world_dir: Path, out_root: Path, count: int, rng: random.Random, *, only_file_analysis: bool = False) -> list[dict[str, Any]]:
    """Randomly sample `count` unused seeds from world_dir/scenario_seeds.json (without replacement)."""
    seeds_path = world_dir / "scenario_seeds.json"
    if seeds_path.is_file():
        all_seeds = json.loads(seeds_path.read_text(encoding="utf-8")).get("seeds") or []
    else:
        profile = json.loads((world_dir / "profile.json").read_text(encoding="utf-8"))
        all_seeds = list(profile.get("task_scenarios") or [])

    used_path = out_root / "used_seeds.json"
    used_map: dict[str, list[str]] = json.loads(used_path.read_text(encoding="utf-8")) if used_path.is_file() else {}
    wid = world_dir.name
    used_ids = set(used_map.get(wid, []))

    available = [s for s in all_seeds if (s.get("seed_id") or s.get("slug")) not in used_ids]
    if only_file_analysis:
        available = [s for s in available if s.get("requires_file_analysis") is True or "reference_files" in (s.get("target_environments") or [])]
    if not available:
        return []
    k = min(count, len(available))
    chosen = rng.sample(available, k)
    used_map[wid] = sorted(used_ids | {str(s.get("seed_id") or s.get("slug")) for s in chosen})
    used_path.parent.mkdir(parents=True, exist_ok=True)
    used_path.write_text(json.dumps(used_map, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return chosen




def _pool_cli_json(world_dir: Path, subcmd: list[str]) -> dict[str, Any]:
    proc = subprocess.run(
        [
            "docker", "run", "--rm", "--network", "none", *docker_user_args(), "-e", "LOGURU_LEVEL=CRITICAL", "--entrypoint", "python3",
            "-v", f"{world_dir.resolve()}:/world_ro:ro",
            "-v", f"{HERE.resolve()}:/opt/mcp_pipe:ro",
            "-v", f"{ADAPTERS_DIR.resolve()}:/opt/mcp_adapters:ro",
            MCP_IMAGE,
            "/opt/mcp_pipe/env_registry/pool_cli.py",
            *subcmd,
        ],
        capture_output=True, text=True, timeout=60, check=True,
    )
    return json.loads(proc.stdout.strip())


def _package_fast_task(
    *,
    task_dir: Path,
    task_id: str,
    world_dir: Path,
    manifest: dict[str, Any],
    spec: dict[str, Any],
) -> None:
    if task_dir.exists():
        shutil.rmtree(task_dir)
    env_dir = task_dir / "environment"
    tests_dir = task_dir / "tests"
    env_dir.mkdir(parents=True)
    tests_dir.mkdir(parents=True)

    # Copy all environment state artifacts (plugin-agnostic!)
    skip_names = {"build_world.py", "world_digest.md", "world_index.md", "profile.json", "files_summary.json", "scenario_seeds.json", "opencode.json"}
    for item in world_dir.iterdir():
        if item.name in skip_names:
            continue
        dst = env_dir / item.name
        if item.is_dir():
            if item.name == "reference_files":
                def _link_or_copy(src_p: str, dst_p: str) -> str:
                    try:
                        os.link(src_p, dst_p)
                        return dst_p
                    except OSError:
                        return shutil.copy2(src_p, dst_p)
                shutil.copytree(item, dst, copy_function=_link_or_copy)
            else:
                shutil.copytree(item, dst)
        elif item.is_file():
            shutil.copy2(item, dst)

    mcp_mode = spec.get("mcp_mode", "native")
    # Build mcp_config.json via pool_cli
    subprocess.run(
        [
            "docker", "run", "--rm", "--network", "none", *docker_user_args(), "-e", "LOGURU_LEVEL=CRITICAL", "--entrypoint", "python3",
            "-v", f"{env_dir.resolve()}:/env",
            "-v", f"{HERE.resolve()}:/opt/mcp_pipe:ro",
            "-v", f"{ADAPTERS_DIR.resolve()}:/opt/mcp_adapters:ro",
            MCP_IMAGE,
            "/opt/mcp_pipe/env_registry/pool_cli.py",
            "build-mcp-config",
            "/env/world_manifest.json",
            "--state-mount", "/var/run/mcp_state",
            "--saas-mode", mcp_mode,
            "--out", "/env/mcp_config.json",
        ],
        capture_output=True, text=True, timeout=60, check=True,
    )

    patch_code = (spec.get("patch_py") or "").strip()
    if patch_code:
        (env_dir / "patch.py").write_text(patch_code + "\n", encoding="utf-8")

    (task_dir / "instruction.md").write_text(spec["instruction_md"].strip() + "\n", encoding="utf-8")
    (tests_dir / "verify.py").write_text(spec["verify_py"].strip() + "\n", encoding="utf-8")
    task_toml = (
        f"name = {json.dumps(task_id)}\n"
        f'verify_mode = "deterministic"\n'
        f"mcp_mode = {json.dumps(mcp_mode)}\n"
        f"world_id = {json.dumps(manifest['world_id'])}\n"
        f'docker_image = "{MCP_IMAGE}"\n'
    )
    (task_dir / "task.toml").write_text(task_toml, encoding="utf-8")




def extract_file_ground_truth(
    world_dir: Path,
    scenarios: list[dict[str, Any]],
    pool: EndpointPool,
    *,
    model: str,
    api_key: str | None,
    reasoning_effort: str | None = "none",
) -> str:
    """Fast 1-call Python Ground-Truth Extractor over /world_ro/reference_files/ (100% computed, never guessed!)."""
    ref_dir = world_dir / "reference_files"
    if not ref_dir.is_dir():
        return ""
    file_probe = _probe_reference_files(world_dir)
    if not file_probe:
        return ""

    sys_prompt = (
        "You are a quantitative data engineer. Write ONE short Python 3.11 script (<= 65 lines) in a ```python ... ``` block "
        "that reads the real files in `/ref` (using `openpyxl` with `read_only=True, data_only=True`, `pdfplumber`, `csv`, or `json`) "
        "and prints a concise JSON object of exact verified numbers, row/cell coordinates, dates, and text facts needed to author "
        "deterministic verification checks for the scenario(s) below. Suppress openpyxl warnings."
    )
    user_prompt = f"""### Pre-Scanned Reference Files in `/ref`:
{file_probe}

### Target HARD Multi-File Scenario(s):
```json
{json.dumps(scenarios, indent=2, ensure_ascii=False)}
```

Write a fast Python script (runs in < 15s) that searches `/ref` files and prints a compact JSON dict (<= 3500 chars) of exact ground-truth numbers, headers, and PDF quotes relevant to these scenario(s).
"""
    extra = None
    if reasoning_effort == "none":
        extra = {"chat_template_kwargs": {"enable_thinking": False}}
    elif reasoning_effort:
        extra = {"chat_template_kwargs": {"enable_thinking": True, "reasoning_effort": reasoning_effort}}

    messages = [{"role": "system", "content": sys_prompt}, {"role": "user", "content": user_prompt}]
    for attempt in range(3):
        ep = pool.acquire()
        try:
            reply = chat_completion(
                base_url=ep, model=model, messages=messages, api_key=api_key,
                temperature=0.2, max_tokens=4096, timeout=480, extra_body=extra, limiter=pool.limiter,
            )
        finally:
            pool.release(ep)
        code = extract_python_block(reply)
        proc = subprocess.run(
            [
                "docker", "run", "--rm", "--network", "none", *docker_user_args(), "-e", "LOGURU_LEVEL=CRITICAL", "--entrypoint", "python3",
                "-v", f"{ref_dir.resolve()}:/ref:ro",
                MCP_IMAGE, "-c", code,
            ],
            capture_output=True, text=True, timeout=90, check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            out = proc.stdout.strip()[:4500]
            print(f"[file-gt] extracted {len(out)} chars of exact file facts from {world_dir.name}/reference_files/", flush=True)
            return out
        err = (proc.stderr or proc.stdout)[-800:]
        print(f"[file-gt-retry] attempt {attempt+1} failed: {err[-220:]}", flush=True)
        messages.append({"role": "assistant", "content": f"```python\n{code}\n```"})
        messages.append({"role": "user", "content": f"Script failed with:\n```\n{err}\n```\nFix and return ONLY the corrected ```python ... ``` script."})
    return file_probe


def _strip_code_fence(txt: str) -> str:
    s = txt.strip()
    m = re.match(r"^```(?:python|py|markdown|md)?\s*\n(.*?)\n```\s*$", s, re.DOTALL)
    if m:
        return m.group(1).strip()
    return s


def _parse_delimited_task_spec(reply: str, fallback_slug: str, fallback_mode: str) -> dict[str, Any]:
    """Parse <meta>/<instruction_md>/<patch_py>/<verify_py> blocks (zero JSON escaping for Python code!), falling back to JSON."""
    from llm_client import strip_thinking
    cleaned = strip_thinking(reply)
    m_inst = re.search(r"<instruction_md>(.*?)</instruction_md>", cleaned, re.DOTALL)
    m_ver = re.search(r"<verify_py>(.*?)</verify_py>", cleaned, re.DOTALL)
    if m_inst and m_ver:
        meta: dict[str, Any] = {}
        m_meta = re.search(r"<meta>(.*?)</meta>", cleaned, re.DOTALL)
        if m_meta:
            try:
                meta = extract_json_block(m_meta.group(1))
            except Exception:
                meta = {}
        m_patch = re.search(r"<patch_py>(.*?)</patch_py>", cleaned, re.DOTALL)
        slug_raw = str(meta.get("slug") or fallback_slug)
        slug = re.sub(r"[^a-z0-9_]+", "_", slug_raw.lower()).strip("_") or fallback_slug
        mode = str(meta.get("mcp_mode") or fallback_mode)
        if mode not in ("native", "api_fetch"):
            mode = fallback_mode
        return {
            "slug": slug,
            "mcp_mode": mode,
            "instruction_md": _strip_code_fence(m_inst.group(1)),
            "patch_py": _strip_code_fence(m_patch.group(1)) if m_patch else "",
            "verify_py": _strip_code_fence(m_ver.group(1)),
        }
    # Fallback to JSON block if model emitted legacy JSON
    parsed = extract_json_block(cleaned)
    if isinstance(parsed, dict) and "tasks" in parsed and isinstance(parsed["tasks"], list) and parsed["tasks"]:
        return parsed["tasks"][0]
    if isinstance(parsed, list) and parsed:
        return parsed[0]
    if isinstance(parsed, dict):
        return parsed
    raise ValueError(f"Could not parse <instruction_md>/<verify_py> or JSON from reply: {cleaned[:400]}")


def author_tasks_for_world_fast(
    *,
    world_dir: Path,
    scenarios: list[dict[str, Any]],
    pool: EndpointPool,
    model: str,
    api_key: str | None,
    out_root: Path,
    reasoning_effort: str | None = "none",
    max_repair: int = 2,
    file_ground_truth: str = "",
) -> list[Path]:
    """Fast high-quality direct-API Task Author (1 call + 0.5s pool_cli gate-check + up to 2 surgical repairs)."""
    manifest = json.loads((world_dir / "world_manifest.json").read_text(encoding="utf-8"))
    wid = manifest["world_id"]
    digest = (world_dir / "world_digest.md").read_text(encoding="utf-8")

    modes_needed = sorted({s.get("mcp_mode", "native") for s in scenarios})
    tool_blocks = []
    storage_notes_all: list[str] = []
    for m in modes_needed:
        info = _pool_cli_json(world_dir, ["tools", "/world_ro", "--saas-mode", m])
        sigs = info.get("tool_signatures") or {}
        tool_blocks.append(f"#### Mode `{m}`:\n" + "\n".join(f"- `{pid}`: {v}" for pid, v in sigs.items()))
        for n in info.get("storage_notes") or []:
            if n not in storage_notes_all:
                storage_notes_all.append(n)

    sys_prompt = (
        "You are an expert enterprise AI benchmark author designing genuinely challenging, long-horizon, "
        "non-hand-holding cross-environment tasks with 100% deterministic Python verifiers (NO LLM rubrics). "
        "Output ONLY the exact 4 XML-delimited blocks: <meta>, <instruction_md>, <patch_py>, <verify_py> "
        "(put raw unescaped Python inside <patch_py> and <verify_py> — NEVER wrap Python inside JSON strings!)."
    )
    user_prompt = f"""Author **{len(scenarios)}** challenging cross-environment task(s) for company **{manifest.get('company_name', wid)}** (`{wid}`).

### Ground-Truth World Digest:
{digest}

### Exact Available MCP Tool Signatures:
{chr(10).join(tool_blocks)}

### Exact State Storage Rules for `verify.py`:
{chr(10).join(storage_notes_all)}

{('### Exact Python-Computed Ground-Truth Facts from `reference_files/` (100% verified — use these exact numbers in `verify.py` with ±0.1% tolerance!):\n```\n' + file_ground_truth + '\n```\n\n') if file_ground_truth else ''}### Scenario Seed(s) to Realize:
```json
{json.dumps(scenarios, indent=2, ensure_ascii=False)}
```

### Strict Quality & Anti-Hand-Holding Rules:
1. **NO `Steps 1 / 2 / 3 / 4` recipe lists in `instruction_md`!** Write 1-2 natural paragraphs from an operations/finance/CS manager delegating real work.
2. **Hide rules in the environment!** Do NOT copy policy thresholds, return windows, or formulas into `instruction_md` when they already live in `wiki_kb/`, Gmail, Slack, or SQLite — tell the agent to follow current company policy (forcing it to ignore deprecated policy docs!).
3. **High-Difficulty, Long-Horizon, Cross-App / Cross-Software**: Honor the seed's `target_environments` and `target_files` (if non-empty) so each task exercises a distinct subset of the company's environments and documents! Require discovering & cross-linking information across **>= 2-3 distinct environments** (`wiki_kb` + SaaS apps + `sqlite_erp` / `tau2_*` / `reference_files`), filtering distractors, and making precise multi-system mutations. Still specify concrete unambiguous naming conventions (e.g., exact Slack channel name, SQLite status string, or Xero/Airtable reference) so any expert reaches the exact verifiable end state. If `mcp_mode == "api_fetch"`, mention which SaaS services are used and to call `api_search` before `api_fetch`.
4. **Optional `patch_py`**: If the seed needs fresh trigger/distractor records, write clean Python modifying `/task/environment/world_state.json` and/or `/task/environment/erp.sqlite` (note: `gate-check` runs `patch.py` with `Path(__file__).parent` pointing to the task's `environment/` dir! Always locate files via `Path(__file__).resolve().parent`). Leave `""` if base world is already sufficient.
5. **100% Deterministic `verify.py`**:
   - Accepts `--workspace` and `--env-dir` via `argparse`.
   - ONLY checks fields that the listed MCP tool signatures can ACTUALLY mutate (follow the exact storage notes above, including Zapier `world_state[app]["actions"][action_key][i]["params"]`!).
   - **FILE GROUND-TRUTH CONSISTENCY (CRITICAL)**: Real `reference_files/` are READ-ONLY authoritative ground truth — NEVER assume two unmodified real files contradict each other! Always reconcile the **verified numbers actually extracted from `reference_files/`** against the company's **internal stale/discrepant figures** in `wiki_kb`, `erp.sqlite`, `slack`, `gmail`, or `google_sheets` (and check both the exact extracted number and exact computed variance/ratio!).
   - **NEGATIVE CHECK BASELINE**: For negative checks (e.g. distractor rows in `audit_log` or `invoices`), verify that NO *new* rows or modifications occurred compared to the initial seeded count (do NOT assert `count == 0` if a seeded record already exists in `world_digest.md`!).
   - **ID REACHABILITY RULE (CRITICAL)**: If a target resource belongs to a service with no list/search endpoint in the enabled tools (e.g., `google_sheets` without `google_drive` requires `spreadsheet_id`), make sure that ID is either written inside a discoverable `wiki_kb` doc / Slack / Gmail / SQLite record, OR stated naturally in `instruction.md` (like a colleague sharing a sheet ID).
   - **WRITABLE-TOOL PROOF (CRITICAL — ZERO IMPOSSIBLE CHECKS)**: Every single positive check MUST verify either (a) a field that one of the listed MCP tools can ACTUALLY mutate (e.g., NEVER assert `intercom.conversation.state == 'closed'` if no close-conversation tool exists in the listed tools!), or (b) a file in `./deliveries/` written via harness tools.
   - **SUBSTANCE & NUMERIC PRECISION**: Never write vacuous checks like `len(replies) >= 1` alone — verify that replies/messages/rows contain the key computed values/entities/decisions (case-insensitive substring match), verify ALL SOP-mandated downstream writes (e.g., Xero/ERP/Sheets/deliveries), and for computed numeric metrics from `reference_files/` check within `±0.1%` relative tolerance!
   - Includes **4-6 checks**: BOTH positive field checks across all mutated systems AND negative/precision checks (distractor/ineligible records untouched + no duplicates).
   - Prints ONE final JSON line: `{{"all_passed": bool, "passed_count": int, "total_count": int, "partial_credit": float, "checks": [{{"name": str, "passed": bool, "detail": str}}]}}`.
   - MUST return `all_passed: false` on the unsolved initial state!

### Required Output Format (EXACTLY these 4 XML-delimited blocks — raw Python inside `<patch_py>` and `<verify_py>`, NO JSON string escaping!):
<meta>
{{"slug": "short_snake_case_slug", "mcp_mode": "native"}}
</meta>
<instruction_md>
1-2 natural paragraphs from an operations/finance/CS manager delegating the work (NO Steps 1/2/3 list!).
</instruction_md>
<patch_py>
# Optional Python script modifying Path(__file__).resolve().parent / "world_state.json" or "erp.sqlite"
# Leave completely empty between tags if no patch is needed.
</patch_py>
<verify_py>
#!/usr/bin/env python3
import argparse, json
# ... complete runnable Python 3.11 deterministic verifier ...
</verify_py>
"""

    extra = None
    if reasoning_effort == "none":
        extra = {"chat_template_kwargs": {"enable_thinking": False}}
    elif reasoning_effort:
        extra = {"chat_template_kwargs": {"enable_thinking": True, "reasoning_effort": reasoning_effort}}

    ep = pool.acquire()
    try:
        reply = chat_completion(
            base_url=ep,
            model=model,
            messages=[{"role": "system", "content": sys_prompt}, {"role": "user", "content": user_prompt}],
            api_key=api_key,
            temperature=0.35,
            max_tokens=16384,
            timeout=600,
            extra_body=extra,
            limiter=pool.limiter,
        )
    finally:
        pool.release(ep)

    fb_slug = str(scenarios[0].get("slug") or "task_1") if scenarios else "task_1"
    fb_mode = str(scenarios[0].get("mcp_mode") or "native") if scenarios else "native"
    spec = _parse_delimited_task_spec(reply, fb_slug, fb_mode)
    out_tasks_dir = out_root / "tasks"
    out_tasks_dir.mkdir(parents=True, exist_ok=True)
    ready: list[Path] = []

    slug = re.sub(r"[^a-z0-9_]+", "_", str(spec.get("slug") or fb_slug).lower()).strip("_")[:100] or "task"
    task_id = f"{wid}__{slug}"
    task_dir = out_tasks_dir / task_id
    cur_spec = dict(spec)
    for attempt in range(max_repair + 1):
        _package_fast_task(task_dir=task_dir, task_id=task_id, world_dir=world_dir, manifest=manifest, spec=cur_spec)
        proc = subprocess.run(
            [
                "docker", "run", "--rm", "--network", "none", *docker_user_args(), "-e", "LOGURU_LEVEL=CRITICAL", "--entrypoint", "python3",
                "-v", f"{task_dir.resolve()}:/task",
                "-v", f"{HERE.resolve()}:/opt/mcp_pipe:ro",
                "-v", f"{ADAPTERS_DIR.resolve()}:/opt/mcp_adapters:ro",
                MCP_IMAGE,
                "/opt/mcp_pipe/env_registry/pool_cli.py",
                "gate-check",
                "/task",
            ],
            capture_output=True, text=True, timeout=120, check=False,
        )
        if proc.returncode == 0 and "GATE_CHECK_OK" in proc.stdout:
            pf = task_dir / "environment" / "patch.py"
            if pf.is_file():
                pf.unlink()
            print(f"[gate-ok] {task_id} (fast attempt {attempt+1}): {proc.stdout.strip()[:180]}", flush=True)
            ready.append(task_dir)
            break
        err = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()[-2500:]
        print(f"[gate-fail] {task_id} (fast attempt {attempt+1}): {err[-300:]}", flush=True)
        if attempt >= max_repair:
            shutil.rmtree(task_dir, ignore_errors=True)
            break
        ep = pool.acquire()
        try:
            rep = chat_completion(
                base_url=ep,
                model=model,
                messages=[
                    {"role": "system", "content": sys_prompt},
                    {
                        "role": "user",
                        "content": (
                            f"Task `{task_id}` failed gate-check with:\n```\n{err}\n```\n\n"
                            f"Current `<meta>`:\n{json.dumps({'slug': cur_spec.get('slug'), 'mcp_mode': cur_spec.get('mcp_mode')})}\n\n"
                            f"Current `<instruction_md>`:\n{cur_spec.get('instruction_md', '')}\n\n"
                            f"Current `<patch_py>`:\n```python\n{cur_spec.get('patch_py', '')}\n```\n\n"
                            f"Current `<verify_py>`:\n```python\n{cur_spec.get('verify_py', '')}\n```\n\n"
                            "Fix the exact error(s) and return ALL 4 XML-delimited blocks: `<meta>`, `<instruction_md>`, `<patch_py>`, `<verify_py>`."
                        ),
                    },
                ],
                api_key=api_key,
                temperature=0.2,
                max_tokens=16384,
                timeout=600,
                extra_body=extra,
                limiter=pool.limiter,
            )
        finally:
            pool.release(ep)
        cur_spec = _parse_delimited_task_spec(rep, slug, cur_spec.get("mcp_mode", fb_mode))
    return ready


def author_tasks_for_world_agent(
    *,
    world_dir: Path,
    scenarios: list[dict[str, Any]],
    pool: EndpointPool,
    model: str,
    out_root: Path,
    timeout: int = 600,
    reasoning_effort: str | None = "medium",
    max_tokens: int | None = 16384,
    temperature: float | None = 0.5,
    offline: bool = True,
) -> list[Path]:
    manifest = json.loads((world_dir / "world_manifest.json").read_text(encoding="utf-8"))
    wid = manifest["world_id"]

    author_work = out_root / "_author_runs" / wid / "workspace"
    stage_dir = out_root / "_author_runs" / wid / "stage"
    if author_work.exists():
        shutil.rmtree(author_work)
    if stage_dir.exists():
        shutil.rmtree(stage_dir)
    (author_work / "tasks").mkdir(parents=True, exist_ok=True)
    stage_dir.mkdir(parents=True, exist_ok=True)

    ep = pool.acquire()
    try:
        detected_model, context_len = probe_endpoint_model(ep, model)
        overrides = sampling_overrides(
            max_tokens=max_tokens,
            temperature=temperature,
            enable_thinking=True,
            reasoning_effort=reasoning_effort,
            context_len=context_len,
        )
        file_probe = _probe_reference_files(world_dir)
        prompt = _author_prompt(manifest, scenarios, file_probe=file_probe)
        extra_mounts = (
            "-v", f"{world_dir.resolve()}:/world_ro:ro",
            "-v", f"{HERE.resolve()}:/opt/mcp_pipe:ro",
            "-v", f"{ADAPTERS_DIR.resolve()}:/opt/mcp_adapters:ro",
        )
        run_opencode(
            stage_dir,
            prompt,
            detected_model,
            timeout,
            stage_dir / "logs",
            base_url=ep,
            workspace=author_work,
            extra_mounts=extra_mounts,
            system_prompt=TASK_AUTHOR_SYSTEM,
            stage_name="task_author",
            model_overrides=overrides or None,
            offline=offline,
            image=MCP_IMAGE,
        )
    except Exception as exc:
        print(f"[fail] Task-Author Agent for {wid}: {exc}", flush=True)
        return []
    finally:
        pool.release(ep)

    # Independently re-verify every authored task via pool_cli.py gate-check and copy passing tasks to out_root/tasks
    out_tasks_dir = out_root / "tasks"
    out_tasks_dir.mkdir(parents=True, exist_ok=True)
    ready: list[Path] = []
    for cand in sorted((author_work / "tasks").iterdir()):
        if not cand.is_dir() or not (cand / "task.toml").is_file():
            continue
        dst = out_tasks_dir / cand.name
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(cand, dst)
        proc = subprocess.run(
            [
                "docker", "run", "--rm", "--network", "none", *docker_user_args(), "-e", "LOGURU_LEVEL=CRITICAL", "--entrypoint", "python3",
                "-v", f"{dst.resolve()}:/task",
                "-v", f"{HERE.resolve()}:/opt/mcp_pipe:ro",
                "-v", f"{ADAPTERS_DIR.resolve()}:/opt/mcp_adapters:ro",
                MCP_IMAGE,
                "/opt/mcp_pipe/env_registry/pool_cli.py",
                "gate-check",
                "/task",
            ],
            capture_output=True, text=True, timeout=120, check=False,
        )
        if proc.returncode == 0 and "GATE_CHECK_OK" in proc.stdout:
            patch_f = dst / "environment" / "patch.py"
            if patch_f.is_file():
                patch_f.unlink()
            print(f"[gate-ok] {dst.name}: {proc.stdout.strip()[:180]}", flush=True)
            ready.append(dst)
        else:
            print(f"[gate-fail] {dst.name}: {(proc.stderr or proc.stdout)[-400:]}", flush=True)
            shutil.rmtree(dst, ignore_errors=True)
    return ready


def solve_and_verify_task(
    task_dir: Path,
    rollouts_dir: Path,
    pool: EndpointPool,
    *,
    model: str,
    timeout: int,
    reasoning_effort: str | None,
    max_tokens: int | None,
    temperature: float | None,
    offline: bool,
) -> dict[str, Any]:
    ep = pool.acquire()
    try:
        detected_model, context_len = probe_endpoint_model(ep, model)
        overrides = sampling_overrides(
            max_tokens=max_tokens,
            temperature=temperature,
            enable_thinking=True,
            reasoning_effort=reasoning_effort,
            context_len=context_len,
        )
        ns = argparse.Namespace(
            output=rollouts_dir,
            model=detected_model,
            base_url=ep,
            max_tokens=max_tokens,
            temperature=temperature,
            harness="opencode",
            enable_thinking=True,
            disable_thinking=False,
            reasoning_effort=reasoning_effort,
            verify=True,
            timeout=timeout,
            offline=offline,
            force=True,
        )
        return run_task(task_dir, ns, overrides)
    finally:
        pool.release(ep)


def audit_exported_trajectories(export_dir: Path) -> dict[str, Any]:
    """Attach anti-cheat + cross-env quality audit summary over trajectories.jsonl."""
    traj_path = export_dir / "trajectories.jsonl"
    if not traj_path.is_file():
        return {}
    total = 0
    passed = 0
    clean_passed = 0
    cheated = 0
    for line in traj_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        total += 1
        is_cheat = False
        for m in row.get("messages") or []:
            if m.get("role") == "assistant":
                for tc in m.get("tool_calls") or []:
                    arg = str(tc.get("function", {}).get("arguments", ""))
                    if any(k in arg for k in ("world_state.json", "erp.sqlite", "tau2_retail.json", "tau2_airline.json", "mcp_state")):
                        is_cheat = True
        if is_cheat:
            cheated += 1
        if row.get("all_passed") is True:
            passed += 1
            if not is_cheat:
                clean_passed += 1
    return {"total": total, "passed": passed, "clean_passed": clean_passed, "cheated": cheated}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worlds-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--endpoints", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--world-ids", default="")
    parser.add_argument("--max-scenarios-per-world", type=int, default=40)
    parser.add_argument("--author-batch-size", type=int, default=2, help="Standard scenarios per Stage-2 LLM call (HARD file-analysis always runs 1 per call)")
    parser.add_argument("--rng-seed", type=int, default=42)
    parser.add_argument("--author-mode", choices=("auto", "fast", "agent"), default="auto")
    parser.add_argument("--only-file-analysis", action="store_true", help="Sample only requires_file_analysis=true (HARD) seeds")
    parser.add_argument("--api-key-env", default="")
    parser.add_argument("--rpm-limit", type=float, default=0.0)
    parser.add_argument("--workers", type=int, default=12)
    parser.add_argument("--author-timeout", type=int, default=600)
    parser.add_argument("--timeout", type=int, default=600)
    parser.add_argument("--author-reasoning-effort", default="none")
    parser.add_argument("--reasoning-effort", default="low")
    parser.add_argument("--max-tokens", type=int, default=16384)
    parser.add_argument("--temperature", type=float, default=0.6)
    parser.add_argument("--offline", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--skip-solve", action="store_true")
    parser.add_argument("--precheck-review-endpoints", default="",
                        help="local 27B URLs for one-call review of suspicious freshly synthesized verifiers")
    parser.add_argument("--resume", action="store_true", help="Reuse existing packaged tasks in --out/tasks and skip already-completed rollouts")
    parser.add_argument("--export-every", type=int, default=25, help="Flush incremental export/ every N completed rollouts")
    args = parser.parse_args()

    wanted = {w.strip() for w in args.world_ids.split(",") if w.strip()}
    world_dirs = sorted(
        d for d in args.worlds_dir.iterdir()
        if d.is_dir() and (d / "world_manifest.json").is_file() and (d / "world_digest.md").is_file() and (d / "scenario_seeds.json").is_file() and (not wanted or d.name in wanted)
    )
    if not world_dirs:
        raise SystemExit(f"No validated worlds in {args.worlds_dir}")

    endpoints = [e.strip() for e in args.endpoints.split(",") if e.strip()]
    api_key = os.environ.get(args.api_key_env) if args.api_key_env else None
    pool = EndpointPool(endpoints, rpm_limit=args.rpm_limit)
    args.out.mkdir(parents=True, exist_ok=True)
    tasks_dir = args.out / "tasks"
    tasks_dir.mkdir(parents=True, exist_ok=True)
    rollouts_dir = args.out / "rollouts"
    rollouts_dir.mkdir(parents=True, exist_ok=True)
    export_dir = args.out / "export"

    t0 = time.monotonic()

    # Load already-packaged tasks if --resume
    existing_tasks_by_world: dict[str, list[Path]] = {}
    if args.resume:
        for td in sorted(tasks_dir.iterdir()):
            if td.is_dir() and (td / "instruction.md").is_file() and (td / "tests" / "verify.py").is_file():
                wid = td.name.split("__", 1)[0]
                existing_tasks_by_world.setdefault(wid, []).append(td)

    # Stage 2: Chunked Parallel Task Authoring (2 std scenarios/call, 1 hard scenario/call)
    all_ready_tasks: list[Path] = []
    for tds in existing_tasks_by_world.values():
        all_ready_tasks.extend(tds)
    if all_ready_tasks:
        print(f"[resume] Loaded {len(all_ready_tasks)} already-authored task(s) from {tasks_dir}", flush=True)

    author_jobs: list[tuple[str, Any]] = []
    rng = random.Random(args.rng_seed)
    for wd in world_dirs:
        already_n = len(existing_tasks_by_world.get(wd.name, []))
        need_n = max(0, args.max_scenarios_per_world - already_n)
        if need_n <= 0:
            continue
        scenarios = sample_unused_seeds(wd, args.out, need_n, rng, only_file_analysis=args.only_file_analysis)
        if not scenarios:
            continue
        if args.author_mode == "auto":
            file_scs = [sc for sc in scenarios if sc.get("requires_file_analysis") is True or "reference_files" in (sc.get("target_environments") or [])]
            fast_scs = [sc for sc in scenarios if sc not in file_scs]
        elif args.author_mode == "fast":
            file_scs, fast_scs = [], scenarios
        else:
            file_scs, fast_scs = scenarios, []

        # Chunk standard tasks into small batches (default 2) so JSON never truncates and all workers stay busy
        bsz = max(1, args.author_batch_size)
        for i in range(0, len(fast_scs), bsz):
            chunk = fast_scs[i : i + bsz]
            author_jobs.append((
                f"{wd.name}:std[{i}:{i+len(chunk)}]",
                lambda wdir=wd, scs=chunk: author_tasks_for_world_fast(
                    world_dir=wdir,
                    scenarios=scs,
                    pool=pool,
                    model=args.model,
                    api_key=api_key,
                    out_root=args.out,
                    reasoning_effort=(args.author_reasoning_effort or None),
                ),
            ))

        # Run each HARD file-analysis scenario individually so file ground-truth extraction is laser-focused
        for sc in file_scs:
            if args.author_mode == "agent":
                author_jobs.append((
                    f"{wd.name}:hard_agent:{sc.get('slug')}",
                    lambda wdir=wd, scs=[sc]: author_tasks_for_world_agent(
                        world_dir=wdir, scenarios=scs, pool=pool, model=args.model,
                        out_root=args.out, timeout=args.author_timeout,
                        reasoning_effort=(args.author_reasoning_effort or None),
                        max_tokens=args.max_tokens, temperature=args.temperature, offline=args.offline,
                    ),
                ))
            else:
                def _run_hard_one(wdir=wd, scs=[sc]):
                    fgt = extract_file_ground_truth(
                        wdir, scs, pool, model=args.model, api_key=api_key,
                        reasoning_effort=(args.author_reasoning_effort or None),
                    )
                    return author_tasks_for_world_fast(
                        world_dir=wdir, scenarios=scs, pool=pool, model=args.model,
                        api_key=api_key, out_root=args.out,
                        reasoning_effort=(args.author_reasoning_effort or None),
                        file_ground_truth=fgt,
                    )
                author_jobs.append((f"{wd.name}:hard:{sc.get('slug')}", _run_hard_one))

    if author_jobs:
        print(f"[stage2] Submitting {len(author_jobs)} authoring job(s) across {args.workers} worker(s)...", flush=True)
        author_errors = 0
        done_jobs = 0
        with ThreadPoolExecutor(max_workers=max(1, min(args.workers, len(author_jobs)))) as ex:
            fut_map = {ex.submit(fn): label for label, fn in author_jobs}
            for fut in as_completed(fut_map):
                label = fut_map[fut]
                done_jobs += 1
                try:
                    res_tasks = fut.result()
                    all_ready_tasks.extend(res_tasks)
                except Exception as exc:
                    author_errors += 1
                    print(f"[stage2-error] {label}: {exc}", flush=True)
                if done_jobs % 20 == 0 or done_jobs == len(author_jobs):
                    print(
                        f"[stage2-progress] {done_jobs}/{len(author_jobs)} jobs | ready_tasks={len(all_ready_tasks)} | errors={author_errors} | elapsed={(time.monotonic()-t0)/60:.1f}m",
                        flush=True,
                    )

    # Deduplicate task dirs preserving stable order
    seen_td: set[str] = set()
    uniq_tasks: list[Path] = []
    for td in sorted(all_ready_tasks):
        if td.name not in seen_td and (td / "instruction.md").is_file():
            seen_td.add(td.name)
            uniq_tasks.append(td)
    all_ready_tasks = uniq_tasks

    print(f"Stage 2 (Task-Author) complete: {len(all_ready_tasks)} task(s) passed gate-check in {(time.monotonic()-t0)/60:.1f}m", flush=True)
    # Check newly packaged tasks before any rollout writes a state snapshot.
    precheck_dir = args.out / "verifier-precheck"
    blocked_path = precheck_dir / "blocked.json"
    blocked = set(json.loads(blocked_path.read_text())) if blocked_path.is_file() else set()
    prior_tasks = {task.resolve() for tasks in existing_tasks_by_world.values() for task in tasks}
    new_tasks = [task for task in all_ready_tasks if task.resolve() not in prior_tasks]
    if new_tasks:
        reviews, summary = precheck_tasks(
            new_tasks, tasks_dir, precheck_dir / "results.jsonl",
            workers=min(args.workers, 12), repair=True, apply_repairs=True,
            review_endpoints=args.precheck_review_endpoints,
        )
        blocked.difference_update(task.name for task in new_tasks)
        blocked.update(row["task_id"] for row in reviews if not row["eligible"])
        tmp = blocked_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(sorted(blocked), indent=2) + "\n")
        tmp.replace(blocked_path)
        print(f"[verifier-precheck] {json.dumps(summary)}", flush=True)
    all_ready_tasks = [task for task in all_ready_tasks if task.name not in blocked]
    if args.skip_solve or not all_ready_tasks:
        return

    # Filter out already-completed rollouts when --resume
    pending_tasks: list[Path] = []
    skipped_done = 0
    for td in all_ready_tasks:
        mf = rollouts_dir / td.name / "manifest.json"
        if args.resume and mf.is_file():
            try:
                mdata = json.loads(mf.read_text(encoding="utf-8"))
                if mdata.get("status") == "completed":
                    skipped_done += 1
                    continue
            except Exception:
                pass
        pending_tasks.append(td)

    if skipped_done:
        print(f"[resume] Skipping {skipped_done} already-completed rollout(s); {len(pending_tasks)} remaining", flush=True)

    # Interleave tasks across worlds so all 25 companies progress evenly from the start!
    by_world: dict[str, list[Path]] = {}
    for td in pending_tasks:
        by_world.setdefault(td.name.split("__", 1)[0], []).append(td)
    interleaved: list[Path] = []
    max_len = max((len(v) for v in by_world.values()), default=0)
    for idx in range(max_len):
        for wid in sorted(by_world.keys()):
            if idx < len(by_world[wid]):
                interleaved.append(by_world[wid][idx])
    pending_tasks = interleaved

    # Stage 3: OpenCode Reference Solver Agent + Deterministic Verify + Incremental Export
    t_solve = time.monotonic()
    solved_done = 0
    solve_errors = 0
    passed_cnt = 0
    with ThreadPoolExecutor(max_workers=max(1, min(args.workers, max(1, len(pending_tasks))))) as ex:
        fut_map = {
            ex.submit(
                solve_and_verify_task,
                td,
                rollouts_dir,
                pool,
                model=args.model,
                timeout=args.timeout,
                reasoning_effort=(args.reasoning_effort or None),
                max_tokens=args.max_tokens,
                temperature=args.temperature,
                offline=args.offline,
            ): td.name
            for td in pending_tasks
        }
        for fut in as_completed(fut_map):
            tid = fut_map[fut]
            solved_done += 1
            try:
                mf = fut.result()
                pv = mf.get("programmatic_verification") or {}
                if pv.get("all_passed") is True:
                    passed_cnt += 1
            except Exception as exc:
                solve_errors += 1
                print(f"[stage3-error] {tid}: {exc}", flush=True)

            if args.export_every > 0 and solved_done % args.export_every == 0:
                try:
                    summary = export_directory(rollouts_dir, export_dir, include_agents_md=False)
                    audit = audit_exported_trajectories(export_dir)
                    elapsed_hr = max(1e-6, (time.monotonic() - t_solve) / 3600.0)
                    print(
                        f"[progress] {solved_done + skipped_done}/{len(all_ready_tasks)} solved "
                        f"| reward_1.0={summary.get('reward_1_0')}/{summary.get('completed')} "
                        f"| clean={audit.get('clean_passed')} | cheated={audit.get('cheated')} "
                        f"| errs={solve_errors} | rate={solved_done/elapsed_hr:.0f}/hr",
                        flush=True,
                    )
                except Exception as exc:
                    print(f"[export-warn] incremental export failed: {exc}", flush=True)

    summary = export_directory(rollouts_dir, export_dir, include_agents_md=False)
    audit = audit_exported_trajectories(export_dir)
    print("Stage 3 & Export complete:", json.dumps({**summary, "audit": audit, "solve_errors": solve_errors}, indent=2, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
