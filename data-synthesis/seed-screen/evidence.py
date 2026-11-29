"""Build a lossless source inventory and bounded, locally extracted evidence cards."""

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import csv
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile


ROOT = Path(__file__).resolve().parents[2]
SOURCES = ("raw-seeds", "raw-seeds-datagov")
CODE_VERSION = 4
EXCERPT = 1500
TEXT_READ = 512 * 1024
MEMBER_READ = 24 * 1024**2


def atomic_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as handle:
        temp = Path(handle.name)
        try:
            json.dump(obj, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            handle.close()
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)


def atomic_jsonl(path, records):
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as handle:
        temp = Path(handle.name)
        try:
            for record in records:
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")
            handle.close()
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)


def load_sources():
    assets, groups = {}, {}
    for root in (ROOT / "datasets" / name for name in SOURCES):
        for row in json.loads((root / "manifest.json").read_text()):
            digest = row["sha256"]
            if not re.fullmatch(r"[a-f0-9]{64}", digest):
                raise ValueError("invalid manifest SHA-256")
            path = (root / row["local_path"]).resolve()
            if path.parent != (root / "blobs").resolve() or path.stem != digest:
                raise ValueError(f"unexpected blob location for {digest}")
            asset = assets.setdefault(digest, {
                "id": digest, "path": str(path), "ext": row["file_ext"],
                "bytes": row["bytes"], "sources": [], "groups": [],
            })
            source = {key: row.get(key) for key in (
                "file_path", "raw_url", "publisher", "topic", "source_family", "publication_title",
                "published_at", "license_reference", "license_status", "channel", "role",
            )}
            source["channel"] = source["channel"] or ("datagov" if root.name.endswith("datagov") else "official")
            source["memberships"] = row.get("memberships", [])
            asset["sources"].append(source)
        for group in json.loads((root / "bundles.json").read_text()):
            members = list(dict.fromkeys(group["file_ids"]))
            group_id = group["bundle_id"]
            if group_id in groups or any(digest not in assets for digest in members):
                raise ValueError(f"inconsistent source group {group_id}")
            groups[group_id] = {**group, "file_ids": members}
            for digest in members:
                assets[digest]["groups"].append(group_id)
    for asset in assets.values():
        related = asset["sources"]
        asset["domain"] = related[0]["topic"] or "unclassified"
        asset["publisher"] = related[0]["publisher"] or "unknown"
        asset["family"] = related[0]["source_family"] or asset["id"]
        asset["display_name"] = related[0]["file_path"] or asset["id"]
        asset["explicit_license_reference"] = any(
            row.get("license_reference") or any(member.get("license_reference") for member in row["memberships"])
            for row in related
        )
    return assets, groups


def clean(text):
    return re.sub(r"[\t \u00a0]+", " ", text.replace("\0", "")).strip()


def add(blocks, locator, text):
    text = clean(text)
    if text and len(blocks) < 32:
        blocks.append({"id": f"E{len(blocks) + 1}", "location": locator, "text": text[:EXCERPT]})


def named(tag):
    return tag.rsplit("}", 1)[-1]


def child_text(node, *tags):
    return " ".join(clean(e.text) for e in node.iter() if named(e.tag) in tags and e.text)


def zip_xml(archive, name):
    if archive.getinfo(name).file_size > MEMBER_READ:
        raise ValueError(f"{name} exceeds the XML parser bound")
    with archive.open(name) as entry:
        return ET.parse(entry).getroot()


