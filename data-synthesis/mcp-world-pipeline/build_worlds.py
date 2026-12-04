#!/usr/bin/env python3
"""Stage 1 (Agent-1): OpenCode World-Builder Agent.

Each company world is constructed autonomously by an OpenCode Agent inside `office-mcp-synth:1`:
  1. Inspects the full extensible Env & MCP Pool via `pool_cli.py list-pool`.
  2. Selects 3-4 complementary environment plugins for the company and writes `world_manifest.json`.
  3. Inspects exact plugin schemas (`pool_cli.py schema ...`) and retrieved real reference files.
  4. Writes & runs `build_world.py` to populate cohesive, cross-linked records, hidden policy docs, and distractors.
  5. Self-verifies with `pool_cli.py validate-world /work` until EVERY plugin passes 100% and writes `world_digest.md`.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import yaml

HERE = Path(__file__).resolve().parent
OFFICE_PIPE = HERE.parent / "office-task-pipeline"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(OFFICE_PIPE))

from infer import probe_endpoint_model, sampling_overrides  # noqa: E402
from llm_client import EndpointPool, chat_completion, extract_json_block  # noqa: E402
from pipeline import MCP_SYNTH_IMAGE as MCP_IMAGE, check_endpoint, docker_user_args, run_opencode  # noqa: E402
from retrieve_world_files import load_approved_packages, retrieve_for_world  # noqa: E402

WORLD_BUILDER_SYSTEM = (
    "You are an expert enterprise simulation architect building a rich, realistic, zero-contamination company sandbox world "
    "inside /work. You have full access to the Env & MCP Pool CLI at `/opt/mcp_pipe/env_registry/pool_cli.py` and Python 3.11. "
    "Always inspect exact schemas before writing data, ensure strong cross-system entity alignment, hide realistic numeric policies "
    "and exception clauses in the environment (especially wiki_kb / Gmail / Slack / SQLite), include lookalike distractors, "
    "STRICT EFFICIENCY RULE: NEVER read source files under `/opt/mcp_pipe/` or `/opt/engines/`, NEVER launch MCP servers or write JSON-RPC probe scripts under `/tmp`. Strictly follow 4 steps: (1) write `/work/world_manifest.json`, (2) run `pool_cli.py schemas-for-manifest /work/world_manifest.json`, (3) write & execute `/work/build_world.py`, (4) run `pool_cli.py validate-world /work` and fix any validation error. Finish in <= 7 turns, and NEVER finish until `python3 /opt/mcp_pipe/env_registry/pool_cli.py validate-world /work` exits 0 with ok=true."
)


def _stage_world_prompt(profile: dict[str, Any], files_meta: list[dict[str, Any]]) -> str:
    hints = {
        "world_id": profile["world_id"],
        "company_name": profile["company_name"],
        "industry": profile["industry"],
        "domain_tags": profile.get("domain_tags", []),
        "suggested_saas_apps": profile.get("saas_apps", []),
        "suggested_distractor_app": profile.get("distractor_app", ""),
        "include_sqlite_erp_hint": bool(profile.get("include_sqlite_erp", True)),
        "example_workflow_themes": [s.get("brief", "") for s in (profile.get("task_scenarios") or [])],
    }
    files_note = (
        f"Retrieved real public reference files are already staged in `/work/reference_files/` (summary in `/work/files_summary.json`, {len(files_meta)} files). "
        "Inspect their key figures/topics with Python and weave realistic references into policies, Slack/Gmail, or ERP rows where appropriate."
        if files_meta
        else "No external reference files were staged for this world (pure digital/cloud-native company)."
    )

    return f"""Build a high-quality, cohesive enterprise sandbox world in `/work` for the company below.

### Company Brief
```json
{json.dumps(hints, indent=2, ensure_ascii=False)}
```
{files_note}

### Your Autonomous Workflow (run via shell/file tools in `/work`)
1. **Explore the Env & MCP Pool**:
   Run: `python3 /opt/mcp_pipe/env_registry/pool_cli.py list-pool`
   Review ALL available environment plugins (`automationbench_saas`, `sqlite_erp`, `wiki_kb`, `tau2_retail`, `tau2_airline`, etc.).
