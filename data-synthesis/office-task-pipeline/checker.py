"""Deterministic checks for a Writer's task package and its review report."""

from __future__ import annotations

import csv
import json
import re
import tempfile
from datetime import date
from pathlib import Path
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile, ZipFile

from office_verifier import validate_assertions_spec, verify_deliveries


AREAS = ("inputs", "solvability", "delivery", "scoring", "leakage")
OFFICE_PARTS = {
    ".xlsx": "xl/workbook.xml",
    ".docx": "word/document.xml",
    ".pptx": "ppt/presentation.xml",
}
REFERENCE = re.compile(r"(?<![\w/])(?:\./)?reference_files/([^\s`'\"<>),;]+)")
SECTION_POINTS = re.compile(r"^#{1,6}\s+.*?\((\d+)\s+(?:points?|pts)\)\s*$", re.I)
TOTAL_POINTS = re.compile(
    r"(?:\bTotal\s+(?:points|positive)\s*[:=]\s*(\d+)\b|\bTotal:\s*(\d+)\s+(?:points?|pts)\b)",
    re.I | re.M,
)
BULLET_ITEM_POINTS = re.compile(r"^\s*[-*]\s+[A-Z]\d+\s*\((\d+)\)")
INLINE_ITEM_END_POINTS = re.compile(r"\((\d+)\)\s*\.?\s*$")
ITEM_START = re.compile(r"^\s*(?:[-*]\s+)?[A-Z]\d+[.\s(]")


def _rubric_discrepancies(rubric: str) -> list[str]:
    discrepancies = []
    declared_match = TOTAL_POINTS.search(rubric)
    declared_total = int(declared_match.group(1) or declared_match.group(2)) if declared_match else None
    table_total = 0
    prose_total = 0
    heading = ""
    in_penalties = False
    cells_for_section: list[int] = []
    prose_for_section: list[int] = []
    weight_column = None

    def compare_section() -> None:
        match = SECTION_POINTS.fullmatch(heading)
        items = cells_for_section or prose_for_section
        if match and items and sum(items) != int(match[1]):
            discrepancies.append(
                f"{heading.lstrip('# ')} declares {match[1]} points, "
                f"but its scored items sum to {sum(items)}."
            )

    current_item_pts: int | None = None
    in_prose_item = False
    for line in rubric.splitlines():
        if line.startswith("#"):
            if in_prose_item and current_item_pts is not None:
                prose_for_section.append(current_item_pts)
                prose_total += current_item_pts
            in_prose_item, current_item_pts = False, None
            compare_section()
            heading = line.strip()
            in_penalties = "penalt" in heading.casefold()
            cells_for_section, prose_for_section, weight_column = [], [], None
        elif line.startswith("|") and line.rstrip().endswith("|"):
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            for i, cell in enumerate(cells):
                if cell.casefold() in {"points", "weight"}:
                    weight_column = i
                    break
            else:
                if weight_column is not None and len(cells) > weight_column:
                    value = cells[weight_column]
                    if value.isdecimal() and not in_penalties:
                        cells_for_section.append(int(value))
                        table_total += int(value)
        else:
            weight_column = None
            if in_penalties:
                continue
            m_bullet = BULLET_ITEM_POINTS.match(line)
            if m_bullet:
                if in_prose_item and current_item_pts is not None:
                    prose_for_section.append(current_item_pts)
                    prose_total += current_item_pts
                pts = int(m_bullet.group(1))
                prose_for_section.append(pts)
                prose_total += pts
                in_prose_item, current_item_pts = False, None
                continue
            if ITEM_START.match(line):
                if in_prose_item and current_item_pts is not None:
                    prose_for_section.append(current_item_pts)
                    prose_total += current_item_pts
                in_prose_item, current_item_pts = True, None
            if in_prose_item:
                m_end = INLINE_ITEM_END_POINTS.search(line)
                if m_end:
                    current_item_pts = int(m_end.group(1))
                elif not line.strip():
                    if current_item_pts is not None:
                        prose_for_section.append(current_item_pts)
                        prose_total += current_item_pts
                    in_prose_item, current_item_pts = False, None
    if in_prose_item and current_item_pts is not None:
        prose_for_section.append(current_item_pts)
        prose_total += current_item_pts
    compare_section()
    observed_total = table_total or prose_total
    if declared_total is not None and observed_total and declared_total != observed_total:
        discrepancies.append(
            f"Declared total is {declared_total}, but scored items sum to {observed_total}."
        )
    return discrepancies


def _looks_like_date(value: object) -> bool:
    return isinstance(value, date) or (
        isinstance(value, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}(?:[ T].*)?", value) is not None
    )


def _shifted_visit_rows(path: Path) -> list[str]:
    """Flag a narrow, high-confidence signature of the previous XLSX regression."""
    from openpyxl import load_workbook

    messages = []
    wb = load_workbook(path, read_only=True, data_only=True)
    try:
        for sheet in wb:
            rows = sheet.values
            headers = [str(value or "").upper() for value in next(rows, ())]
            for subject, visit, visit_date in (
                ("PATIENT_ID", "VISIT_NUM", "VISIT_DATE"),
                ("SUBJECT_ID", "VISIT_NUMBER", "APPOINTMENT_DATE"),
                ("PT_ID", "VST_NO", "VST_DT"),
            ):
                if headers[:3] != [subject, visit, visit_date]:
                    continue
                shifted = [
                    index
                    for index, row in enumerate(rows, start=2)
                    if isinstance(row[0], int)
                    and _looks_like_date(row[1])
                    and not _looks_like_date(row[2])
                    and row[len(headers) - 1] is None
                ]
                if shifted:
                    messages.append(
                        f"{sheet.title}: rows {', '.join(map(str, shifted))} look shifted left; "
                        f"{subject} contains visit numbers and {visit} contains dates."
                    )
                break
    finally:
        wb.close()
    return messages


