#!/usr/bin/env python3
"""Unified CLI for inspecting the Env & MCP Pool, validating worlds, and running Fail-Fast Gates.

Designed to be called BOTH by host orchestration scripts AND directly by OpenCode Agents inside Docker!
"""

from __future__ import annotations

import argparse
import json
import runpy
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

PIPE_ROOT = Path(__file__).resolve().parents[1]
if str(PIPE_ROOT) not in sys.path:
    sys.path.insert(0, str(PIPE_ROOT))

from env_registry.pool import ENV_POOL, get_plugin, pool_catalog


def cmd_list_pool(_args: argparse.Namespace) -> None:
    print(json.dumps({"pool_size": len(ENV_POOL), "plugins": pool_catalog()}, indent=2, ensure_ascii=False))


def cmd_schema(args: argparse.Namespace) -> None:
    plugin = get_plugin(args.plugin_id)
    cfg = json.loads(args.config_json) if args.config_json else {}
    print(plugin.inspect_schema(cfg))



def cmd_schemas_for_manifest(args: argparse.Namespace) -> None:
    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    out = {}
    for entry in manifest.get("environments") or []:
        pid = entry["plugin_id"]
        cfg = entry.get("config") or {}
        out[pid] = get_plugin(pid).inspect_schema(cfg)
    for pid, txt in out.items():
        print(f"=== SCHEMA: {pid} ===")
        print(txt)