2. **Design & Declare the Company Environment Bundle (`/work/world_manifest.json`)**:
   Choose **3 to 4 complementary plugins** from the Pool that fit this company's industry:
   - Always include `wiki_kb` (full-text searchable company SOP / SLA / compliance / exemption policy base — agents will search this instead of relying on stub docs!).
   - Include `automationbench_saas` with 4-5 appropriate SaaS apps (and 1 unrelated `distractor_app`).
   - Include `sqlite_erp` and/or `tau2_retail` (for retail/ecommerce/consumer companies) or `tau2_airline` (for travel/hospitality/airline companies) whenever natural!
   Write `/work/world_manifest.json` with this exact structure:
   ```json
   {{
     "world_id": "{profile['world_id']}",
     "company_name": "{profile['company_name']}",
     "industry": "{profile['industry']}",
     "environments": [
       {{
         "plugin_id": "automationbench_saas",
         "config": {{"apps": ["..."], "distractor_app": "...", "mode": "native", "server_name": "saas"}}
       }},
       {{
         "plugin_id": "wiki_kb",
         "config": {{"mode": "readwrite", "server_name": "wiki_kb"}}
       }},
       {{
         "plugin_id": "sqlite_erp",
         "config": {{"mode": "readwrite", "server_name": "erp_db"}}
       }}
     ]
   }}
   ```
3. **Inspect Exact Schemas (ONE command — do NOT browse `/opt/engines/` source files!)**:
   Run: `python3 /opt/mcp_pipe/env_registry/pool_cli.py schemas-for-manifest /work/world_manifest.json`
   Use ONLY that exact schema output (and if `validate-world` later reports a Pydantic error, fix the exact field mentioned).
4. **Write & Run `/work/build_world.py`**:
   Populate EVERY selected environment with realistic, deeply cross-linked data:
   - **Shared identity graph**: same employees, customer companies, emails, account IDs, and active incidents/orders across all selected plugins.
   - **Hidden Policies & Exceptions (`wiki_kb/*.md`)**: write 3-5 realistic Markdown docs including at least 2 detailed policies with concrete numeric thresholds, formulas, approval limits, and exception/exemption clauses, PLUS 1 superseded/outdated policy version (marked deprecated) as a realistic trap.
   - **Distractors**: include lookalike company/customer names (e.g., "Aurora Financial Group" vs "Aurora Financial Holdings"), already-closed/solved tickets, ineligible/below-threshold accounts, and unrelated threads.
   - **Clean dates**: use ISO-8601 strings like `"2026-06-14T10:00:00Z"` for all datetime/internal_date fields (unless typed integer).
   - Ensure `/work/build_world.py` is deterministic and cleanly re-runnable.
   Keep `build_world.py` concise (~180-260 lines, 4-6 realistic records + 2 distractors per service) and execute it with `python3 /work/build_world.py`.
5. **Validate & Generate Digest (MANDATORY — target <= 8 total turns!)**:
   Run: `python3 /opt/mcp_pipe/env_registry/pool_cli.py validate-world /work`
   If any plugin fails validation, read the exact error, fix `/work/build_world.py`, re-run it, and re-validate until `validate-world` exits 0 with `"ok": true` and `/work/world_digest.md` is created!