def static_findings(outputs: Path) -> list[dict[str, str]]:
    findings = []

    def add(area: str, evidence: str, change: str) -> None:
        findings.append({"area": area, "severity": "blocking", "evidence": evidence, "change": change})

    refs = outputs / "reference_files"
    for path in sorted(outputs.rglob("*")):
        if path.is_symlink():
            add("leakage", f"{path.relative_to(outputs)} is a symlink.", "Replace it with an explicit file or directory.")
    if findings:
        return findings

    rubric = (outputs / "rubric.md").read_text(encoding="utf-8")
    for discrepancy in _rubric_discrepancies(rubric):
        add("scoring", f"rubric.md: {discrepancy}", "Reconcile the declared points with the scored rows.")

    for name in ("prompt.md", "deliverable_shape.md"):
        text = (outputs / name).read_text(encoding="utf-8")
        for cited in sorted(set(REFERENCE.findall(text))):
            target = (refs / cited).resolve()
            if not target.is_relative_to(refs.resolve()):
                add("leakage", f"{name} refers outside reference_files via {cited}.",
                    "Reference only files in the public attachment directory.")
            elif not target.is_file():
                add("inputs", f"{name} refers to missing reference_files/{cited}.",
                    "Add the public attachment or correct its path.")

    # Review actual exported bytes, not filenames or the Writer's descriptions.
    for directory in (refs, outputs / "completed_work"):
        for path in sorted(directory.rglob("*")):
            if not path.is_file():
                continue
            label = str(path.relative_to(outputs))
            extension = path.suffix.lower()
            try:
                if extension in OFFICE_PARTS:
                    with ZipFile(path) as archive:
                        if OFFICE_PARTS[extension] not in archive.namelist() or archive.testzip() is not None:
                            raise ValueError("missing Office document part or failed ZIP integrity check")
                if directory == refs and extension == ".xlsx":
                    for message in _shifted_visit_rows(path):
                        add("inputs", f"{label}: {message}", "Regenerate each row with its subject ID in column A.")
                if extension == ".csv":
                    with path.open(encoding="utf-8-sig", newline="") as handle:
                        rows = csv.reader(handle, strict=True)
                        header = next(rows, [])
                        if not any(cell.strip() for cell in header):
                            raise ValueError("missing CSV header")
                        for row in rows:
                            if row and len(row) != len(header):
                                raise ValueError(f"record ending at line {rows.line_num} has {len(row)} fields, expected {len(header)}")
            except ImportError as exc:
                raise RuntimeError("Checker requires openpyxl to inspect XLSX; use the pipeline .venv interpreter.") from exc
            except (BadZipFile, csv.Error, UnicodeError, OSError, KeyError, ParseError, ValueError) as exc:
                add("inputs", f"{label}: {exc}", "Regenerate the attachment and ensure its rows can be parsed.")

    assertions_path = outputs / "assertions.json"
    if assertions_path.is_file():
        try:
            spec_data = json.loads(assertions_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            add("scoring", f"assertions.json: invalid JSON ({exc})", "Write valid JSON matching the assertions schema.")
            return findings
        schema_errors = validate_assertions_spec(spec_data)
        for err in schema_errors:
            add("scoring", f"assertions.json: {err}", "Fix the assertion schema in assertions.json.")
        if not schema_errors:
            completed = outputs / "completed_work"
            if completed.is_dir() and any(p.is_file() for p in completed.rglob("*")):
                gold = verify_deliveries(spec_data, completed)
                if not gold["all_passed"]:
                    failed = [f"{r['id']}: {r['detail']}" for r in gold["results"] if not r["passed"]]
                    add(
                        "scoring",
                        f"assertions.json failed on completed_work ({len(failed)} failed: {'; '.join(failed[:4])}).",
                        "Reconcile assertions.json with completed_work so gold deliverables pass 100% of assertions.",
                    )
            with tempfile.TemporaryDirectory(prefix="checker-empty-") as empty_dir:
                empty_res = verify_deliveries(spec_data, Path(empty_dir))
                if empty_res["partial_credit"] > 0:
                    add(
                        "scoring",
                        "assertions.json awards positive credit on an empty deliveries directory.",
                        "Ensure positive assertions require actual delivered artifacts.",
                    )
            if refs.is_dir() and any(p.is_file() for p in refs.rglob("*")):
                raw_res = verify_deliveries(spec_data, refs)
                if raw_res["all_passed"]:
                    add(
                        "scoring",
                        "assertions.json passes 100% against unmodified reference_files/.",
                        "Add assertions checking the actual computed deliverables, not just raw inputs.",
                    )
    return findings


def load_review(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("coverage"), dict):
        raise ValueError("review.json must contain coverage and findings")
    if set(data["coverage"]) != set(AREAS) or any(
        not isinstance(note, str) or not note.strip() for note in data["coverage"].values()
    ):
        raise ValueError("review.json must provide evidence-bearing coverage for all review areas")
    findings = data.get("findings")
    if not isinstance(findings, list) or any(
        not isinstance(item, dict)
        or item.get("area") not in AREAS
        or item.get("severity") not in ("blocking", "warning")
        or any(not isinstance(item.get(key), str) or not item[key].strip() for key in ("evidence", "change"))
        for item in findings
    ):
        raise ValueError("review.json findings require an area, severity, evidence and change")
    return data