def cmd_validate_world(args: argparse.Namespace) -> None:
    wd = Path(args.world_dir)
    manifest_path = wd / "world_manifest.json"
    if not manifest_path.is_file():
        raise SystemExit(f"ERROR: missing {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    selected = manifest.get("environments") or []
    if not selected:
        raise SystemExit("ERROR: world_manifest.json must declare a non-empty `environments` list")

    digests = [
        f"# Company World Digest: {manifest.get('company_name', wd.name)} (`{manifest.get('world_id', wd.name)}`)",
        f"- Industry: {manifest.get('industry', 'unknown')}",
        f"- Active Environment Plugins: {[e['plugin_id'] for e in selected]}",
        "",
    ]
    results = []
    all_ok = True
    for entry in selected:
        pid = entry["plugin_id"]
        cfg = entry.get("config") or {}
        plugin = get_plugin(pid)
        ok, msg, dig = plugin.validate_and_digest(wd, cfg)
        results.append({"plugin_id": pid, "ok": ok, "message": msg})
        if not ok:
            all_ok = False
        elif dig:
            digests.append(dig)
            digests.append("")

    # Also summarize local reference_files if present
    files_meta = wd / "files_summary.json"
    if files_meta.is_file():
        fm = json.loads(files_meta.read_text(encoding="utf-8"))
        if fm:
            digests.append("## Local Reference Files (`reference_files/`)")
            for item in fm:
                digests.append(f"- `reference_files/{item['filename']}` ({item['size_bytes']} bytes): {item.get('contribution', '')}")
                for q in (item.get("excerpts") or [])[:2]:
                    digests.append(f"  - Excerpt: {q[:240]}")

    if all_ok:
        (wd / "world_digest.md").write_text("\n".join(digests) + "\n", encoding="utf-8")

    print(json.dumps({"ok": all_ok, "results": results}, indent=2, ensure_ascii=False))
    if not all_ok:
        raise SystemExit(1)



def cmd_world_index(args: argparse.Namespace) -> None:
    """Emit a compact summary/index of all environments & contents in world_dir (no full raw records)."""
    import sqlite3
    wd = Path(args.world_dir)
    manifest = json.loads((wd / "world_manifest.json").read_text(encoding="utf-8"))
    lines = [
        f"# Company World Index: {manifest.get('company_name', wd.name)} (`{manifest.get('world_id', wd.name)}`)",
        f"- Industry: {manifest.get('industry', 'unknown')}",
        f"- Active Plugins: {[e['plugin_id'] for e in manifest.get('environments') or []]}",
        "",
    ]
    for entry in manifest.get("environments") or []:
        pid = entry["plugin_id"]
        cfg = entry.get("config") or {}
        if pid == "automationbench_saas" and (wd / "world_state.json").is_file():
            raw = json.loads((wd / "world_state.json").read_text(encoding="utf-8"))
            apps = list(cfg.get("apps") or [])
            lines.append(f"## SaaS Suite (`automationbench_saas`, subscribed={apps}, distractor={cfg.get('distractor_app')})")
            for app in apps:
                ad = raw.get(app) or {}
                if not isinstance(ad, dict):
                    continue
                counts = []
                titles = []
                for k, v in ad.items():
                    if isinstance(v, list) and v:
                        counts.append(f"{k}:{len(v)}")
                        for item in v[:3]:
                            if isinstance(item, dict):
                                lbl = item.get("subject") or item.get("name") or item.get("title") or item.get("summary") or item.get("text")
                                if lbl:
                                    titles.append(str(lbl)[:60])
                    elif isinstance(v, dict) and v:
                        counts.append(f"{k}:{len(v)}")
                lines.append(f"- `{app}` ({', '.join(counts) or 'empty'})" + (f" — samples: {titles[:3]}" if titles else ""))
        elif pid == "sqlite_erp" and (wd / "erp.sqlite").is_file():
            lines.append("## SQLite ERP (`sqlite_erp` / `erp.sqlite`)")
            with sqlite3.connect(wd / "erp.sqlite") as conn:
                tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name").fetchall()]
                for t in tables:
                    cols = [r[1] for r in conn.execute(f'PRAGMA table_info("{t}")').fetchall()]
                    cnt = conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
                    lines.append(f"- Table `{t}` ({cnt} rows): columns={cols}")
        elif pid == "wiki_kb" and (wd / "wiki_kb").is_dir():
            lines.append("## Policy & Runbook Wiki (`wiki_kb/`)")
            for p in sorted((wd / "wiki_kb").glob("*.md")):
                txt = p.read_text(encoding="utf-8", errors="replace")
                headings = [l.strip() for l in txt.splitlines() if l.strip().startswith("#")][:4]
                lines.append(f"- `{p.stem}` ({len(txt)} chars): {' | '.join(headings)}")
        elif pid.startswith("tau2_"):
            fname = "tau2_retail.json" if pid == "tau2_retail" else "tau2_airline.json"
            if (wd / fname).is_file():
                raw = json.loads((wd / fname).read_text(encoding="utf-8"))
                counts = {k: len(v) for k, v in raw.items() if isinstance(v, (dict, list))}
                lines.append(f"## {pid} (`{fname}`): {counts}")
    fm = wd / "files_summary.json"
    if fm.is_file():
        items = json.loads(fm.read_text(encoding="utf-8"))
        if items:
            lines.append("## Local Reference Files (`reference_files/`)")
            for it in items:
                lines.append(f"- `{it['filename']}`: {it.get('contribution', '')[:160]}")
    out_txt = "\n".join(lines) + "\n"
    if args.out:
        Path(args.out).write_text(out_txt, encoding="utf-8")
    else:
        print(out_txt)

def cmd_tools(args: argparse.Namespace) -> None:
    wd = Path(args.world_dir)
    manifest = json.loads((wd / "world_manifest.json").read_text(encoding="utf-8"))
    mode_override = args.saas_mode
    all_sigs: dict[str, list[str]] = {}
    notes: list[str] = []
    for entry in manifest.get("environments") or []:
        pid = entry["plugin_id"]
        cfg = dict(entry.get("config") or {})
        if pid == "automationbench_saas" and mode_override:
            cfg["mode"] = mode_override
        plugin = get_plugin(pid)
        all_sigs[pid] = plugin.list_tool_signatures(cfg)
        n = plugin.state_storage_notes(cfg)
        if n:
            notes.append(n)
    print(json.dumps({"tool_signatures": all_sigs, "storage_notes": notes}, indent=2, ensure_ascii=False))


def cmd_build_mcp_config(args: argparse.Namespace) -> None:
    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    servers: dict[str, Any] = {}
    for entry in manifest.get("environments") or []:
        pid = entry["plugin_id"]
        cfg = dict(entry.get("config") or {})
        if pid == "automationbench_saas" and args.saas_mode:
            cfg["mode"] = args.saas_mode
        plugin = get_plugin(pid)
        servers.update(plugin.build_mcp_server_spec(args.state_mount, cfg))
    out = {"servers": servers}
    if args.out:
        Path(args.out).write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    else:
        print(json.dumps(out, indent=2))


def cmd_gate_check(args: argparse.Namespace) -> None:
    """0.5s Fail-Fast Gate: apply optional patch.py, validate ALL plugins, and assert verify.py FAILS on initial state."""
    task_dir = Path(args.task_dir)
    env_dir = task_dir / "environment"
    verify_py = task_dir / "tests" / "verify.py"
    if not verify_py.is_file():
        raise SystemExit(f"ERROR: missing {verify_py}")

    # Static verify.py safety lints
    vsrc = verify_py.read_text(encoding="utf-8")
    for lineno, line in enumerate(vsrc.splitlines(), 1):
        if line.count(".fetchone()") >= 2:
            raise SystemExit(
                f"ERROR: verify.py line {lineno} calls .fetchone() twice on the same line ({line.strip()!r}). "
                "Assign `row = cur.fetchone()` ONCE before checking `if row:`!"
            )
    # Catch invented ALL_CAPS_UNDERSCORE magic string literals not present in instruction.md or env files
    import re as _re
    instr_txt = (task_dir / "instruction.md").read_text(encoding="utf-8") if (task_dir / "instruction.md").is_file() else ""
    env_corpus = [instr_txt]
    wiki_d = env_dir / "wiki_kb"
    if wiki_d.is_dir():
        for wf in wiki_d.glob("*.md"):
            env_corpus.append(wf.read_text(encoding="utf-8", errors="ignore"))
    ws_f = env_dir / "world_state.json"
    if ws_f.is_file():
        env_corpus.append(ws_f.read_text(encoding="utf-8", errors="ignore"))
    corpus_joined = "\n".join(env_corpus)
    for m in _re.finditer(r"""['"]%?([A-Z][A-Z0-9]*(?:_[A-Z0-9]+){2,})%?['"]""", vsrc):
        tok = m.group(1)
        if len(tok) >= 12 and tok not in corpus_joined:
            raise SystemExit(
                f"ERROR: verify.py asserts hidden ALL_CAPS magic tag {tok!r} that never appears in instruction.md, wiki_kb, or world_state.json! "
                "Check semantic keywords & exact numeric values instead of inventing secret tags."
            )

    patch_py = env_dir / "patch.py"
    if patch_py.is_file():
        runpy.run_path(str(patch_py), run_name="__main__")

    manifest_path = env_dir / "world_manifest.json"
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for entry in manifest.get("environments") or []:
            plugin = get_plugin(entry["plugin_id"])
            ok, msg, _ = plugin.validate_and_digest(env_dir, entry.get("config") or {})
            if not ok:
                raise SystemExit(f"ERROR: plugin {entry['plugin_id']} failed validation after patch: {msg}")

    with tempfile.TemporaryDirectory(prefix="gate-ws-") as td:
        ws = Path(td)
        (ws / "deliveries").mkdir()
        if (env_dir / "reference_files").is_dir():
            shutil.copytree(env_dir / "reference_files", ws / "reference_files")
        proc = subprocess.run(
            [sys.executable, str(verify_py), "--workspace", str(ws), "--env-dir", str(env_dir)],
            capture_output=True, text=True, timeout=60, check=False,
        )
    out = proc.stdout.strip()
    parsed = None
    for line in reversed(out.splitlines()):
        line = line.strip()
        if line.startswith("{") and line.endswith("}"):
            parsed = json.loads(line)
            break
    if parsed is None:
        raise SystemExit(f"ERROR: verify.py did not print JSON (rc={proc.returncode}): stderr={proc.stderr[-800:]} stdout={out[-400:]}")
    for req in ("all_passed", "passed_count", "total_count", "partial_credit"):
        if req not in parsed:
            raise SystemExit(f"ERROR: verify.py JSON missing key {req!r}: {parsed}")
    if parsed["total_count"] < 2:
        raise SystemExit(f"ERROR: verify.py needs >= 2 checks, got {parsed['total_count']}")
    if parsed["all_passed"] is True:
        raise SystemExit(f"ERROR: verify.py ALREADY PASSED on unsolved initial state! {parsed}")
    # Symmetric initial-state check invariant:
    # 1) Negative/untouched/no-duplicate guards MUST already pass on the untouched initial state.
    # 2) Positive mutation checks MUST NOT already pass on the untouched initial state (prevents matching pre-seeded records!).
    neg_markers = (
        "untouched", "unchanged", "not_modified", "preserved", "intact",
        "no_change", "stays_", "remain", "not_created", "not_updated", "not_touched",
        "no_duplicate", "no_extra", "unmodified", "distractor", "ineligible",
    )
    for chk in (parsed.get("checks") or []):
        cname = str(chk.get("name", "")).lower()
        is_neg = cname.startswith("no_") or any(mk in cname for mk in neg_markers)
        if is_neg and not chk.get("passed"):
            # Allow "no_duplicate_*" when it explicitly asserts count == 1 (only valid after mutation)
            if "duplicate" in cname and ("expected 1" in str(chk.get("detail", "")).lower() or "== 1" in str(chk.get("detail", "")).lower()):
                continue
            raise SystemExit(
                f"ERROR: negative/untouched invariant check {chk.get('name')!r} ALREADY FAILED on the unsolved initial state! "
                f"detail={chk.get('detail')!r}. Fix the SQL/state query or baseline!"
            )
        if (not is_neg) and chk.get("passed"):
            raise SystemExit(
                f"ERROR: positive mutation check {chk.get('name')!r} ALREADY PASSED on the unsolved initial state! "
                f"detail={chk.get('detail')!r}. Filter out pre-existing seeded IDs/messages so this check only passes after the solver mutates state!"
            )
    print("GATE_CHECK_OK " + json.dumps(parsed, ensure_ascii=False))


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list-pool").set_defaults(func=cmd_list_pool)

    p_sch = sub.add_parser("schema")
    p_sch.add_argument("plugin_id")
    p_sch.add_argument("--config-json", default="")
    p_sch.set_defaults(func=cmd_schema)

    p_sfm = sub.add_parser("schemas-for-manifest")
    p_sfm.add_argument("manifest")
    p_sfm.set_defaults(func=cmd_schemas_for_manifest)

    p_val = sub.add_parser("validate-world")
    p_val.add_argument("world_dir")
    p_val.set_defaults(func=cmd_validate_world)

    p_wi = sub.add_parser("world-index")
    p_wi.add_argument("world_dir")
    p_wi.add_argument("--out", default="")
    p_wi.set_defaults(func=cmd_world_index)

    p_tl = sub.add_parser("tools")
    p_tl.add_argument("world_dir")
    p_tl.add_argument("--saas-mode", default="")
    p_tl.set_defaults(func=cmd_tools)

    p_mc = sub.add_parser("build-mcp-config")
    p_mc.add_argument("manifest")
    p_mc.add_argument("--state-mount", default="/var/run/mcp_state")
    p_mc.add_argument("--saas-mode", default="")
    p_mc.add_argument("--out", default="")
    p_mc.set_defaults(func=cmd_build_mcp_config)

    p_gc = sub.add_parser("gate-check")
    p_gc.add_argument("task_dir")
    p_gc.set_defaults(func=cmd_gate_check)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