"""




def generate_scenario_seeds(
    world_dir: Path,
    pool: EndpointPool,
    *,
    model: str,
    api_key: str | None,
    num_seeds: int,
    reasoning_effort: str | None = "low",
    existing_seeds: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Read the compact world index (not full raw data) and synthesize N+10 distinct, long-horizon cross-env scenario seeds in safe batches."""
    subprocess.run(
        [
            "docker", "run", "--rm", "--network", "none", *docker_user_args(), "-e", "LOGURU_LEVEL=CRITICAL", "--entrypoint", "python3",
            "-v", f"{world_dir.resolve()}:/world",
            "-v", f"{HERE.resolve()}:/opt/mcp_pipe:ro",
            "-v", f"{(HERE / 'adapters').resolve()}:/opt/mcp_adapters:ro",
            MCP_IMAGE,
            "/opt/mcp_pipe/env_registry/pool_cli.py",
            "world-index",
            "/world",
            "--out",
            "/world/world_index.md",
        ],
        capture_output=True, text=True, timeout=60, check=True,
    )
    world_index = (world_dir / "world_index.md").read_text(encoding="utf-8")
    has_ref_files = (world_dir / "reference_files").is_dir() and any((world_dir / "reference_files").iterdir())

    sys_prompt = (
        "You are a senior enterprise AI benchmark architect designing a diverse bank of high-difficulty, long-horizon, "
        "cross-environment business task seeds for a specific simulated company. "
        "Output ONLY valid JSON inside a single ```json ... ``` block."
    )

    all_seeds: list[dict[str, Any]] = list(existing_seeds or [])
    seen_slugs: set[str] = {str(s.get("slug") or "").strip().lower() for s in all_seeds if s.get("slug")}
    target_total = len(all_seeds) + num_seeds
    batch_size = 10
    max_rounds = max(6, (num_seeds // batch_size) + 6)

    extra = None
    if reasoning_effort == "none":
        extra = {"chat_template_kwargs": {"enable_thinking": False}}
    elif reasoning_effort:
        extra = {"chat_template_kwargs": {"enable_thinking": True, "reasoning_effort": reasoning_effort}}

    for batch_idx in range(max_rounds):
        remaining = target_total - len(all_seeds)
        if remaining <= 0:
            break
        cur_n = min(batch_size, remaining)
        n_hard = max(1, round(cur_n * 0.25)) if (has_ref_files and cur_n >= 4) else (1 if has_ref_files and cur_n >= 2 and (len(all_seeds) % 4 == 3) else 0)
        n_std = cur_n - n_hard

        prior_block = ""
        if all_seeds:
            summary_lines = [
                f"- `{s.get('slug')}` | envs={s.get('target_environments')} | file_analysis={s.get('requires_file_analysis')} | files={s.get('target_files', [])} | {str(s.get('brief', ''))[:100]}"
                for s in all_seeds[-60:]
            ]
            prior_block = (
                "### ALREADY GENERATED SEEDS (DO NOT REPEAT OR CLOSELY PARAPHRASE ANY OF THESE! "
                "Pick DIFFERENT app/environment subsets, DIFFERENT business departments/workflows, and DIFFERENT reference files!):\n"
                + "\n".join(summary_lines)
                + "\n\n"
            )

        user_prompt = f"""Based ONLY on this company's compact Environment Index below, generate exactly **{cur_n}** NEW mutually distinct, realistic, high-difficulty business scenario seeds (batch {batch_idx + 1}).

### Company World Index:
{world_index}

{prior_block}### Strict Requirements for these {cur_n} NEW Seeds:
1. **Zero Overlap & App/Document Rotation**: Every seed must target a distinct business workflow, distinct operational role, and a **varied 2-to-4 environment subset** from the company's available SaaS apps + `wiki_kb` + `sqlite_erp` + `tau2_*` + `reference_files/`. Rotate which apps and which documents are paired so tasks inside this big company stay richly diverse!
2. **Long-Horizon & Cross-Environment Difficulty**:
   - Require multi-step investigation, cross-system entity linking, hidden policy/exception verification (avoiding deprecated docs), numerical calculation or reconciliation, and precise multi-system state mutations (with negative/non-collateral constraints).
3. **Balanced Exposure Modes**: Mix `"mcp_mode": "native"` (~60%) and `"mcp_mode": "api_fetch"` (~40%).
4. **Multi-File Analysis Ratio (3:1 `false : true`)**:
   - Include `"requires_file_analysis": true/false` on EVERY seed.
   - In this batch, produce **exactly {n_std} seeds with `"requires_file_analysis": false`** and **exactly {n_hard} seeds with `"requires_file_analysis": true`**!
   - **HARD Layering Rule**: Every `requires_file_analysis: true` seed MUST include `"target_files": ["exact_filename_1", ...]` naming 1-3 specific files from `reference_files/` (rotating across ALL available files in `reference_files/` across seeds!) AND layer quantitative multi-file analysis (Python/shell in the harness) **ON TOP OF** at least 2 MCP environments (`wiki_kb` + `sqlite_erp` / `saas` / `deliveries/`). Treat `reference_files/` as authoritative external ground truth vs internal stale/discrepant company records.
   - For `requires_file_analysis: false` seeds, set `"target_files": []`.
5. **Actionable Yet Natural**: Include a concrete `patch_idea` whenever a seed benefits from injecting 2-5 fresh task-specific trigger/distractor records on top of the base company world.

### Output JSON Schema:
```json
{{
  "seeds": [
    {{
      "seed_id": "s01",
      "slug": "short_unique_snake_case_slug",
      "mcp_mode": "native",
      "requires_file_analysis": false,
      "target_environments": ["wiki_kb", "saas:intercom", "saas:xero", "sqlite_erp"],
      "target_files": [],
      "business_role": "Finance Operations Lead",
      "brief": "2-4 sentence concrete high-difficulty long-horizon business workflow describing the operational problem, cross-system dependencies, hidden policy/exception twist, and verifiable end-state mutations.",
      "difficulty_hooks": ["hidden_policy_threshold", "lookalike_distractor", "cross_env_reconciliation"],
      "patch_idea": "Optional 1-sentence note on fresh trigger/distractor records to inject via patch.py (or empty string)."
    }}
  ]
}}
```
"""
        ep = pool.acquire()
        try:
            reply = chat_completion(
                base_url=ep,
                model=model,
                messages=[
                    {"role": "system", "content": sys_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                api_key=api_key,
                temperature=0.65,
                max_tokens=16384,
                timeout=600,
                extra_body=extra,
                limiter=pool.limiter,
            )
        except Exception as exc:
            print(f"[seed-batch-warn] {world_dir.name} batch {batch_idx+1} failed: {exc}", flush=True)
            continue
        finally:
            pool.release(ep)

        try:
            parsed = extract_json_block(reply)
            batch = parsed.get("seeds", parsed) if isinstance(parsed, dict) else parsed
            if not isinstance(batch, list):
                continue
        except Exception as exc:
            print(f"[seed-parse-warn] {world_dir.name} batch {batch_idx+1} parse failed: {exc}", flush=True)
            continue

        for item in batch:
            if not isinstance(item, dict) or len(all_seeds) >= target_total:
                break
            slug = re.sub(r"[^a-z0-9_]+", "_", str(item.get("slug") or "").lower()).strip("_")
            if not slug or slug in seen_slugs:
                continue
            seen_slugs.add(slug)
            item["slug"] = slug
            if item.get("mcp_mode") not in ("native", "api_fetch"):
                item["mcp_mode"] = "native"
            item["requires_file_analysis"] = bool(item.get("requires_file_analysis")) and has_ref_files
            if not isinstance(item.get("target_files"), list):
                item["target_files"] = []
            all_seeds.append(item)

    for idx, s in enumerate(all_seeds, 1):
        s["seed_id"] = f"s{idx:03d}"

    out_path = world_dir / "scenario_seeds.json"
    out_path.write_text(json.dumps({"world_id": world_dir.name, "seeds": all_seeds}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    n_true = sum(1 for s in all_seeds if s.get("requires_file_analysis"))
    print(f"[seeds-ok] {world_dir.name}: {len(all_seeds)} seeds saved (file_analysis={n_true}, std={len(all_seeds)-n_true})", flush=True)
    return all_seeds

def _docker_pool_cli(world_dir: Path, subcmd: list[str], *, ro: bool = False) -> tuple[int, str, str]:
    mount = f"{world_dir.resolve()}:/world" + (":ro" if ro else "")
    proc = subprocess.run(
        [
            "docker", "run", "--rm", "--network", "none", *docker_user_args(), "-e", "LOGURU_LEVEL=CRITICAL", "--entrypoint", "python3",
            "-v", mount,
            "-v", f"{HERE.resolve()}:/opt/mcp_pipe:ro",
            "-v", f"{(HERE / 'adapters').resolve()}:/opt/mcp_adapters:ro",
            MCP_IMAGE,
            "/opt/mcp_pipe/env_registry/pool_cli.py",
            *subcmd,
        ],
        capture_output=True, text=True, timeout=120, check=False,
    )
    return proc.returncode, proc.stdout, proc.stderr


def build_one_world_fast(
    profile: dict[str, Any],
    out_root: Path,
    pool: EndpointPool,
    *,
    model: str,
    packages: list[dict[str, Any]],
    num_seeds: int = 30,
    api_key: str | None = None,
    reasoning_effort: str | None = "none",
    seed_reasoning_effort: str | None = "none",
    force: bool = False,
    max_attempts: int = 5,
) -> dict[str, Any]:
    """Fast multi-source World Builder (writes world_manifest -> schemas-for-manifest -> build_world.py -> validate-world)."""
    from llm_client import extract_python_block

    wid = profile["world_id"]
    world_dir = out_root / wid
    manifest_file = world_dir / "world_manifest.json"
    digest_file = world_dir / "world_digest.md"
    seeds_file = world_dir / "scenario_seeds.json"

    if not force and manifest_file.is_file() and digest_file.is_file():
        if num_seeds > 0 and not seeds_file.is_file():
            generate_scenario_seeds(world_dir, pool, model=model, api_key=api_key, num_seeds=num_seeds, reasoning_effort=seed_reasoning_effort)
        print(f"[skip] {wid} already built & validated", flush=True)
        return {"world_id": wid, "status": "skipped", "world_dir": str(world_dir)}

    if world_dir.exists() and force:
        shutil.rmtree(world_dir)
    world_dir.mkdir(parents=True, exist_ok=True)
    (world_dir / "profile.json").write_text(json.dumps(profile, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    files_meta: list[dict[str, Any]] = []
    if profile.get("include_local_files", True):
        ref_dir = world_dir / "reference_files"
        if ref_dir.exists():
            shutil.rmtree(ref_dir)
        files_meta = retrieve_for_world(profile, ref_dir, max_files=8, packages=packages)
        (world_dir / "files_summary.json").write_text(json.dumps(files_meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Build multi-source world_manifest.json (automationbench_saas + wiki_kb + sqlite_erp + optional tau2)
    envs: list[dict[str, Any]] = [
        {
            "plugin_id": "automationbench_saas",
            "config": {
                "apps": list(profile["saas_apps"]),
                "distractor_app": profile.get("distractor_app", ""),
                "mode": "native",
                "server_name": "saas",
            },
        },
        {"plugin_id": "wiki_kb", "config": {"mode": "readwrite", "server_name": "wiki_kb"}},
    ]
    if profile.get("include_sqlite_erp", True):
        envs.append({"plugin_id": "sqlite_erp", "config": {"mode": "readwrite", "server_name": "erp_db"}})
    if "retail" in str(profile.get("industry", "")).lower():
        envs.append({"plugin_id": "tau2_retail", "config": {"server_name": "tau2_retail"}})
    elif "airline" in str(profile.get("industry", "")).lower():
        envs.append({"plugin_id": "tau2_airline", "config": {"server_name": "tau2_airline"}})

    manifest = {
        "world_id": wid,
        "company_name": profile["company_name"],
        "industry": profile["industry"],
        "environments": envs,
    }
    manifest_file.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    rc, schemas_txt, sch_err = _docker_pool_cli(world_dir, ["schemas-for-manifest", "/world/world_manifest.json"], ro=True)
    if rc != 0:
        return {"world_id": wid, "status": "failed", "error": sch_err[-800:], "world_dir": str(world_dir)}

    files_ctx = (
        "\nStaged local reference files in `/world/reference_files/` (weave their real topics/figures into policies & records):\n"
        + json.dumps(files_meta, indent=2, ensure_ascii=False)
        if files_meta else ""
    )

    sys_prompt = (
        "You are a senior enterprise simulation architect. Output ONLY a single compact, runnable Python 3.11 script "
        "in a ```python ... ``` code block that builds all environments declared in `/world/world_manifest.json`."
    )
    user_prompt = f"""Write `/world/build_world.py` for **{profile['company_name']}** ({profile['industry']}).

### Declared Multi-Source Environments (`/world/world_manifest.json`):
```json
{json.dumps(manifest, indent=2, ensure_ascii=False)}
```
{files_ctx}

### Exact Schemas (`pool_cli.py schemas-for-manifest`):
{schemas_txt[:22000]}

### Strict Requirements (keep script compact <= 260 lines!):
1. Populate `/world/world_state.json` using this EXACT top-level dict structure (validated via `world = WorldState.model_validate(data); Path("/world/world_state.json").write_text(world.model_dump_json(indent=2))`):
   ```python
   from automationbench.schema.world import WorldState
   data = {{
       "meta": {{"allowed_services": list(apps)}},  # ALWAYS inside "meta", NEVER top-level "allowed_services", "saas", "environments", or "wiki_kb"!
       # ONLY exact app names from `apps` as top-level keys (e.g. "hubspot": {{...}}, "slack": {{...}}).
       # For Zapier-backed apps, `actions` is dict[str, list[dict]] (e.g. {{"action_name": [{{"params": {{...}}}}]}}), NEVER a dict of dicts.
       # Never put None into non-optional Decimal/float/int/str fields; use 0.0 / "" instead; never put Python `set` into JSON.
       # Use ISO-8601 strings like "2026-06-14T10:00:00Z" for date/datetime strings (or int unix timestamps when typed integer).
   }}
   world = WorldState.model_validate(data)
   Path("/world/world_state.json").write_text(world.model_dump_json(indent=2), encoding="utf-8")
   ```
   Include 3-5 cross-linked records + 1-2 distractors per app.
2. Create `/world/wiki_kb/` with 4 realistic Markdown docs: 2 active policies/SOPs with explicit numeric thresholds, approval limits, and exception/exemption clauses + 1 runbook + 1 clearly marked `*_DEPRECATED.md` outdated policy trap!
3. If `sqlite_erp` is in `environments`, create `/world/erp.sqlite` (removing any old file first) with 4 normalized tables (8-12 rows each) cross-linked to the SaaS entities (include lookalike company/customer distractors!). ALWAYS use dict-based named parameters `INSERT INTO t (c1, c2) VALUES (:c1, :c2)` (NEVER positional `VALUES (?,?,...)` tuples).
4. If `tau2_retail` or `tau2_airline` is in `environments`, also populate `/world/tau2_retail.json` or `/world/tau2_airline.json` validated by its Pydantic DB class.
5. Pure Python stdlib + `automationbench`/`tau2` imports only; zero network calls.
"""

    extra = None
    if reasoning_effort == "none":
        extra = {"chat_template_kwargs": {"enable_thinking": False}}
    elif reasoning_effort:
        extra = {"chat_template_kwargs": {"enable_thinking": True, "reasoning_effort": reasoning_effort}}

    messages = [{"role": "system", "content": sys_prompt}, {"role": "user", "content": user_prompt}]
    last_err = ""
    for attempt in range(1, max_attempts + 1):
        ep = pool.acquire()
        try:
            reply = chat_completion(
                base_url=ep, model=model, messages=messages, api_key=api_key,
                temperature=0.35 if attempt == 1 else 0.2, max_tokens=24576, timeout=600,
                extra_body=extra, limiter=pool.limiter,
            )
        finally:
            pool.release(ep)
        code = extract_python_block(reply)
        (world_dir / "build_world.py").write_text(code, encoding="utf-8")

        run_proc = subprocess.run(
            [
                "docker", "run", "--rm", "--network", "none", *docker_user_args(), "-e", "LOGURU_LEVEL=CRITICAL", "--entrypoint", "bash",
                "-v", f"{world_dir.resolve()}:/world",
                "-v", f"{HERE.resolve()}:/opt/mcp_pipe:ro",
                "-v", f"{(HERE / 'adapters').resolve()}:/opt/mcp_adapters:ro",
                MCP_IMAGE, "-c",
                "python3 /world/build_world.py && python3 /opt/mcp_pipe/env_registry/pool_cli.py validate-world /world",
            ],
            capture_output=True, text=True, timeout=120, check=False,
        )
        if run_proc.returncode == 0 and '"ok": true' in run_proc.stdout:
            print(f"[ok] {wid} (fast attempt {attempt}): {run_proc.stdout.strip()[-220:]}", flush=True)
            n_gen = 0
            if num_seeds > 0:
                seeds = generate_scenario_seeds(world_dir, pool, model=model, api_key=api_key, num_seeds=num_seeds, reasoning_effort=seed_reasoning_effort)
                n_gen = len(seeds)
            return {"world_id": wid, "status": "ok", "attempt": attempt, "num_seeds": n_gen, "world_dir": str(world_dir)}
        last_err = ((run_proc.stdout or "") + "\n" + (run_proc.stderr or "")).strip()[-3500:]
        print(f"[retry] {wid} (fast attempt {attempt}) failed: {last_err[-300:]}", flush=True)
        # Keep retry context bounded (avoid repeating huge scripts across attempts)
        messages = [
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": user_prompt},
            {"role": "assistant", "content": f"```python\n{code[:12000]}\n```"},
            {"role": "user", "content": f"Execution/validation failed with:\n```\n{last_err}\n```\nKeep the script compact (<= 220 lines, concise text, pure ASCII in byte strings) so it NEVER truncates, fix the exact error(s), and return ONLY the full ```python ... ``` script."},
        ]

    return {"world_id": wid, "status": "failed", "error": last_err[-800:], "world_dir": str(world_dir)}


def build_one_world_agent(
    profile: dict[str, Any],
    out_root: Path,
    pool: EndpointPool,
    *,
    model: str,
    packages: list[dict[str, Any]],
    timeout: int = 600,
    reasoning_effort: str | None = "medium",
    max_tokens: int | None = 16384,
    temperature: float | None = 0.5,
    offline: bool = True,
    force: bool = False,
    num_seeds: int = 30,
    api_key: str | None = None,
    seed_reasoning_effort: str | None = "low",
) -> dict[str, Any]:
    wid = profile["world_id"]
    world_dir = out_root / wid
    manifest_file = world_dir / "world_manifest.json"
    digest_file = world_dir / "world_digest.md"

    seeds_file = world_dir / "scenario_seeds.json"
    if not force and manifest_file.is_file() and digest_file.is_file():
        if num_seeds > 0 and not seeds_file.is_file():
            generate_scenario_seeds(world_dir, pool, model=model, api_key=api_key, num_seeds=num_seeds, reasoning_effort=seed_reasoning_effort)
        print(f"[skip] {wid} already built & validated", flush=True)
        return {"world_id": wid, "status": "skipped", "world_dir": str(world_dir)}

    if world_dir.exists() and force:
        shutil.rmtree(world_dir)
    world_dir.mkdir(parents=True, exist_ok=True)
    (world_dir / "profile.json").write_text(json.dumps(profile, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Stage candidate real reference files (zero LLM cost) so World-Builder Agent can inspect & weave them in
    files_meta: list[dict[str, Any]] = []
    if profile.get("include_local_files", True) or True:
        ref_dir = world_dir / "reference_files"
        if ref_dir.exists():
            shutil.rmtree(ref_dir)
        files_meta = retrieve_for_world(profile, ref_dir, max_files=8, packages=packages)
        (world_dir / "files_summary.json").write_text(
            json.dumps(files_meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )

    stage_dir = out_root / "_agent_runs" / wid
    if stage_dir.exists():
        shutil.rmtree(stage_dir)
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
        prompt = _stage_world_prompt(profile, files_meta)
        extra_mounts = (
            "-v", f"{HERE.resolve()}:/opt/mcp_pipe:ro",
            "-v", f"{(HERE / 'adapters').resolve()}:/opt/mcp_adapters:ro",
        )
        run_opencode(
            stage_dir,
            prompt,
            detected_model,
            timeout,
            stage_dir / "logs",
            base_url=ep,
            workspace=world_dir,
            readonly_dirs=("reference_files",) if (world_dir / "reference_files").is_dir() else (),
            extra_mounts=extra_mounts,
            system_prompt=WORLD_BUILDER_SYSTEM,
            stage_name="world_builder",
            model_overrides=overrides or None,
            offline=offline,
            image=MCP_IMAGE,
        )
    except Exception as exc:
        print(f"[fail] {wid} World-Builder Agent error: {exc}", flush=True)
        return {"world_id": wid, "status": "failed", "error": str(exc), "world_dir": str(world_dir)}
    finally:
        pool.release(ep)

    # Final independent host-invoked validation inside Docker to guarantee 100% integrity
    proc = subprocess.run(
        [
            "docker", "run", "--rm", "--network", "none", *docker_user_args(), "-e", "LOGURU_LEVEL=CRITICAL", "--entrypoint", "python3",
            "-v", f"{world_dir.resolve()}:/world",
            "-v", f"{HERE.resolve()}:/opt/mcp_pipe:ro",
            "-v", f"{(HERE / 'adapters').resolve()}:/opt/mcp_adapters:ro",
            MCP_IMAGE,
            "/opt/mcp_pipe/env_registry/pool_cli.py",
            "validate-world",
            "/world",
        ],
        capture_output=True, text=True, timeout=120, check=False,
    )
    if proc.returncode == 0:
        print(f"[ok] {wid} validated by pool_cli: {proc.stdout.strip()[:220]}", flush=True)
        n_gen = 0
        if num_seeds > 0:
            seeds = generate_scenario_seeds(world_dir, pool, model=model, api_key=api_key, num_seeds=num_seeds, reasoning_effort=seed_reasoning_effort)
            n_gen = len(seeds)
        return {"world_id": wid, "status": "ok", "world_dir": str(world_dir), "num_seeds": n_gen, "validation": proc.stdout.strip()}
    err = (proc.stderr or proc.stdout)[-1000:]
    print(f"[fail] {wid} post-validation failed: {err}", flush=True)
    return {"world_id": wid, "status": "failed", "error": err, "world_dir": str(world_dir)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profiles", type=Path, default=HERE / "company_profiles.yaml")
    parser.add_argument("--packages", type=Path, help="Override the retained seed-package manifest")
    parser.add_argument("--out", type=Path, required=True, help="Output directory for generated company worlds")
    parser.add_argument("--endpoints", required=True, help="Comma-separated OpenAI-compatible base URLs (with /v1)")
    parser.add_argument("--model", required=True)
    parser.add_argument("--world-ids", default="", help="Comma-separated world_ids to build (default: all)")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--timeout", type=int, default=600)
    parser.add_argument("--reasoning-effort", default="medium")
    parser.add_argument("--max-tokens", type=int, default=16384)
    parser.add_argument("--temperature", type=float, default=0.5)
    parser.add_argument("--offline", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--tasks-per-world", type=int, default=20, help="Target tasks per world; generates N+10 scenario seeds")
    parser.add_argument("--seed-buffer", type=int, default=10, help="Extra buffer seeds per world (default: 10)")
    parser.add_argument("--api-key-env", default="", help="Optional env var for remote API key")
    parser.add_argument("--rpm-limit", type=float, default=0.0)
    parser.add_argument("--seed-reasoning-effort", default="low")
    parser.add_argument("--builder-mode", choices=("agent", "fast"), default="agent", help="Stage 1 mode: agent (OpenCode) or fast (direct API + validate-world)")
    args = parser.parse_args()

    cfg = yaml.safe_load(args.profiles.read_text(encoding="utf-8"))
    worlds = cfg["worlds"]
    if args.world_ids.strip():
        wanted = {w.strip() for w in args.world_ids.split(",") if w.strip()}
        worlds = [w for w in worlds if w["world_id"] in wanted]
    if not worlds:
        raise SystemExit("No matching worlds found.")

    endpoints = [e.strip() for e in args.endpoints.split(",") if e.strip()]
    for endpoint in endpoints:
        check_endpoint(endpoint)
    api_key = os.environ.get(args.api_key_env) if args.api_key_env else None
    pool = EndpointPool(endpoints, rpm_limit=args.rpm_limit)
    num_seeds = max(0, args.tasks_per_world + args.seed_buffer) if args.tasks_per_world > 0 else 0
    packages = load_approved_packages(args.packages) if args.packages else load_approved_packages()
    if args.packages and not packages:
        parser.error(f"no usable approved attachments in {args.packages}")
    args.out.mkdir(parents=True, exist_ok=True)

    results = []
    with ThreadPoolExecutor(max_workers=max(1, min(args.workers, len(worlds)))) as ex:
        futs = [
            (
                ex.submit(
                    build_one_world_fast,
                    prof,
                    args.out,
                    pool,
                    model=args.model,
                    packages=packages,
                    num_seeds=num_seeds,
                    api_key=api_key,
                    reasoning_effort=(args.reasoning_effort or None),
                    seed_reasoning_effort=(args.seed_reasoning_effort or None),
                    force=args.force,
                )
                if args.builder_mode == "fast"
                else ex.submit(
                    build_one_world_agent,
                    prof,
                    args.out,
                    pool,
                    model=args.model,
                    packages=packages,
                    timeout=args.timeout,
                    reasoning_effort=(args.reasoning_effort or None),
                    max_tokens=args.max_tokens,
                    temperature=args.temperature,
                    offline=args.offline,
                    force=args.force,
                    num_seeds=num_seeds,
                    api_key=api_key,
                    seed_reasoning_effort=(args.seed_reasoning_effort or None),
                )
            )
            for prof in worlds
        ]
        for fut in as_completed(futs):
            try:
                results.append(fut.result())
            except Exception as exc:
                print(f"[world-error] {exc}", flush=True)
                results.append({"status": "error", "error": str(exc)})

    summary_path = args.out / "worlds_summary.json"
    summary_path.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    ok_cnt = sum(1 for r in results if r["status"] in ("ok", "skipped"))
    print(f"Stage 1 (World-Builder Agent) Done: {ok_cnt}/{len(results)} worlds ready -> {summary_path}", flush=True)
    if ok_cnt == 0:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
