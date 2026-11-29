"""Deterministic checks for a Writer's task package and its review report."""

from __future__ import annotations

import csv
import json
import re
from datetime import date
from pathlib import Path
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile, ZipFile


AREAS = ("inputs", "solvability", "delivery", "scoring", "leakage")
OFFICE_PARTS = {
    ".xlsx": "xl/workbook.xml",
    ".docx": "word/document.xml",
    ".pptx": "ppt/presentation.xml",
}
REFERENCE = re.compile(r"(?<![\w/])(?:\./)?reference_files/([^\s`'\"<>),;]+)")
SECTION_POINTS = re.compile(r"^#{1,6}\s+.*?\((\d+)\s+(?:points?|pts)\)\s*$", re.I)
TOTAL_POINTS = re.compile(r"^Total points:\s*(\d+)\s*$", re.I | re.M)


def _rubric_discrepancies(rubric: str) -> list[str]:
    discrepancies = []
    declared_total = TOTAL_POINTS.search(rubric)
    table_total = 0
    heading = ""
    cells_for_section = []
    weight_column = None

    def compare_section() -> None:
        match = SECTION_POINTS.fullmatch(heading)
        if match and cells_for_section and sum(cells_for_section) != int(match[1]):
            discrepancies.append(
                f"{heading.lstrip('# ')} declares {match[1]} points, "
                f"but its scored rows sum to {sum(cells_for_section)}."
            )

    for line in rubric.splitlines():
        if line.startswith("#"):
            compare_section()
            heading, cells_for_section, weight_column = line.strip(), [], None
        elif line.startswith("|") and line.rstrip().endswith("|"):
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            for i, cell in enumerate(cells):
                if cell.casefold() in {"points", "weight"}:
                    weight_column = i
                    break
            else:
                if weight_column is not None and len(cells) > weight_column:
                    value = cells[weight_column]
                    if value.isdecimal():
                        cells_for_section.append(int(value))
                        table_total += int(value)
        else:
            weight_column = None
    compare_section()
    if declared_total and table_total and int(declared_total[1]) != table_total:
        discrepancies.append(
            f"Declared total is {declared_total[1]}, but scored table rows sum to {table_total}."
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
