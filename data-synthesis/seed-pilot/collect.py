#!/usr/bin/env python3
"""Collect original seed files and preserve publication bundles."""

import argparse
from collections import Counter, defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import date
import fcntl
from hashlib import sha256
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import tempfile
import time
from urllib.parse import unquote, urlencode, urljoin, urlsplit
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile

from download import MAX_BYTES, OFFICE_PARTS, verify
from seed_http import FETCH_ERRORS, PublicHTTP, source_host, valid_host
from source_adapters import (
    cc_candidates, cc_rows, datagov_candidates, oer_candidates, sec_candidates, sec_date_bounds,
)


GOV = "https://www.gov.uk"
EIA = "https://www.eia.gov/outlooks/steo/outlook.php"
GOV_TERMS = GOV + "/help/terms-conditions"
EIA_TERMS = "https://www.eia.gov/about/copyrights_reuse.php"
GOV_TOPICS = (
    ("department-for-transport", "statistics", "transport"),
    ("department-for-education", "guidance", "education"),
    ("ofqual", "statistics", "assessment"),
    ("department-for-energy-security-and-net-zero", "statistics", "energy"),
    ("department-for-business-and-trade", "statistics", "business"),
    ("department-for-environment-food-rural-affairs", "statistics", "environment"),
    ("department-for-work-and-pensions", "statistics", "workforce"),
    ("crown-commercial-service", "guidance", "procurement"),
    ("cabinet-office", "guidance", "operations"),
)
CHANNELS = ("official", "datagov", "sec", "oer", "commoncrawl")
FORMATS = set(OFFICE_PARTS) | {"pdf", "csv", "tsv", "zip", "html", "json", "xml", "epub", "odt", "ods", "odp"}
MEDIA_TYPES = {
    "application/pdf": "pdf", "text/csv": "csv", "application/zip": "zip",
    "application/json": "json", "application/xml": "xml",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": "xlsx",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "docx",
    "application/vnd.openxmlformats-officedocument.presentationml.presentation": "pptx",
}
HOSTS = {
    "www.gov.uk", "assets.publishing.service.gov.uk", "www.eia.gov",
    "archive.ics.uci.edu", "transtats.bts.gov",
    "api.gsa.gov", "data.sec.gov", "www.sec.gov", "open.umn.edu",
    "index.commoncrawl.org", "www.census.gov", "www.bts.gov",
    "download.bls.gov", "www.bls.gov", "www.epa.gov", "www.fema.gov",
    "www.transportation.gov", "data.census.gov",
    "assets.openstax.org", "openstax.org", "open.lib.umn.edu",
}
DATAGOV_QUERIES = (
    "transit schedule", "energy statistics", "government procurement",
    "employment statistics", "education outcomes", "public facility inventory",
    "transportation performance", "water quality",
)
MEMBERSHIP_KEYS = (
    "channel", "publisher", "source_family", "bundle_id", "bundle_evidence", "source_page",
    "role", "topic", "license_reference", "license_status", "publication_title", "published_at", "related",
)


