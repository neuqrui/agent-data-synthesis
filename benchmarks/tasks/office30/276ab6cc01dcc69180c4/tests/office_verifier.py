#!/usr/bin/env python3
"""Programmatic assertion-based verifier for synthesized office deliverables.

Designed to run both inside the synthesis pipeline (oracle / anti-free-credit
checks) and standalone inside exported Harbor task containers.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
import sys
from pathlib import Path
from typing import Any
from zipfile import BadZipFile, ZipFile

OFFICE_ZIP_PARTS = {
    ".xlsx": "xl/workbook.xml",
    ".docx": "word/document.xml",
    ".pptx": "ppt/presentation.xml",
}

NEGATIVE_TYPES = frozenset({"doc_not_contains", "table_column_absent"})

_CURRENCY_RE = re.compile(r"[$£€¥₹¢₩₽]")
_VALID_THOUSANDS_RE = re.compile(r"(?<![\d.])\d{1,3}(?:,\d{3})+(?:\.\d+)?(?!\d)")
_ACCOUNTING_NEG_RE = re.compile(r"\(\s*([$£€¥₹¢₩₽])?\s*(\d{1,3}(?:,\d{3})*(?:\.\d+)?|\d+(?:\.\d+)?)\s*\)")
_NUM_TOKEN_RE = re.compile(r"-?\d+(?:\.\d+)?%?")

_UNITS = (
    (re.compile(r"\btrillions?\b", re.I), "trillion", 1e12),
    (re.compile(r"\bbillions?\b|\bb\b", re.I), "billion", 1e9),
    (re.compile(r"\bmillions?\b|\bm\b", re.I), "million", 1e6),
    (re.compile(r"\bthousands?\b|\bk\b", re.I), "thousand", 1e3),
)


def normalize_text(text: str) -> str:
    text = (
        text.replace("\u00ad", "")
        .replace("\u00a0", " ")
        .replace("\u2011", "-")
        .replace("\u2212", "-")
        .replace("\u2013", "-")
        .replace("\u2014", "-")
        .replace("\u2018", "'")
        .replace("\u2019", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
    )
    text = re.sub(r"-\s*\n\s*", "-", text)
    return re.sub(r"\s+", " ", text).strip()


def normalize_key(text: Any) -> str:
    return re.sub(r"[\s_\-]+", " ", str(text or "").strip().lower()).strip()


def parse_number(value: Any) -> tuple[float | None, bool]:
    """Parse a scalar into (float_value, is_percent). Returns (None, False) if non-numeric."""
    if isinstance(value, bool):
        return None, False
    if isinstance(value, (int, float)):
        if math.isnan(value) or math.isinf(value):
            return None, False
        return float(value), False
    if not isinstance(value, str):
        return None, False
    raw = normalize_text(value)
    if not raw:
        return None, False
    m_acc = _ACCOUNTING_NEG_RE.fullmatch(raw)
    if m_acc:
        raw = "-" + m_acc.group(2)
    raw = _CURRENCY_RE.sub("", raw).strip()
    is_pct = raw.endswith("%")
    if is_pct:
        raw = raw[:-1].strip()
    raw = _VALID_THOUSANDS_RE.sub(lambda m: m.group().replace(",", ""), raw)
    try:
        num = float(raw)
    except ValueError:
        return None, False
    if math.isnan(num) or math.isinf(num):
        return None, False
    return num, is_pct


def numbers_close(
    actual: float,
    expected: float,
    *,
    abs_tol: float = 1e-2,
    rel_tol: float = 0.0,
    actual_pct: bool = False,
    expected_pct: bool = False,
) -> bool:
    candidates = [(actual, expected)]
    # Handle 96.5% vs 0.965 or 96.5 vs 0.965 when one side is marked percent
    if actual_pct != expected_pct:
        if actual_pct:
            candidates.append((actual / 100.0, expected))
        else:
            candidates.append((actual, expected / 100.0))
    for a, e in candidates:
        diff = abs(a - e)
        limit = max(abs_tol, rel_tol * abs(e))
        if diff <= limit + 1e-12:
            return True
    return False


def values_match(actual: Any, expected: Any, *, abs_tol: float = 1e-2, rel_tol: float = 0.0) -> bool:
    a_num, a_pct = parse_number(actual)
    e_num, e_pct = parse_number(expected)
    if a_num is not None and e_num is not None:
        return numbers_close(a_num, e_num, abs_tol=abs_tol, rel_tol=rel_tol, actual_pct=a_pct, expected_pct=e_pct)
    return normalize_text(str(actual or "")).casefold() == normalize_text(str(expected or "")).casefold()


def _contains_guarded(haystack: str, needle: str, *, case_sensitive: bool = False) -> bool:
    """Substring check with numeric/word boundary guards and numeric comma/trailing-zero normalization."""
    def _norm(s: str) -> str:
        s = normalize_text(s)
        if not case_sensitive:
            s = s.lower()
        s = re.sub(r"(\d),(\d)", r"\1\2", s)
        s = re.sub(r"(\.\d*[1-9])0+(?!\d)", r"\1", s)
        return re.sub(r"(\d)\.0+(?!\d)", r"\1", s)

    hay = _norm(haystack)
    ndl = _norm(needle)
    if not ndl:
        return False
    prefix = r"(?<![a-zA-Z0-9])" if ndl[0].isalnum() else ""
    suffix = r"(?!\d|\.\d)" if ndl[-1].isdigit() else (r"(?![a-zA-Z0-9])" if ndl[-1].isalnum() else "")
    flags = 0 if case_sensitive else re.IGNORECASE
    return re.search(prefix + re.escape(ndl) + suffix, hay, flags) is not None


def _detect_unit(context: str) -> tuple[str | None, float]:
    for pattern, name, mult in _UNITS:
        if pattern.search(context):
            return name, mult
    return None, 1.0


def _resolve_file(deliveries: Path, spec: str) -> list[Path]:
    """Resolve an exact relative path or glob pattern safely inside deliveries."""
    base = deliveries.resolve()
    if not base.is_dir():
        return []
    if any(ch in spec for ch in "*?["):
        matches = sorted(p for p in base.glob(spec) if p.is_file() and p.resolve().is_relative_to(base))
        return matches
    candidate = (base / spec).resolve()
    if candidate.is_relative_to(base) and candidate.is_file():
        return [candidate]
    # Fallback: match by basename anywhere under deliveries if unique
    by_name = sorted(p for p in base.rglob(Path(spec).name) if p.is_file() and p.resolve().is_relative_to(base))
    return by_name if len(by_name) == 1 else []


def _check_file_integrity(path: Path) -> str | None:
    ext = path.suffix.lower()
    if ext in OFFICE_ZIP_PARTS:
        try:
            with ZipFile(path) as zf:
                if OFFICE_ZIP_PARTS[ext] not in zf.namelist() or zf.testzip() is not None:
                    return "corrupted Office archive or missing core XML part"
        except (BadZipFile, OSError) as exc:
            return f"invalid Office archive: {exc}"
    elif ext == ".pdf":
        with path.open("rb") as fh:
            head = fh.read(5)
        if head != b"%PDF-":
            return "missing %PDF- signature"
    elif ext in {".csv", ".tsv"}:
        delim = "\t" if ext == ".tsv" else ","
        try:
            with path.open(encoding="utf-8-sig", newline="") as fh:
                rows = list(csv.reader(fh, delimiter=delim, strict=True))
            if not rows or not any(c.strip() for c in rows[0]):
                return "empty CSV or missing header"
        except (csv.Error, UnicodeError, OSError) as exc:
            return f"CSV parse error: {exc}"
    return None


def _select_header_row(raw_rows: list[Any], expected_columns: list[str] | None = None, *, scan_limit: int = 25) -> int | None:
    """Locate the table header row, skipping title/subtitle/metadata banners."""
    candidates: list[tuple[int, list[Any]]] = []
    for i, r in enumerate(raw_rows[:scan_limit]):
        vals = [v for v in r if v is not None and str(v).strip()]
        if vals:
            candidates.append((i, vals))
    if not candidates:
        return next((i for i, r in enumerate(raw_rows) if any(v is not None and str(v).strip() for v in r)), None)

    if expected_columns:
        exp_norms = {normalize_key(c) for c in expected_columns if c and str(c).strip()}
        if exp_norms:
            best_idx = None
            best_hits = 0
            for i, vals in candidates:
                row_norms = {normalize_key(str(v)) for v in vals}
                hits = len(exp_norms & row_norms)
                if hits > best_hits:
                    best_hits = hits
                    best_idx = i
            if best_idx is not None and best_hits >= 1:
                return best_idx

    max_cells = max(len(vals) for _, vals in candidates)
    first_idx, first_vals = candidates[0]
    if len(first_vals) < max_cells and max_cells >= 2:
        for i, vals in candidates:
            str_cnt = sum(1 for v in vals if isinstance(v, str) and len(v.strip()) <= 80)
            if len(vals) >= max(2, int(max_cells * 0.6)) and str_cnt >= len(vals) * 0.6:
                return i
    return first_idx


def read_table(
    path: Path,
    sheet: str | None = None,
    *,
    data_only: bool = True,
    expected_columns: list[str] | None = None,
) -> tuple[list[str], list[dict[str, Any]]]:
    """Read a CSV/TSV/XLSX table into (headers, row_dicts)."""
    ext = path.suffix.lower()
    if ext in {".csv", ".tsv"}:
        delim = "\t" if ext == ".tsv" else ","
        with path.open(encoding="utf-8-sig", newline="") as fh:
            reader = list(csv.reader(fh, delimiter=delim))
        if not reader:
            return [], []
        header_idx = _select_header_row(reader, expected_columns=expected_columns)
        if header_idx is None:
            return [], []
        headers = [str(c).strip() for c in reader[header_idx]]
        rows = []
        for raw in reader[header_idx + 1 :]:
            if not any(str(c).strip() for c in raw):
                continue
            row = {headers[i]: (raw[i] if i < len(raw) else "") for i in range(len(headers)) if headers[i]}
            rows.append(row)
        return [h for h in headers if h], rows
    if ext == ".xlsx":
        from openpyxl import load_workbook

        wb = load_workbook(path, read_only=True, data_only=data_only)
        try:
            if sheet:
                if sheet in wb.sheetnames:
                    ws = wb[sheet]
                else:
                    match = next((s for s in wb.sheetnames if normalize_key(s) == normalize_key(sheet)), None)
                    if match is None:
                        raise ValueError(f"sheet {sheet!r} not found in {wb.sheetnames}")
                    ws = wb[match]
            else:
                ws = wb[wb.sheetnames[0]]
            raw_rows = list(ws.iter_rows(values_only=True))
            header_idx = _select_header_row(raw_rows, expected_columns=expected_columns)
            if header_idx is None:
                return [], []
            headers = [str(v).strip() if v is not None else "" for v in raw_rows[header_idx]]
            rows = []
            for raw in raw_rows[header_idx + 1 :]:
                if not any(v is not None and str(v).strip() for v in raw):
                    continue
                row = {headers[i]: (raw[i] if i < len(raw) else None) for i in range(len(headers)) if headers[i]}
                rows.append(row)
            return [h for h in headers if h], rows
        finally:
            wb.close()
    raise ValueError(f"unsupported table format: {path.suffix}")


def _resolve_column(headers: list[str], target: str) -> str | None:
    if target in headers:
        return target
    norm = normalize_key(target)
    for h in headers:
        if normalize_key(h) == norm:
            return h
    return None


def extract_document_text(path: Path) -> str:
    """Extract normalized plain text from DOCX, PDF, PPTX, XLSX, CSV, MD, or TXT."""
    ext = path.suffix.lower()
    if ext in {".md", ".txt", ".csv", ".tsv", ".json", ".py", ".sh", ".sql", ".yaml", ".yml", ".xml", ".html", ".rst"}:
        return path.read_text(encoding="utf-8", errors="replace")
    if ext == ".docx":
        try:
            from docx import Document

            doc = Document(path)
            chunks = [p.text for p in doc.paragraphs if p.text.strip()]
            for table in doc.tables:
                for row in table.rows:
                    cells = [c.text.strip() for c in row.cells if c.text.strip()]
                    if cells:
                        chunks.append(" | ".join(cells))
            return "\n".join(chunks)
        except ImportError:
            from xml.etree import ElementTree as ET

            with ZipFile(path) as zf:
                root = ET.fromstring(zf.read("word/document.xml"))
            ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
            chunks = []
            for p in root.findall(".//w:p", ns):
                txt = "".join(n.text or "" for n in p.findall(".//w:t", ns))
                if txt.strip():
                    chunks.append(txt.strip())
            return "\n".join(chunks)
    if ext == ".pptx":
        try:
            from pptx import Presentation

            prs = Presentation(path)
            chunks = []
            for slide in prs.slides:
                for shape in slide.shapes:
                    if shape.has_text_frame:
                        chunks.append(shape.text_frame.text)
                    if shape.has_table:
                        for row in shape.table.rows:
                            chunks.append(" | ".join(c.text.strip() for c in row.cells))
            return "\n".join(chunks)
        except ImportError:
            from xml.etree import ElementTree as ET

            chunks = []
            with ZipFile(path) as zf:
                slides = sorted(
                    (n for n in zf.namelist() if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)),
                    key=lambda n: int(re.search(r"(\d+)\.xml$", n)[1]),
                )
                for name in slides:
                    root = ET.fromstring(zf.read(name))
                    texts = [el.text for el in root.iter() if el.tag.rsplit("}", 1)[-1] == "t" and el.text]
                    if texts:
                        chunks.append(" ".join(texts))
            return "\n".join(chunks)
    if ext == ".pdf":
        import fitz  # pymupdf

        doc = fitz.open(path)
        try:
            return "\n".join(page.get_text("text") for page in doc)
        finally:
            doc.close()
    if ext == ".xlsx":
        from openpyxl import load_workbook

        wb = load_workbook(path, read_only=True, data_only=True)
        try:
            chunks = []
            for ws in wb:
                chunks.append(f"=== {ws.title} ===")
                for row in ws.iter_rows(values_only=True):
                    vals = [str(v) for v in row if v is not None]
                    if vals:
                        chunks.append(" | ".join(vals))
            return "\n".join(chunks)
        finally:
            wb.close()
    raise ValueError(f"unsupported document format: {path.suffix}")


def _filter_rows(headers: list[str], rows: list[dict[str, Any]], where: dict[str, Any], abs_tol: float, rel_tol: float) -> list[dict[str, Any]]:
    col_map = {}
    for k in where:
        resolved = _resolve_column(headers, k)
        if resolved is None:
            return []
        col_map[k] = resolved
    matched = []
    for row in rows:
        if all(values_match(row.get(col_map[k]), v, abs_tol=abs_tol, rel_tol=rel_tol) for k, v in where.items()):
            matched.append(row)
    return matched


def is_negative_assertion(spec: dict[str, Any]) -> bool:
    if isinstance(spec.get("negative"), bool):
        return spec["negative"]
    return spec.get("type") in NEGATIVE_TYPES


def check_assertion(deliveries: Path, spec: dict[str, Any]) -> tuple[bool, str]:
    atype = spec.get("type")
    abs_tol = float(spec.get("abs_tol", 1e-2))
    rel_tol = float(spec.get("rel_tol", 0.0))

    if atype == "file_exists":
        matches = _resolve_file(deliveries, spec["path"])
        if not matches:
            return False, f"file not found: {spec['path']}"
        target = matches[0]
        min_bytes = int(spec.get("min_bytes", 1))
        if target.stat().st_size < min_bytes:
            return False, f"{target.name} size {target.stat().st_size} < {min_bytes}"
        if spec.get("valid_format", True):
            err = _check_file_integrity(target)
            if err:
                return False, f"{target.name}: {err}"
        return True, f"found {target.relative_to(deliveries.resolve())}"

    if atype == "table_shape":
        matches = _resolve_file(deliveries, spec["file"])
        if not matches:
            return False, f"table file not found: {spec['file']}"
        headers, rows = read_table(
            matches[0],
            spec.get("sheet"),
            expected_columns=list(spec.get("required_columns", [])),
        )
        if "exact_rows" in spec and len(rows) != int(spec["exact_rows"]):
            return False, f"expected {spec['exact_rows']} rows, got {len(rows)}"
        if "min_rows" in spec and len(rows) < int(spec["min_rows"]):
            return False, f"expected >= {spec['min_rows']} rows, got {len(rows)}"
        if "max_rows" in spec and len(rows) > int(spec["max_rows"]):
            return False, f"expected <= {spec['max_rows']} rows, got {len(rows)}"
        missing_cols = [c for c in spec.get("required_columns", []) if _resolve_column(headers, c) is None]
        if missing_cols:
            return False, f"missing columns {missing_cols}; found {headers}"
        forbidden_hit = [c for c in spec.get("forbidden_columns", []) if _resolve_column(headers, c) is not None]
        if forbidden_hit:
            return False, f"forbidden columns present: {forbidden_hit}"
        return True, f"{len(rows)} rows, {len(headers)} cols"

    if atype == "table_column_absent":
        matches = _resolve_file(deliveries, spec["file"])
        if not matches:
            return True, "table file absent (negative guard vacuously holds)"
        headers, _ = read_table(matches[0], spec.get("sheet"))
        norm_headers = [normalize_key(h) for h in headers]
        for pat in spec.get("patterns", []):
            norm_pat = normalize_key(pat)
            if any(norm_pat in h for h in norm_headers):
                return False, f"forbidden column matching {pat!r} found in {headers}"
        return True, "no forbidden columns found"

    if atype == "table_row_matches":
        matches = _resolve_file(deliveries, spec["file"])
        if not matches:
            return False, f"table file not found: {spec['file']}"
        hint_cols = list((spec.get("where") or {}).keys()) + list((spec.get("expected") or {}).keys())
        headers, rows = read_table(matches[0], spec.get("sheet"), expected_columns=hint_cols)
        found = _filter_rows(headers, rows, spec["where"], abs_tol, rel_tol)
        if not found:
            return False, f"no row matched where={spec['where']}"
        row = found[0]
        mismatches = []
        for col, exp in spec["expected"].items():
            resolved = _resolve_column(headers, col)
            if resolved is None:
                mismatches.append(f"missing column {col!r}")
                continue
            actual = row.get(resolved)
            if not values_match(actual, exp, abs_tol=abs_tol, rel_tol=rel_tol):
                mismatches.append(f"{col}: actual={actual!r} != expected={exp!r}")
        if mismatches:
            return False, "; ".join(mismatches)
        return True, f"row {spec['where']} matched all {len(spec['expected'])} fields"

    if atype == "table_column_aggregate":
        matches = _resolve_file(deliveries, spec["file"])
        if not matches:
            return False, f"table file not found: {spec['file']}"
        hint_cols = list((spec.get("where") or {}).keys()) + ([spec["column"]] if spec.get("column") else [])
        headers, rows = read_table(matches[0], spec.get("sheet"), expected_columns=hint_cols)
        subset = _filter_rows(headers, rows, spec["where"], abs_tol, rel_tol) if spec.get("where") else rows
        op = spec["op"]
        if op in {"count", "count_where"}:
            actual_val = float(len(subset))
        else:
            col = _resolve_column(headers, spec["column"])
            if col is None:
                return False, f"column {spec['column']!r} not found in {headers}"
            nums = []
            for r in subset:
                n, _ = parse_number(r.get(col))
                if n is not None:
                    nums.append(n)
            if not nums:
                return False, f"no numeric values in column {col!r}"
            if op == "sum":
                actual_val = sum(nums)
            elif op == "mean":
                actual_val = sum(nums) / len(nums)
            elif op == "min":
                actual_val = min(nums)
            elif op == "max":
                actual_val = max(nums)
            else:
                return False, f"unknown aggregate op {op!r}"
        exp_num, exp_pct = parse_number(spec["expected"])
        if exp_num is None:
            return False, f"non-numeric expected aggregate: {spec['expected']!r}"
        ok = numbers_close(actual_val, exp_num, abs_tol=abs_tol, rel_tol=rel_tol, expected_pct=exp_pct)
        return ok, f"{op}={actual_val:.4f} vs expected={exp_num}"

    if atype == "xlsx_formula_present":
        matches = _resolve_file(deliveries, spec["file"])
        if not matches:
            return False, f"xlsx file not found: {spec['file']}"
        from openpyxl import load_workbook

        wb = load_workbook(matches[0], read_only=True, data_only=False)
        try:
            sheet = spec.get("sheet")
            ws = wb[sheet] if sheet and sheet in wb.sheetnames else wb[wb.sheetnames[0]]
            min_count = int(spec.get("min_formula_cells", 1))
            target_cell = spec.get("cell")
            if target_cell:
                val = ws[target_cell].value
                ok = isinstance(val, str) and val.startswith("=")
                return ok, f"cell {target_cell}={val!r}"
            count = 0
            for row in ws.iter_rows(values_only=True):
                for val in row:
                    if isinstance(val, str) and val.startswith("="):
                        count += 1
            return count >= min_count, f"found {count} formula cells (min {min_count})"
        finally:
            wb.close()

    if atype == "doc_contains_all":
        matches = _resolve_file(deliveries, spec["file"])
        if not matches:
            return False, f"document not found: {spec['file']}"
        text = extract_document_text(matches[0])
        norm_text = normalize_text(text)
        use_regex = bool(spec.get("regex", False))
        case_sens = bool(spec.get("case_sensitive", False))
        flags = 0 if case_sens else re.IGNORECASE
        missing = []
        for pat in spec["patterns"]:
            if use_regex:
                hit = (re.search(pat, text, flags) is not None) or (re.search(pat, norm_text, flags) is not None)
            else:
                hit = _contains_guarded(text, pat, case_sensitive=case_sens)
            if not hit:
                missing.append(pat)
        if missing:
            return False, f"missing patterns: {missing}"
        return True, f"all {len(spec['patterns'])} patterns found"

    if atype == "doc_contains_metric":
        matches = _resolve_file(deliveries, spec["file"])
        if not matches:
            return False, f"document not found: {spec['file']}"
        raw_text = normalize_text(extract_document_text(matches[0]))
        text_norm = _VALID_THOUSANDS_RE.sub(lambda m: m.group().replace(",", ""), raw_text)
        text_norm = _ACCOUNTING_NEG_RE.sub(r"-\2", text_norm)
        exp_val, exp_pct = parse_number(spec["value"])
        if exp_val is None:
            return False, f"invalid expected metric value: {spec['value']!r}"
        exp_unit = spec.get("unit")
        keywords = [k.lower() for k in spec.get("near_keywords", [])]
        window = int(spec.get("window", 180))

        for m in _NUM_TOKEN_RE.finditer(text_norm):
            tok = m.group()
            a_pct = tok.endswith("%")
            try:
                a_val = float(tok.rstrip("%"))
            except ValueError:
                continue
            if not numbers_close(a_val, exp_val, abs_tol=abs_tol, rel_tol=rel_tol, actual_pct=a_pct, expected_pct=exp_pct):
                continue
            ctx_small = text_norm[max(0, m.start() - 25) : min(len(text_norm), m.end() + 25)]
            if exp_unit:
                det_unit, _ = _detect_unit(ctx_small)
                if det_unit != exp_unit.lower():
                    continue
            if keywords:
                ctx_win = text_norm[max(0, m.start() - window) : min(len(text_norm), m.end() + window)].lower()
                ctx_norm = normalize_key(ctx_win)
                if not all((kw in ctx_win) or (normalize_key(kw) in ctx_norm) for kw in keywords):
                    continue
            return True, f"matched {tok} near {keywords or 'document'}"
        return False, f"metric {spec['value']} (unit={exp_unit}, keywords={keywords}) not found"

    if atype == "doc_not_contains":
        file_spec = spec.get("file", "*")
        if file_spec == "*":
            base = deliveries.resolve()
            targets = sorted(p for p in base.rglob("*") if p.is_file()) if base.is_dir() else []
        else:
            targets = _resolve_file(deliveries, file_spec)
        if not targets:
            return True, "no target file to violate negative guard"
        use_regex = bool(spec.get("regex", False))
        case_sens = bool(spec.get("case_sensitive", False))
        flags = 0 if case_sens else re.IGNORECASE
        violations = []
        for path in targets:
            try:
                text = extract_document_text(path)
            except Exception:
                continue
            norm_text = normalize_text(text)
            for pat in spec["patterns"]:
                if use_regex:
                    hit = (re.search(pat, text, flags) is not None) or (re.search(pat, norm_text, flags) is not None)
                else:
                    hit = _contains_guarded(text, pat, case_sensitive=case_sens)
                if hit:
                    violations.append(f"{path.name}: matched forbidden {pat!r}")
        if violations:
            return False, "; ".join(violations[:5])
        return True, "no forbidden patterns found"

    if atype == "doc_sections_in_order":
        matches = _resolve_file(deliveries, spec["file"])
        if not matches:
            return False, f"document not found: {spec['file']}"
        text = normalize_text(extract_document_text(matches[0])).lower()
        pos = -1
        for sec in spec["sections"]:
            idx = text.find(normalize_text(sec).lower(), pos + 1)
            if idx < 0:
                return False, f"section {sec!r} missing or out of order"
            pos = idx
        return True, f"all {len(spec['sections'])} sections present in order"

    if atype == "cross_file_reconciles":
        doc_matches = _resolve_file(deliveries, spec["doc_file"])
        tbl_matches = _resolve_file(deliveries, spec["table_file"])
        if not doc_matches or not tbl_matches:
            return False, f"missing doc ({spec['doc_file']}) or table ({spec['table_file']})"
        hint_cols = list((spec.get("where") or {}).keys()) + ([spec["column"]] if spec.get("column") else [])
        headers, rows = read_table(tbl_matches[0], spec.get("sheet"), expected_columns=hint_cols)
        found = _filter_rows(headers, rows, spec["where"], abs_tol, rel_tol)
        if not found:
            return False, f"no table row matched {spec['where']}"
        col = _resolve_column(headers, spec["column"])
        if col is None:
            return False, f"column {spec['column']!r} missing"
        val = found[0].get(col)
        return check_assertion(
            deliveries,
            {
                "type": "doc_contains_metric",
                "file": spec["doc_file"],
                "value": val,
                "abs_tol": abs_tol,
                "rel_tol": rel_tol,
                "near_keywords": spec.get("near_keywords", []),
            },
        )

    raise ValueError(f"unknown assertion type: {atype!r}")


SUPPORTED_TYPES = frozenset({
    "file_exists",
    "table_shape",
    "table_column_absent",
    "table_row_matches",
    "table_column_aggregate",
    "xlsx_formula_present",
    "doc_contains_all",
    "doc_contains_metric",
    "doc_not_contains",
    "doc_sections_in_order",
    "cross_file_reconciles",
})


def validate_assertions_spec(data: Any) -> list[str]:
    """Validate assertions.json schema; return list of human-readable errors."""
    errors: list[str] = []
    if not isinstance(data, dict) or not isinstance(data.get("assertions"), list):
        return ["assertions.json must be a JSON object with an 'assertions' array"]
    assertions = data["assertions"]
    if not assertions:
        return ["assertions.json must contain at least one assertion"]
    ids: set[str] = set()
    positive_count = 0
    for idx, item in enumerate(assertions):
        if not isinstance(item, dict):
            errors.append(f"assertion[{idx}] must be an object")
            continue
        aid = item.get("id")
        if not isinstance(aid, str) or not aid.strip() or aid in ids:
            errors.append(f"assertion[{idx}] needs a unique nonempty string 'id'")
        else:
            ids.add(aid)
        atype = item.get("type")
        if atype not in SUPPORTED_TYPES:
            errors.append(f"assertion {aid or idx}: unsupported type {atype!r}")
            continue
        weight = item.get("weight", 1)
        if not isinstance(weight, (int, float)) or isinstance(weight, bool) or weight <= 0:
            errors.append(f"assertion {aid}: weight must be a positive number")
        if not is_negative_assertion(item):
            positive_count += 1
        # Check required fields per type
        required_map = {
            "file_exists": ("path",),
            "table_shape": ("file",),
            "table_column_absent": ("file", "patterns"),
            "table_row_matches": ("file", "where", "expected"),
            "table_column_aggregate": ("file", "op", "expected"),
            "xlsx_formula_present": ("file",),
            "doc_contains_all": ("file", "patterns"),
            "doc_contains_metric": ("file", "value"),
            "doc_not_contains": ("patterns",),
            "doc_sections_in_order": ("file", "sections"),
            "cross_file_reconciles": ("doc_file", "table_file", "where", "column"),
        }
        for req in required_map[atype]:
            if req not in item:
                errors.append(f"assertion {aid} ({atype}): missing required field {req!r}")
    if positive_count == 0:
        errors.append("assertions.json must contain at least one positive assertion")
    return errors


def verify_deliveries(spec: dict[str, Any], deliveries: Path) -> dict[str, Any]:
    """Evaluate all assertions against a deliveries directory."""
    errors = validate_assertions_spec(spec)
    if errors:
        raise ValueError("Invalid assertions spec: " + "; ".join(errors))

    results = []
    pos_total = 0.0
    pos_earned = 0.0
    neg_total = 0.0
    neg_failed_penalty = 0.0
    all_neg_passed = True

    for item in spec["assertions"]:
        weight = float(item.get("weight", 1.0))
        negative = is_negative_assertion(item)
        try:
            passed, detail = check_assertion(deliveries, item)
        except Exception as exc:
            passed, detail = False, f"error: {type(exc).__name__}: {exc}"
        results.append({
            "id": item["id"],
            "type": item["type"],
            "weight": weight,
            "negative": negative,
            "passed": passed,
            "description": item.get("description", ""),
            "detail": detail,
        })
        if negative:
            neg_total += weight
            if not passed:
                all_neg_passed = False
                neg_failed_penalty += weight
        else:
            pos_total += weight
            if passed:
                pos_earned += weight

    # Negative assertions never award free credit if zero positive assertions passed.
    if pos_total <= 0 or pos_earned <= 0:
        net_score = 0.0
    else:
        net_score = max(0.0, pos_earned - neg_failed_penalty) / pos_total

    all_passed = (pos_total > 0 and pos_earned == pos_total and all_neg_passed)
    return {
        "partial_credit": round(net_score, 4),
        "all_passed": all_passed,
        "positive_earned": pos_earned,
        "positive_total": pos_total,
        "negative_penalty": neg_failed_penalty,
        "negative_total": neg_total,
        "passed_count": sum(1 for r in results if r["passed"]),
        "total_count": len(results),
        "results": results,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assertions", type=Path, required=True, help="Path to assertions.json")
    parser.add_argument("--deliveries", type=Path, required=True, help="Directory containing delivered artifacts")
    parser.add_argument("--json-out", type=Path, help="Optional path to write verification report JSON")
    parser.add_argument("--threshold", type=float, default=1.0, help="Minimum partial_credit for exit code 0 (default 1.0)")
    args = parser.parse_args(argv)

    spec = json.loads(args.assertions.read_text(encoding="utf-8"))
    report = verify_deliveries(spec, args.deliveries)
    encoded = json.dumps(report, indent=2, ensure_ascii=False)
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(encoded + "\n", encoding="utf-8")
    print(encoded)
    ok = report["all_passed"] if args.threshold >= 1.0 else (report["partial_credit"] >= args.threshold)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
