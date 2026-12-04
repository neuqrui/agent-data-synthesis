#!/usr/bin/env python3
"""Deterministically retrieve relevant real seed files for a company world (zero LLM calls)."""

from __future__ import annotations

import argparse
import json
import math
import re
import shutil
from collections import Counter
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
PACKAGES_JSONL = REPO_ROOT / "datasets" / "seed-screen" / "source_packages.jsonl"

ALLOWED_EXTS = {".csv", ".tsv", ".xlsx", ".xls", ".ods", ".pdf", ".md", ".txt", ".json", ".xml", ".docx"}
BLOCKED_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".pptx", ".ppt", ".mp4", ".mp3", ".zip"}
TOKEN_RE = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> list[str]:
    return [t for t in TOKEN_RE.findall((text or "").lower()) if len(t) >= 2]


def load_approved_packages(jsonl_path: Path = PACKAGES_JSONL) -> list[dict[str, Any]]:
    pkgs: list[dict[str, Any]] = []
    if not jsonl_path.is_file():
        return pkgs
    with jsonl_path.open(encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            row = json.loads(line)
            if row.get("status") != "approved" or not row.get("standalone_viable"):
                continue
            files = row.get("files") or []
            good_files = []
            for f in files:
                name = str(f.get("name") or "")
                ext = Path(name).suffix.lower()
                if ext not in ALLOWED_EXTS or ext in BLOCKED_EXTS:
                    continue
                lp = f.get("local_path")
                if not lp:
                    continue
                abs_path = (jsonl_path.parent / lp).resolve()
                if abs_path.is_file() and abs_path.stat().st_size <= 8 * 1024 * 1024:
                    good_files.append({**f, "_abs_path": str(abs_path)})
            if good_files:
                pkgs.append({**row, "_good_files": good_files})
    return pkgs


def score_package(pkg: dict[str, Any], domain_tags: set[str], query_tokens: set[str]) -> float:
    score = 0.0
    dom = str(pkg.get("domain") or "").lower()
    if dom in domain_tags:
        score += 4.0
    elif any(dt in dom or dom in dt for dt in domain_tags):
        score += 2.0

    text_parts = [dom, str(pkg.get("use") or "")]
    for f in pkg["_good_files"]:
        text_parts.append(str(f.get("name") or ""))
        text_parts.append(str(f.get("contribution") or ""))
    doc_counts = Counter(tokenize(" ".join(text_parts)))
    for qt in query_tokens:
        if qt in doc_counts:
            score += 1.0 + math.log1p(doc_counts[qt])

    # Prefer multi-file numeric/tabular bundles (ideal for OfficeQA-Pro style cross-file analysis)
    exts = {Path(str(f.get("name") or "")).suffix.lower() for f in pkg["_good_files"]}
    if exts & {".csv", ".xlsx", ".xls", ".json"}:
        score += 2.5
    if len(pkg["_good_files"]) >= 2:
        # multi-file numeric bundle bonus
        score += 3.0
    if any(any(ch.isdigit() for ch in str(c.get("quote") or "")) for f in pkg["_good_files"] for c in (f.get("citations") or [])):
        score += 1.5
    return score


def retrieve_for_world(
    profile: dict[str, Any],
    dest_dir: Path,
    *,
    max_files: int = 4,
    used_pkg_ids: set[str] | None = None,
    packages: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    if packages is None:
        packages = load_approved_packages()
    if not packages:
        return []

    domain_tags = {str(d).lower() for d in profile.get("domain_tags", [])}
    query_tokens = set(tokenize(
        " ".join(
            [str(profile.get("industry", ""))]
            + [str(k) for k in profile.get("keywords", [])]
            + [str(d) for d in profile.get("domain_tags", [])]
        )
    ))

    scored = []
    for pkg in packages:
        if used_pkg_ids and pkg["id"] in used_pkg_ids:
            continue
        sc = score_package(pkg, domain_tags, query_tokens)
        if sc > 0:
            scored.append((sc, pkg))
    if not scored:
        # Fallback: pick diverse multi-file numeric packages hashed by world_id so every company has real docs
        import hashlib
        wid_hash = int(hashlib.md5(str(profile.get("world_id", "")).encode()).hexdigest()[:8], 16)
        fallback = [p for p in packages if not (used_pkg_ids and p["id"] in used_pkg_ids)]
        fallback.sort(key=lambda p: (-len(p["_good_files"]), (hash(p["id"]) ^ wid_hash)))
        scored = [(1.0, p) for p in fallback[:12]]
    scored.sort(key=lambda x: (-x[0], x[1]["id"]))

    dest_dir.mkdir(parents=True, exist_ok=True)
    selected_meta: list[dict[str, Any]] = []
    used_names: set[str] = set()

    for sc, pkg in scored[:12]:
        if len(selected_meta) >= max_files:
            break
        if used_pkg_ids is not None:
            used_pkg_ids.add(pkg["id"])
        for f in pkg["_good_files"]:
            if len(selected_meta) >= max_files:
                break
            raw_name = Path(str(f["name"])).name
            safe_name = re.sub(r"[^A-Za-z0-9._-]+", "_", raw_name)
            if safe_name in used_names:
                stem = Path(safe_name).stem
                suf = Path(safe_name).suffix
                safe_name = f"{stem}_{len(used_names)}{suf}"
            used_names.add(safe_name)
            src = Path(f["_abs_path"])
            dst = dest_dir / safe_name
            shutil.copy2(src, dst)
            quotes = [
                str(c.get("quote") or "")[:300]
                for c in (f.get("citations") or [])[:2]
                if c.get("quote")
            ]
            selected_meta.append(
                {
                    "filename": safe_name,
                    "source_package_id": pkg["id"],
                    "domain": pkg.get("domain"),
                    "size_bytes": dst.stat().st_size,
                    "contribution": str(f.get("contribution") or "")[:350],
                    "excerpts": quotes,
                }
            )
    return selected_meta


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profiles", type=Path, default=Path(__file__).parent / "company_profiles.yaml")
    parser.add_argument("--world-id", required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--max-files", type=int, default=4)
    args = parser.parse_args()

    cfg = yaml.safe_load(args.profiles.read_text(encoding="utf-8"))
    prof = next((w for w in cfg["worlds"] if w["world_id"] == args.world_id), None)
    if prof is None:
        raise SystemExit(f"Unknown world_id: {args.world_id}")
    meta = retrieve_for_world(prof, args.out_dir, max_files=args.max_files)
    print(json.dumps(meta, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
