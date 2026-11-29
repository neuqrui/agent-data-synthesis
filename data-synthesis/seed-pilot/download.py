#!/usr/bin/env python3
"""Download and measure the small, curated public-source pilot."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import time
from urllib.request import Request, urlopen
from zipfile import BadZipFile, ZipFile


OFFICE_PARTS = {
    "xlsx": "xl/workbook.xml",
    "docx": "word/document.xml",
    "pptx": "ppt/presentation.xml",
}
MAX_BYTES = 64 * 1024**2


def verify(path, format):
    if format == "pdf":
        with path.open("rb") as handle:
            if handle.read(5) != b"%PDF-":
                raise ValueError("missing PDF signature")
        return
    with ZipFile(path) as archive:
        names = archive.namelist()
        part = OFFICE_PARTS.get(format)
        if not names or (part and part not in names) or archive.testzip():
            raise ValueError("missing content or failed archive integrity check")


def download(source, destination):
    started = time.monotonic()
    target = destination / source["filename"]
    total = 0
    digest = sha256()
    try:
        request = Request(source["url"], headers={"User-Agent": "OfficeSeedPilot/1.0"})
        with tempfile.NamedTemporaryFile(dir=destination, prefix=".seed-") as partial:
            with urlopen(request, timeout=25) as response:
                final_url = response.geturl()
                for chunk in iter(lambda: response.read(1024**2), b""):
                    total += len(chunk)
                    if total > MAX_BYTES:
                        raise ValueError("download exceeded the 64 MiB per-file limit")
                    digest.update(chunk)
                    partial.write(chunk)
            transfer_seconds = time.monotonic() - started
            partial.flush()
            verify(Path(partial.name), source["format"])
            # The pilot uses a fresh directory, so every timing is a full download.
            with target.open("xb") as output, open(partial.name, "rb") as content:
                for chunk in iter(lambda: content.read(1024**2), b""):
                    output.write(chunk)
        return {
            **source,
            "status": "ok",
            "bytes": total,
            "transfer_seconds": round(transfer_seconds, 3),
            "seconds": round(time.monotonic() - started, 3),
            "sha256": digest.hexdigest(),
            "final_url": final_url,
        }
    except (OSError, ValueError, BadZipFile) as exc:
        return {**source, "status": "error", "error": str(exc), "seconds": round(time.monotonic() - started, 3)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="new output directory")
    parser.add_argument("--jobs", type=int, choices=range(1, 9), default=4)
    parser.add_argument("--only", nargs="+", help="run only the given source IDs")
    args = parser.parse_args()
    sources = json.loads(Path(__file__).with_name("sources.json").read_text(encoding="utf-8"))
    if args.only:
        unknown = set(args.only) - {item["id"] for item in sources}
        if unknown:
            parser.error(f"unknown source IDs: {', '.join(sorted(unknown))}")
        sources = [item for item in sources if item["id"] in args.only]
    args.out.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        results = list(pool.map(lambda source: download(source, args.out), sources))
    successful = [item for item in results if item["status"] == "ok"]
    report = {
        "workers": args.jobs,
        "total_seconds": round(time.monotonic() - started, 3),
        "total_bytes": sum(item["bytes"] for item in successful),
        "downloads": results,
    }
    (args.out / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if len(successful) == len(sources) else 1


if __name__ == "__main__":
    raise SystemExit(main())