class PageLinks(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.links = []
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        if tag == "a" and (href := dict(attrs).get("href")):
            self.links.append(href)


def attachment(url, *, publisher, family, bundle, source_page, reason, topic, terms, title="",
               released=None, channel="official", role="attachment", media_type=None, related=None):
    if not isinstance(url, str) or not source_host(url):
        return None
    filename = Path(unquote(urlsplit(url).path)).name
    extension = Path(filename).suffix.lower().lstrip(".")
    if extension == "htm":
        extension = "html"
    if extension not in FORMATS:
        advertised = str(media_type or "").split(";", 1)[0].strip().lower()
        extension = MEDIA_TYPES.get(advertised, advertised)
        if extension not in FORMATS:
            return None
        filename = f"{filename or 'download'}.{extension}"
    # Preserve the publisher's filename for provenance, but never use it as a write target.
    return {
        "raw_url": url, "file_path": filename, "file_ext": extension,
        "channel": channel, "role": role,
        "publisher": publisher, "source_family": family, "bundle_id": bundle,
        "source_page": source_page, "bundle_evidence": reason, "topic": topic,
        "license_reference": terms, "license_status": "review_pending",
        "publication_title": title, "published_at": released, "related": related or {},
    }


def eia_candidates(client, months):
    groups = defaultdict(list)
    for href in PageLinks(client.text(EIA)).links:
        url = urljoin(EIA, href)
        match = re.search(r"/archives/([a-z]{3}\d{2})(?:_base)?\.(pdf|xlsx)$", url)
        if match and url not in groups[match[1]]:
            groups[match[1]].append(url)
    return [
        attachment(url, publisher="us-eia", family="eia-steo", bundle=f"eia-steo:{issue}",
                   source_page=EIA, reason="same edition in the EIA STEO archive", topic="energy",
                   terms=EIA_TERMS, title=f"Short-Term Energy Outlook {issue}",
                   role="data" if url.endswith(".xlsx") else "report", related={"edition": issue})
        for issue, urls in list(groups.items())[:months] for url in urls
    ]


def gov_publications(client, org, keyword, size, start):
    query = urlencode({
        "filter_organisations": org, "q": keyword, "count": size, "start": start,
        "fields": "link,title,public_timestamp",
    })
    body = client.json(f"{GOV}/api/search.json?{query}")
    return [row for row in body["results"] if row.get("link", "").startswith(
        ("/government/publications/", "/government/statistics/")
    )]


def gov_attachments(client, org, topic, row):
    link = row["link"]
    page = GOV + link
    # Asset links on the same official release page give a conservative grouping signal.
    result = []
    seen = set()
    for href in PageLinks(client.text(page)).links:
        url = urljoin(page, href)
        if urlsplit(url).netloc != "assets.publishing.service.gov.uk" or url in seen:
            continue
        item = attachment(url, publisher=org, family=f"govuk:{link}", bundle=f"govuk:{link}",
                          source_page=page, reason="attachments linked by the same official release page",
                          topic=topic, terms=GOV_TERMS, title=row.get("title", ""),
                          released=row.get("public_timestamp"))
        if item:
            result.append(item)
            seen.add(url)
    return result[:6]


def discover_official(client, page_count, page_start, months, workers, topics=GOV_TOPICS):
    groups = defaultdict(list)

    def collect(operation, name):
        try:
            return operation()
        except FETCH_ERRORS as exc:
            client.note(name, exc)
            return []

    if months:
        groups["us-eia"].extend(collect(lambda: eia_candidates(client, months), EIA))
    tasks = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        queries = [
            (org, topic, pool.submit(collect, lambda o=org, k=keyword:
             gov_publications(client, o, k, min(1500, page_count), page_start), org))
            for org, keyword, topic in topics
        ]
        for org, topic, future in queries:
            for row in future.result():
                tasks.append((org, pool.submit(collect, lambda o=org, t=topic, r=row:
                              gov_attachments(client, o, t, r), row["link"])))
        for org, future in tasks:
            groups[org].extend(future.result())
    print(
        f"Official discovery: {len(tasks)} publication pages inspected; "
        f"{sum(map(len, groups.values()))} file links before deduplication.",
        flush=True,
    )
    for row in json.loads(Path(__file__).with_name("sources.json").read_text(encoding="utf-8")):
        if row["family"] not in {"uci-online-retail", "bts-on-time"}:
            continue
        family = row["family"]
        groups[family].append(attachment(row["url"], publisher=family.split("-")[0], family=family,
                                        bundle=row["id"], source_page=row["source_page"],
                                        reason="official dataset release", role="data",
                                        topic="retail" if family.startswith("uci") else "transport",
                                        terms=row["source_page"]))
    return groups


def discover(client, args):
    queues = []
    if "official" in args.sources:
        queues.append(round_robin(discover_official(
            client, args.pages_per_topic, args.page_start, args.eia_months, args.workers,
            (*GOV_TOPICS, *args.gov_topic),
        )))
        queues.extend(official_page_candidates(client, page) for page in args.official_page)
    if "datagov" in args.sources:
        queries = args.datagov_query or (("transit schedule",) if args.datagov_demo else DATAGOV_QUERIES)
        key = "DEMO_KEY" if args.datagov_demo else os.environ.get("DATA_GOV_API_KEY")
        if not key:
            raise ValueError("Set DATA_GOV_API_KEY or use --datagov-demo for a one-page probe")
        queues.extend(
            datagov_candidates(client, attachment, query=query, topic=query, api_key=key,
                               org=args.datagov_org, pages=min(args.datagov_pages, 1) if args.datagov_demo else args.datagov_pages,
                               page_size=args.api_page_size)
            for query in queries
        )
    if "sec" in args.sources:
        date_from, date_to = sec_date_bounds(args.sec_from, args.sec_to)
        queues.extend(sec_candidates(client, attachment, cik=cik, filing_limit=args.sec_filings,
                                     exhibit_limit=args.sec_exhibits, date_from=date_from, date_to=date_to)
                      for cik in args.sec_cik)
    if "oer" in args.sources:
        queues.append(oer_candidates(client, attachment, pages=args.oer_pages, page_size=args.api_page_size))
    if "commoncrawl" in args.sources:
        if args.cc_export:
            # Each line can be from CDXJ or from a projected URL Index (Parquet) query.
            def exported_rows(path):
                with path.open(encoding="utf-8") as handle:
                    for line in handle:
                        if line.strip():
                            yield json.loads(line)
            queues.append(cc_candidates(exported_rows(args.cc_export), attachment))
        for prefix in args.cc_prefix:
            queues.append(cc_candidates(cc_rows(client, prefix=prefix, crawl=args.cc_crawl,
                                                page_limit=args.cc_pages, page_size=1), attachment))
    return queues


def official_page_candidates(client, page):
    host = source_host(page)
    for href in PageLinks(client.text(page)).links:
        yield attachment(urljoin(page, href), publisher=host, family=f"official:{page}",
                         bundle=f"official:{page}", source_page=page,
                         reason="links on the same official publication page", topic="unclassified",
                         terms=None)


def pilot_records(root):
    report = root / "report.json"
    if not report.is_file():
        return {}
    return {row["url"]: root / row["filename"] for row in json.loads(report.read_text())["downloads"]
            if row["status"] == "ok" and (root / row["filename"]).is_file()}


def round_robin(groups):
    pending = deque(deque(rows) for rows in groups.values() if rows)
    while pending:
        rows = pending.popleft()
        yield rows.popleft()
        if rows:
            pending.append(rows)


def verify_raw(path, extension):
    if extension in {"csv", "tsv"}:
        with path.open(encoding="utf-8-sig", newline="") as handle:
            delimiter = "\t" if extension == "tsv" else ","
            if len(next(csv.reader(handle, delimiter=delimiter), [])) < 2:
                raise ValueError("missing delimited-file header")
        return
    if extension == "json":
        with path.open(encoding="utf-8-sig") as handle:
            if not isinstance(json.load(handle), (dict, list)):
                raise ValueError("expected JSON object or array")
        return
    if extension == "xml":
        ElementTree.parse(path)
        return
    if extension == "html":
        with path.open("rb") as handle:
            if not re.search(rb"<!doctype\s+html|<html[\s>]|<head[\s>]|<body[\s>]", handle.read(65536), re.I):
                raise ValueError("missing HTML document signature")
        return
    if extension == "pdf":
        verify(path, extension)
        with path.open("rb") as handle:
            handle.seek(max(0, path.stat().st_size - 65536))
            if b"%%EOF" not in handle.read():
                raise ValueError("missing end-of-PDF marker")
        return
    if extension not in FORMATS:
        raise ValueError(f"unsupported file format: {extension}")
    with ZipFile(path) as archive:
        entries = archive.infolist()
        if sum(item.file_size for item in entries) > 512 * 1024**2:
            raise ValueError("archive expands beyond 512 MiB")
        if any(item.flag_bits & 1 for item in entries):
            raise ValueError("encrypted archive")
        part = OFFICE_PARTS.get(extension)
        if extension == "epub":
            part = "META-INF/container.xml"
        elif extension in {"odt", "ods", "odp"}:
            part = "content.xml"
        if not entries or (part and part not in archive.namelist()) or archive.testzip():
            raise ValueError("missing document part or failed archive integrity check")


def acquire(client, row, blobs, cache):
    started = time.monotonic()
    source = row["raw_url"]
    extension = row["file_ext"]
    temp = None
    try:
        digest = sha256()
        size = 0
        with tempfile.NamedTemporaryFile(dir=blobs, prefix=".partial-", delete=False) as output:
            temp = Path(output.name)
            with (cache[source].open("rb") if source in cache else client.open(source)) as response:
                final_url = source if source in cache else response.geturl()
                content_length = None if source in cache else response.headers.get("Content-Length")
                if content_length and content_length.isdecimal() and int(content_length) > MAX_BYTES:
                    raise ValueError("declared size exceeds 64 MiB")
                for chunk in iter(lambda: response.read(1024**2), b""):
                    size += len(chunk)
                    if size > MAX_BYTES:
                        raise ValueError("download exceeds 64 MiB")
                    if time.monotonic() - started > 180:
                        raise TimeoutError("download exceeded 180 seconds")
                    digest.update(chunk)
                    output.write(chunk)
                if content_length and content_length.isdecimal() and size != int(content_length):
                    raise ValueError("received size does not match Content-Length")
        verify_raw(temp, extension)
        checksum = digest.hexdigest()
        target = blobs / checksum
        if not target.is_file():
            # Reuse the suffixed blob names written by the first collector.
            target = next(blobs.glob(f"{checksum}.*"), target)
        try:
            target.hardlink_to(temp)
        except FileExistsError:
            pass
        return {**row, "status": "ok", "sha256": checksum, "bytes": size,
                "local_path": f"blobs/{target.name}", "acquired_via": "pilot_cache" if source in cache else "http",
                "final_url": final_url, "seconds": round(time.monotonic() - started, 3)}
    except (*FETCH_ERRORS, csv.Error, BadZipFile, ElementTree.ParseError) as exc:
        return {**row, "status": "error", "error": str(exc)}
    finally:
        if temp:
            temp.unlink(missing_ok=True)


def atomic_json(path, obj):
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", encoding="utf-8", delete=False) as handle:
        json.dump(obj, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    Path(handle.name).replace(path)


def memberships(row):
    return row.get("memberships") or [
        {key: row.get(key, "official" if key == "channel" else None) for key in MEMBERSHIP_KEYS}
    ]


def merge_candidate(record, candidate):
    joined = list(memberships(record))
    for item in memberships(candidate):
        if item not in joined:
            joined.append(item)
    return {**record, "memberships": joined}


def unique_records(records):
    unique = {}
    for row in records.values():
        if row["status"] == "ok":
            unique.setdefault(row["sha256"], row)
    return unique


def summarize(out, records, target, errors, blocked_hosts, seconds):
    ok = [row for row in records.values() if row["status"] == "ok"]
    unique = unique_records(records)
    bundles = defaultdict(list)
    for row in ok:
        for item in memberships(row):
            bundles[item["bundle_id"]].append({**item, "sha256": row["sha256"], "file_path": row["file_path"]})
    groups = [
        {"bundle_id": key, "source_page": rows[0]["source_page"], "reason": rows[0]["bundle_evidence"],
         "source_family": rows[0]["source_family"],
         "file_ids": list(dict.fromkeys(row["sha256"] for row in rows)),
         "files": list({(row["sha256"], row.get("role")): {
             "sha256": row["sha256"], "file_path": row["file_path"], "role": row.get("role"),
         } for row in rows}.values())}
        for key, rows in sorted(bundles.items())
    ]
    summary = {
        "target_unique_files": target, "unique_files": len(unique), "bytes": sum(row["bytes"] for row in unique.values()),
        "publishers": dict(Counter(row["publisher"] for row in unique.values())),
        "formats": dict(Counter(row["file_ext"] for row in unique.values())),
        "channels": dict(Counter(row.get("channel", "official") for row in unique.values())),
        "candidate_hosts_not_allowed": dict(blocked_hosts),
        "bundles": len(groups), "multi_file_bundles": sum(len(group["file_ids"]) > 1 for group in groups),
        "failed_downloads": sum(row["status"] != "ok" for row in records.values()),
        "discovery_failures": errors, "seconds": round(seconds, 2),
    }
    atomic_json(out / "bundles.json", groups)
    atomic_json(out / "manifest.json", list(sorted(ok, key=lambda row: row["raw_url"])))
    atomic_json(out / "summary.json", summary)
    return summary


def parse_args():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--pilot", type=Path, default=Path("datasets/seed-pilot-20261127"))
    cli.add_argument("--limit", type=int, default=120, help="target distinct files after deduplication")
    cli.add_argument("--pages-per-topic", type=int, default=20)
    cli.add_argument("--page-start", type=int, default=0)
    cli.add_argument("--eia-months", type=int, default=20)
    cli.add_argument("--workers", type=int, choices=range(1, 9), default=4)
    cli.add_argument("--sources", nargs="+", choices=CHANNELS, default=["official"])
    cli.add_argument("--official-page", action="append", default=[], help="extra official publication page to enumerate")
    cli.add_argument("--gov-topic", action="append", default=[], metavar="ORGANISATION:QUERY:TOPIC",
                     help="extra GOV.UK discovery query; repeat for multiple topics")
    cli.add_argument("--allow-host", action="append", default=[], help="allow an exact additional HTTPS host")
    cli.add_argument("--discover-only", action="store_true", help="write candidate metadata without downloading blobs")
    cli.add_argument("--from-manifest", type=Path, help="reuse a previous discovery JSON instead of querying catalogs")
    cli.add_argument("--discovery-limit", type=int, help="maximum unique candidate URLs in this pass")
    cli.add_argument("--family-cap", type=int, default=100, help="max unique downloads per source family")
    cli.add_argument("--channel-cap", action="append", default=[], metavar="CHANNEL=N")
    cli.add_argument("--datagov-query", action="append")
    cli.add_argument("--datagov-org", help="optional Data.gov publisher slug")
    cli.add_argument("--datagov-pages", type=int, default=3)
    cli.add_argument("--datagov-demo", action="store_true", help="probe one page using public DEMO_KEY")
    cli.add_argument("--api-page-size", type=int, default=30)
    cli.add_argument("--sec-cik", action="append", default=[], help="SEC company identifier; repeat per company")
    cli.add_argument("--sec-cik-file", type=Path, help="one SEC company identifier per line")
    cli.add_argument("--sec-from", default="2022-01-01")
    cli.add_argument("--sec-to", default=date.today().isoformat())
    cli.add_argument("--sec-filings", type=int, default=12, help="maximum filings per CIK")
    cli.add_argument("--sec-exhibits", type=int, default=1, help="maximum exhibits per 8-K")
    cli.add_argument("--oer-pages", type=int, default=3)
    cli.add_argument("--cc-prefix", action="append", default=[], help="exact HTTPS host/path prefix (repeatable)")
    cli.add_argument("--cc-crawl", help="explicit Common Crawl monthly ID; default is the newest")
    cli.add_argument("--cc-pages", type=int, choices=range(1, 6), default=1, help="live CDX pages per prefix (1–5)")
    cli.add_argument("--cc-export", type=Path, help="JSONL URL Index or CDXJ export for offline discovery")
    args = cli.parse_args()
    if (min(args.limit, args.pages_per_topic, args.family_cap, args.datagov_pages, args.oer_pages,
            args.sec_filings, args.api_page_size) < 1 or
            min(args.page_start, args.eia_months, args.sec_exhibits) < 0 or
            (args.discovery_limit is not None and args.discovery_limit < 1)):
        cli.error("counts must be positive and offsets or optional counts nonnegative")
    if args.api_page_size > 100:
        cli.error("--api-page-size must be at most 100")
    if any(not valid_host(host) for host in args.allow_host):
        cli.error("--allow-host requires an exact lower-case domain name")
    topic_rows = [value.split(":", 2) for value in args.gov_topic]
    if any(len(row) != 3 or not all(row) for row in topic_rows):
        cli.error("--gov-topic must be ORGANISATION:QUERY:TOPIC")
    args.gov_topic = topic_rows
    if not args.from_manifest:
        if "sec" in args.sources:
            if args.sec_cik_file:
                for line in args.sec_cik_file.read_text(encoding="utf-8").splitlines():
                    if cik := line.partition("#")[0].strip():
                        args.sec_cik.append(cik)
                args.sec_cik = list(dict.fromkeys(args.sec_cik))
            if not args.sec_cik or any(not re.fullmatch(r"0*[1-9][0-9]{0,9}", cik) or len(cik) > 10
                                      for cik in args.sec_cik):
                cli.error("--sources sec requires one or more valid --sec-cik values")
            if not os.environ.get("SEC_USER_AGENT"):
                cli.error("--sources sec requires SEC_USER_AGENT (project name and contact email)")
        if "datagov" in args.sources and not (args.datagov_demo or os.environ.get("DATA_GOV_API_KEY")):
            cli.error("--sources datagov requires DATA_GOV_API_KEY or --datagov-demo")
        if args.datagov_demo and len(args.datagov_query or ()) > 1:
            cli.error("--datagov-demo is limited to one query and one page")
        if "commoncrawl" in args.sources:
            if not args.cc_prefix and not args.cc_export:
                cli.error("--sources commoncrawl requires --cc-prefix or --cc-export")
            if any(not source_host(value) or urlsplit(value).path in {"", "/"} or
                   urlsplit(value).query or urlsplit(value).fragment or "*" in value for value in args.cc_prefix):
                cli.error("--cc-prefix requires a narrow HTTPS path without a wildcard, query or fragment")
    caps = {}
    for cap in args.channel_cap:
        name, separator, value = cap.partition("=")
        if not separator or name not in CHANNELS or not value.isdecimal():
            cli.error("--channel-cap must be CHANNEL=N for a known source")
        caps[name] = int(value)
    args.channel_cap = caps
    return args


def candidates_from_queues(queues, client, limit):
    candidates = {}
    active = deque(iter(queue) for queue in queues)
    while active and len(candidates) < limit:
        queue = active.popleft()
        try:
            row = next(queue)
        except StopIteration:
            continue
        except FETCH_ERRORS as exc:
            client.note("catalog adapter", exc)
            continue
        if row:
            url = row["raw_url"]
            candidates[url] = merge_candidate(candidates[url], row) if url in candidates else row
        active.append(queue)
    return candidates


def take_batch(pending, channels, families, channel_cap, family_cap, size):
    batch = []
    deferred = deque()
    reserved_channels, reserved_families = Counter(), Counter()
    while pending and len(batch) < size:
        row = pending.popleft()
        channel, family = row.get("channel", "official"), row["source_family"]
        cap = channel_cap.get(channel)
        if (cap is not None and channels[channel] >= cap) or families[family] >= family_cap:
            continue
        if ((cap is not None and channels[channel] + reserved_channels[channel] >= cap)
                or families[family] + reserved_families[family] >= family_cap):
            deferred.append(row)
            continue
        batch.append(row)
        reserved_channels[channel] += 1
        reserved_families[family] += 1
    pending.extendleft(reversed(deferred))
    return batch


def run(args):
    args.out.mkdir(parents=True, exist_ok=True)
    lock = args.out / ".collector.lock"
    with lock.open("a") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError("another collector process is writing this output directory") from exc
        return collect(args)


def collect(args):
    blobs = args.out / "blobs"
    blobs.mkdir(exist_ok=True)
    journal = args.out / "files.jsonl"
    records = {}
    if journal.exists():
        for line in journal.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            if row["status"] == "ok" and not (args.out / row["local_path"]).is_file():
                row = {**row, "status": "error", "error": "cached blob missing"}
            records[row["raw_url"]] = row
    started = time.monotonic()
    cache = pilot_records(args.pilot)
    client = PublicHTTP(HOSTS | set(args.allow_host), os.environ.get("SEC_USER_AGENT"))
    if args.from_manifest:
        saved = json.loads(args.from_manifest.read_text(encoding="utf-8"))
        queues = [saved["candidates"]]
        client.errors.extend(saved.get("errors", []))
    else:
        queues = discover(client, args)
    candidates = candidates_from_queues(queues, client, args.discovery_limit or max(200, args.limit * 4))
    blocked = Counter(source_host(url) or "<invalid>" for url in candidates if not client.allowed(url))
    discovery_path = args.from_manifest
    if not discovery_path:
        discovery_path = args.out / f"discovery-{'-'.join(dict.fromkeys(args.sources))}-{args.page_start}.json"
        atomic_json(discovery_path, {"candidates": list(candidates.values()), "errors": client.errors,
                                     "hosts_not_allowed": dict(blocked)})
    print(f"Discovered {len(candidates)} candidate URLs; {sum(blocked.values())} require host approval.", flush=True)
    if args.discover_only:
        print(f"Candidate manifest: {discovery_path}", flush=True)
        return 0 if candidates else 1
    pending = deque(row for url, row in candidates.items()
                    if client.allowed(url) and records.get(url, {}).get("status") != "ok")
    # A previously successful file may need reacquisition even if its discovery page changed.
    pending.extend(row for url, row in records.items() if url not in candidates and
                   row.get("error") == "cached blob missing" and client.allowed(url))
    unique = unique_records(records)
    channels = Counter(row.get("channel", "official") for row in unique.values())
    families = Counter(row["source_family"] for row in unique.values())
    with journal.open("a", encoding="utf-8") as log, ThreadPoolExecutor(max_workers=args.workers) as pool:
        for url, candidate in candidates.items():
            previous = records.get(url)
            if previous and previous["status"] == "ok":
                merged = merge_candidate(previous, candidate)
                if memberships(previous) != memberships(merged):
                    records[url] = merged
                    log.write(json.dumps(merged, ensure_ascii=False) + "\n")
        log.flush()
        while len(unique) < args.limit:
            batch = take_batch(pending, channels, families, args.channel_cap, args.family_cap,
                               min(args.workers, args.limit - len(unique)))
            if not batch:
                break
            for row in pool.map(lambda row: acquire(client, row, blobs, cache), batch):
                records[row["raw_url"]] = row
                log.write(json.dumps(row, ensure_ascii=False) + "\n")
                log.flush()
                if row["status"] == "ok" and row["sha256"] not in unique:
                    unique[row["sha256"]] = row
                    channels[row.get("channel", "official")] += 1
                    families[row["source_family"]] += 1
            if len(unique) % 20 < args.workers:
                print(f"{len(unique)}/{args.limit} distinct files acquired", flush=True)
    summary = summarize(args.out, records, args.limit, client.errors, blocked, time.monotonic() - started)
    print(json.dumps(summary, indent=2), flush=True)
    return 0 if len(unique) >= args.limit else 1


def main():
    try:
        return run(parse_args())
    except FETCH_ERRORS as exc:
        raise SystemExit(str(exc)) from exc


if __name__ == "__main__":
    raise SystemExit(main())