def office(archive, ext, blocks):
    names = archive.namelist()
    if ext == "xlsx":
        workbook = zip_xml(archive, "xl/workbook.xml")
        tabs = [e.attrib.get("name", "") for e in workbook.iter() if named(e.tag) == "sheet"]
        shared = []
        if "xl/sharedStrings.xml" in names:
            with archive.open("xl/sharedStrings.xml") as entry:
                for _, node in ET.iterparse(entry, events=("end",)):
                    if named(node.tag) == "si":
                        shared.append(child_text(node, "t"))
                        node.clear()
                        if len(shared) >= 30000:
                            break
        sheets = [n for n in names if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n)]
        sheets.sort(key=lambda n: int(re.search(r"(\d+)\.xml$", n)[1]))
        add(blocks, "Workbook sheet names", " | ".join(tabs))
        for index, member in enumerate(sheets[:12], start=1):
            values = []
            with archive.open(member) as entry:
                for _, node in ET.iterparse(entry, events=("end",)):
                    if named(node.tag) != "row":
                        continue
                    cells = []
                    for cell in list(node)[:22]:
                        value = child_text(cell, "v", "t")
                        if cell.get("t") == "s" and value.isdecimal():
                            pos = int(value)
                            value = shared[pos] if pos < len(shared) else ""
                        if value:
                            cells.append(f"{cell.get('r', '?')}={value[:140]}")
                    if cells:
                        values.append(" | ".join(cells))
                    node.clear()
                    if len(values) == 9:
                        break
            add(blocks, f"Sheet {index} ({tabs[index-1] if index <= len(tabs) else member}) sampled rows",
                "\n".join(values))
        return
    if ext in {"ods", "odt", "odp"}:
        with archive.open("content.xml") as entry:
            if ext == "ods":
                rows, sheet, name, emitted = [], 0, "", False
                events = ET.iterparse(entry, events=("start", "end"))
                for position, (event, node) in enumerate(events):
                    if position == 80000:
                        if rows and not emitted:
                            add(blocks, f"Sheet {sheet} ({name}) sampled rows before scan bound", "\n".join(rows))
                        break
                    element = named(node.tag)
                    if element == "table" and event == "start":
                        sheet += 1
                        name = next((v for k, v in node.attrib.items() if named(k) == "name"), str(sheet))
                        rows = []
                        emitted = False
                    if element == "table-row" and event == "end":
                        if not emitted:
                            values = []
                            for cell in list(node)[:24]:
                                value = child_text(cell, "p")
                                if not value:
                                    value = next((v for k, v in cell.attrib.items() if named(k) in {"value", "date-value"}), "")
                                values.append(value[:135])
                            if any(values):
                                rows.append(" | ".join(values))
                            if len(rows) == 10:
                                add(blocks, f"Sheet {sheet} ({name}) sampled rows", "\n".join(rows))
                                emitted = True
                        node.clear()
                    if element == "table" and event == "end":
                        if not emitted:
                            add(blocks, f"Sheet {sheet} ({name}) sampled rows", "\n".join(rows))
                        if sheet >= 12:
                            break
            else:
                for _, node in ET.iterparse(entry, events=("end",)):
                    if named(node.tag) in {"p", "h"}:
                        add(blocks, "OpenDocument paragraph", " ".join(node.itertext()))
                        node.clear()
                        if len(blocks) >= 26:
                            break
        return
    if ext == "docx":
        doc = zip_xml(archive, "word/document.xml")
        nodes = [child_text(n, "t") for n in doc.iter() if named(n.tag) == "p"]
        paragraphs = [text for text in nodes if text]
        for start in sorted({0, 12, len(paragraphs) // 2, max(0, len(paragraphs) - 8)}):
            add(blocks, f"DOCX paragraphs from {start + 1}", "\n".join(paragraphs[start:start + 9]))
        return
    if ext == "pptx":
        slides = [n for n in names if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)]
        for name in slides[:24]:
            add(blocks, name, child_text(zip_xml(archive, name), "t"))


def decode(raw):
    for encoding in ("utf-8-sig", "utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "cp1252", "latin-1"):
        try:
            return raw.decode(encoding)
        except UnicodeError:
            continue
    raise ValueError("text decode failure")


def plain(raw, ext, blocks, label):
    text = decode(raw)
    if ext in {"csv", "tsv"}:
        try:
            dialect = csv.Sniffer().sniff(text[:8192], delimiters=",\t;|")
        except csv.Error:
            dialect = csv.excel_tab if ext == "tsv" else csv.excel
        for i, row in enumerate(csv.reader(io.StringIO(text, newline=""), dialect), 1):
            add(blocks, f"{label} row {i}", " | ".join(cell[:250] for cell in row[:30]))
            if i >= 16:
                break
    elif ext in {"json", "xml"}:
        if ext == "json":
            try:
                text = json.dumps(json.loads(text), ensure_ascii=False, indent=1)
            except json.JSONDecodeError:
                pass
        for i in (0, 1200, 3000, 5500, 12000):
            add(blocks, f"{label} near character {i}", text[i:i + EXCERPT])
    else:
        add(blocks, label, text)


def pdf(path, blocks):
    info = subprocess.run(["pdfinfo", str(path)], text=True, errors="replace", capture_output=True, timeout=12)
    pages_line = re.search(r"^Pages:\s+(\d+)", info.stdout, re.M)
    if not pages_line:
        raise ValueError("PDF page count unavailable")
    pages = int(pages_line[1])
    sample = sorted({1, min(2, pages), min(4, pages), min(7, pages), max(1, pages // 2), pages})
    for page in sample:
        result = subprocess.run(
            ["pdftotext", "-f", str(page), "-l", str(page), "-layout", str(path), "-"],
            text=True, errors="replace", capture_output=True, timeout=12,
        )
        add(blocks, f"PDF page {page}/{pages}", result.stdout.replace("\f", ""))
    if sum(len(b["text"]) for b in blocks) >= 140:
        return
    with tempfile.TemporaryDirectory(prefix="seed-screen-ocr-") as tmp:
        for page in sorted({1, min(3, pages), max(1, pages // 2)}):
            image = Path(tmp) / "scan"
            subprocess.run(["pdftoppm", "-f", str(page), "-l", str(page), "-r", "125",
                            "-singlefile", "-png", str(path), str(image)], check=True,
                           capture_output=True, timeout=18)
            result = subprocess.run(["tesseract", f"{image}.png", "stdout"], check=True, text=True,
                                    capture_output=True, errors="replace", timeout=25,
                                    env={**os.environ, "OMP_THREAD_LIMIT": "1"})
            add(blocks, f"PDF OCR page {page}/{pages}", result.stdout)


def office_legacy(path, directory, blocks):
    profile = directory / "lo-profile"
    config = profile / "user"
    config.mkdir(parents=True)
    (config / "registrymodifications.xcu").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<oor:items xmlns:oor="http://openoffice.org/2001/registry">'
        '<item oor:path="/org.openoffice.Office.Common/Security/Scripting">'
        '<prop oor:name="MacroSecurityLevel" oor:op="fuse"><value>3</value></prop>'
        '</item></oor:items>',
        encoding="utf-8",
    )
    subprocess.run(["libreoffice", f"-env:UserInstallation={profile.as_uri()}", "--headless", "--norestore",
                    "--convert-to", "xlsx", "--outdir", str(directory), str(path)],
                   check=True, capture_output=True, timeout=55)
    with ZipFile(path.with_suffix(".xlsx")) as converted:
        office(converted, "xlsx", blocks)


def archive_excerpt(archive, member, ext):
    local = []
    if ext in {"xlsx", "docx", "ods", "odt", "pptx", "odp"} and member.file_size <= MEMBER_READ:
        with archive.open(member) as entry:
            with ZipFile(io.BytesIO(entry.read(MEMBER_READ + 1))) as inner:
                office(inner, ext, local)
    elif ext in {"pdf", "xls"} and member.file_size <= MEMBER_READ:
        with tempfile.TemporaryDirectory(prefix="seed-screen-member-") as tmp:
            destination = Path(tmp) / f"member.{ext}"
            with archive.open(member) as entry:
                destination.write_bytes(entry.read(MEMBER_READ + 1))
            if ext == "pdf":
                pdf(destination, local)
            else:
                office_legacy(destination, Path(tmp), local)
    elif ext in {"csv", "tsv", "txt", "json", "xml"}:
        with archive.open(member) as entry:
            plain(entry.read(TEXT_READ), ext, local, ext.upper())
    return local


def unpack_excerpt(path, blocks):
    with ZipFile(path) as archive:
        members = [m for m in archive.infolist() if not m.is_dir()]
        add(blocks, "ZIP directory listing (metadata)", "\n".join(m.filename for m in members[:28]))
        priorities = {ext: rank for rank, formats in enumerate((
            {"txt", "docx", "odt"}, {"xlsx", "ods", "csv", "tsv"}, {"pdf", "pptx", "odp"}, {"json", "xml"}, {"xls"},
        )) for ext in formats}
        pool = []
        for member in members:
            member_path = Path(member.filename)
            if "__MACOSX" in member_path.parts or member_path.name.startswith("._"):
                continue
            ext = member_path.suffix.lower().lstrip(".")
            if ext in priorities and not member.flag_bits & 1 and member.file_size <= 5000 * max(member.compress_size, 1):
                pool.append((priorities[ext], member.file_size, member.filename, ext, member))
        pool.sort(key=lambda item: item[:3])
        selected = []
        for kind in sorted({row[0] for row in pool}):
            selected.append(next(row for row in pool if row[0] == kind))
        selected.extend(row for row in pool if row not in selected)
        had_legacy = False
        for _, _, _, ext, member in selected[:4]:
            if ext == "xls" and (had_legacy or len(blocks) > 1):
                continue
            had_legacy = had_legacy or ext == "xls"
            try:
                for block in archive_excerpt(archive, member, ext)[:5]:
                    add(blocks, f"ZIP {member.filename} / {block['location']}", block["text"])
            except (ValueError, OSError, ET.ParseError, csv.Error, BadZipFile, KeyError, subprocess.SubprocessError):
                continue


def extract(asset):
    start = time.monotonic()
    path = Path(asset["path"])
    blocks, problem, integrity = [], None, "ok"
    try:
        digest = sha256()
        with path.open("rb") as handle:
            while chunk := handle.read(1024**2):
                digest.update(chunk)
        if digest.hexdigest() != asset["id"] or path.stat().st_size != asset["bytes"]:
            integrity = "mismatch"
            raise ValueError("file content or size changed")
        ext = asset["ext"]
        if ext == "pdf":
            pdf(path, blocks)
        elif ext in {"xlsx", "ods", "docx", "odt", "pptx", "odp"}:
            with ZipFile(path) as archive:
                office(archive, ext, blocks)
        elif ext == "zip":
            unpack_excerpt(path, blocks)
        else:
            with path.open("rb") as handle:
                plain(handle.read(TEXT_READ), ext, blocks, ext.upper())
    except FileNotFoundError:
        integrity, problem = "missing", "source file missing"
    except (ValueError, OSError, ET.ParseError, csv.Error, BadZipFile, KeyError, subprocess.SubprocessError) as exc:
        problem = f"{type(exc).__name__}: {str(exc)[:250]}"
    body = [b for b in blocks if not b["location"].endswith("(metadata)") and b["location"] != "Workbook sheet names"]
    return {
        **asset, "extraction_version": CODE_VERSION, "integrity": integrity, "blocks": blocks,
        "body_chars": sum(len(b["text"]) for b in body), "extraction_problem": problem,
        "extract_seconds": round(time.monotonic() - start, 3),
    }


def materialize(folder, asset):
    target = folder / f"{asset['id']}.json"
    if target.is_file():
        old = json.loads(target.read_text())
        if old.get("extraction_version") == CODE_VERSION or (
            old.get("extraction_version", 0) in range(1, CODE_VERSION) and old["integrity"] == "ok"
            and old["body_chars"] >= 20 and not old["extraction_problem"]
        ):
            return old
    card = extract(asset)
    atomic_json(target, card)
    return card


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--earlier-wall-seconds", type=int, default=0)
    args = parser.parse_args()
    if args.workers < 1 or args.earlier_wall_seconds < 0:
        parser.error("invalid worker count or previous elapsed time")
    start = time.monotonic()
    assets, groups = load_sources()
    folder = args.out / "cards"
    folder.mkdir(parents=True, exist_ok=True)
    atomic_json(args.out / "source_groups.json", groups)

    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        records = []
        jobs = [pool.submit(materialize, folder, asset) for asset in assets.values()]
        for job in as_completed(jobs):
            card = job.result()
            records.append({k: v for k, v in card.items() if k != "blocks"})
            if len(records) % 250 == 0:
                print(f"Evidence {len(records)}/{len(assets)} ({time.monotonic() - start:.0f}s)", flush=True)
    atomic_jsonl(args.out / "inventory.jsonl", sorted(records, key=lambda r: r["id"]))
    elapsed = round(time.monotonic() - start, 3)
    atomic_json(args.out / "evidence_timing.json", {
        "assets": len(records), "source_groups": len(groups), "wall_seconds": elapsed + args.earlier_wall_seconds,
        "last_attempt_wall_seconds": elapsed, "earlier_attempt_wall_seconds": args.earlier_wall_seconds,
        "extraction_versions": {str(i): sum(row["extraction_version"] == i for row in records)
                                for i in range(1, CODE_VERSION + 1)},
        "total_file_seconds": round(sum(r["extract_seconds"] for r in records), 3),
    })
    print(f"Evidence complete: {len(records)}/{len(assets)}", flush=True)


if __name__ == "__main__":
    main()
