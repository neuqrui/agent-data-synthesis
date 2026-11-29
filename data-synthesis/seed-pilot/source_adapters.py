"""Public catalog adapters. Discovery returns metadata; the collector downloads files."""

from datetime import date
import json
import re
from urllib.parse import quote, urlencode, urljoin, urlsplit


DATAGOV = "https://api.gsa.gov/technology/datagov/v4/"
DATAGOV_DOCS = "https://resources.data.gov/catalog-api/"
SEC_DOCS = "https://www.sec.gov/about/webmaster-frequently-asked-questions"
OER = "https://open.umn.edu/opentextbooks/"
CC_INDEX = "https://index.commoncrawl.org/"
SEC_FORMS = {"10-K", "10-Q", "8-K"}
SEC_EXHIBIT = re.compile(r"^(?:ex|exhibit)[._-]?99", re.I)


def datagov_candidates(client, emit, *, query, topic, pages, page_size, api_key, org=None):
    params = {"q": query, "per_page": page_size}
    if org:
        params["org_slug"] = org
    for _ in range(pages):
        response = client.json(DATAGOV + "search?" + urlencode(params), headers={"X-Api-Key": api_key})
        for row in response["results"]:
            metadata = row.get("dcat") or {}
            if (metadata.get("accessLevel") or row.get("access_level")) != "public":
                continue
            identifier = row.get("identifier") or metadata.get("identifier")
            if not identifier:
                continue
            family = row.get("parent_identifier") or identifier
            bundle = f"datagov:{identifier}"
            page = metadata.get("landingPage") or f"https://catalog.data.gov/dataset/{row.get('slug') or identifier}"
            publisher = row.get("publisher") or (metadata.get("publisher") or {}).get("name") or "unknown"
            terms = metadata.get("license")
            context = dict(channel="datagov", publisher=publisher, family=f"datagov:{family}", bundle=bundle,
                           source_page=page, reason="distributions and documentation in one DCAT record",
                           topic=topic, terms=terms, title=row.get("title", ""), released=metadata.get("modified"))
            for distribution in metadata.get("distribution") or []:
                download = distribution.get("downloadURL") or distribution.get("accessURL")
                if download:
                    yield emit(download, **context, role="data",
                               media_type=distribution.get("mediaType") or distribution.get("format"))
                if distribution.get("describedBy"):
                    yield emit(distribution["describedBy"], **context, role="data_dictionary",
                               media_type=distribution.get("describedByType"))
            if metadata.get("describedBy"):
                yield emit(metadata["describedBy"], **context, role="data_dictionary",
                           media_type=metadata.get("describedByType"))
        cursor = response.get("after")
        if not cursor or cursor == params.get("after"):
            break
        params["after"] = cursor


def _sec_filing_rows(columns, date_from, date_to):
    for form, accession, name, filed, period in zip(
        columns["form"], columns["accessionNumber"], columns["primaryDocument"],
        columns["filingDate"], columns.get("reportDate") or [""] * len(columns["form"]),
    ):
        if form not in SEC_FORMS or not date_from <= filed <= date_to:
            continue
        if not re.fullmatch(r"\d{10}-\d{2}-\d{6}", accession):
            continue
        if not re.fullmatch(r"[\w.-]+\.(?:html?|pdf)", name, re.I):
            continue
        yield form, accession, name, filed, period


def sec_candidates(client, emit, *, cik, filing_limit, exhibit_limit, date_from, date_to):
    padded = f"{int(cik):010d}"
    response = client.json(f"https://data.sec.gov/submissions/CIK{padded}.json")
    filings = response["filings"]
    publisher = response.get("name") or f"SEC CIK {padded}"
    family = f"sec:{padded}"
    rows = list(_sec_filing_rows(filings["recent"], date_from, date_to))
    for part in filings.get("files", []):
        if len(rows) >= filing_limit:
            break
        if (part.get("filingTo", "") < date_from or part.get("filingFrom", "") > date_to
                or not re.fullmatch(r"CIK\d{10}-submissions-\d+\.json", part.get("name", ""))):
            continue
        history = client.json(f"https://data.sec.gov/submissions/{part['name']}")
        rows.extend(_sec_filing_rows(history, date_from, date_to))
    seen = set()
    for form, accession, name, filed, period in sorted(rows, key=lambda item: item[3], reverse=True):
        if len(seen) >= filing_limit:
            break
        if accession in seen:
            continue
        seen.add(accession)
        base = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession.replace('-', '')}/"
        context = dict(channel="sec", publisher=publisher, family=family, bundle=f"{family}:{accession}",
                       source_page=f"{base}{accession}-index.htm", reason="same EDGAR filing accession",
                       topic="finance", terms=SEC_DOCS, title=f"{publisher} {form}", released=filed,
                       related={"cik": padded, "accession": accession, "form": form, "report_period": period})
        yield emit(base + quote(name), **context, role="filing")
        if form != "8-K" or not exhibit_limit:
            continue
        try:
            directory = client.json(base + "index.json")
        except (OSError, ValueError) as exc:
            client.note(base + "index.json", exc)
            continue
        exhibits = [
            row["name"] for row in directory.get("directory", {}).get("item", [])
            if SEC_EXHIBIT.match(row.get("name", "")) and re.fullmatch(r"[\w.-]+", row.get("name", ""))
        ]
        for exhibit in exhibits[:exhibit_limit]:
            yield emit(base + quote(exhibit), **context, role="exhibit")
    if seen:
        yield emit(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{padded}.json",
                   channel="sec", publisher=publisher, family=family, bundle=f"{family}:xbrl",
                   source_page=f"https://www.sec.gov/edgar/browse/?CIK={int(cik)}",
                   reason="company-level XBRL reference; not pinned to a filing",
                   topic="finance", terms=SEC_DOCS, title=f"{publisher} Company Facts",
                   role="company_xbrl", related={"cik": padded})


def oer_candidates(client, emit, *, pages, page_size):
    # OTL's catalog labels do not necessarily identify a Creative Commons version.
    accepted = {"Attribution", "No Rights Reserved"}
    for page in range(1, pages + 1):
        query = urlencode([("page", page), ("per_page", page_size),
                           *[("licenses[]", value) for value in sorted(accepted)]])
        body = client.json(OER + "textbooks.json?" + query)
        rows = body.get("data", [])
        if not rows:
            break
        for row in rows:
            if row.get("license") not in accepted or "id" not in row:
                continue
            book = f"oer:otl:{row['id']}"
            terms = row.get("license_url") or row.get("licenseUrl")
            title = row.get("title") or book
            page_url = row.get("url") or OER + f"textbooks/{row['id']}"
            publisher = next((p["name"] for p in row.get("publishers") or [] if p.get("name")), "unknown")
            subjects = [s["name"] for s in row.get("subjects") or [] if s.get("name")]
            for item in row.get("formats") or []:
                if item.get("type", "").casefold() not in {"pdf", "epub", "odf"} or not item.get("url"):
                    continue
                # Some OTL entries marked PDF are publisher landing pages. Do not guess a file from that label.
                yield emit(item["url"], channel="oer", publisher=publisher, family=book, bundle=book,
                           source_page=page_url, reason="formats listed for the same textbook edition",
                           topic=subjects[0] if subjects else "education", terms=terms,
                           title=title, role="textbook", related={"otl_id": row["id"], "license_label": row["license"]})
        links = body.get("links") or {}
        if "next" in links and not links["next"]:
            break


def cc_rows(client, *, prefix, crawl, page_limit, page_size):
    indexes = client.json(CC_INDEX + "collinfo.json")
    index = next((item for item in indexes if not crawl or item["id"] == crawl), None)
    if not index:
        raise ValueError(f"Unknown Common Crawl index {crawl}")
    endpoint = index["cdx-api"]
    if urlsplit(endpoint).hostname != "index.commoncrawl.org":
        raise ValueError("Invalid Common Crawl index endpoint")
    # A restricted prefix with list pagination keeps this suitable for sampling.
    params = {"url": prefix, "matchType": "prefix", "output": "json", "pageSize": page_size}
    for page in range(page_limit):
        try:
            body = client.text(endpoint + "?" + urlencode({**params, "page": page}))
        except OSError as exc:
            if getattr(exc, "code", None) == 404:
                break
            raise
        if not body.strip():
            break
        for line in body.splitlines():
            if line.strip():
                yield {**json.loads(line), "crawl": index["id"]}


def cc_candidates(rows, emit, *, publisher=None, topic="cross-domain", license_reference=None):
    for row in rows:
        url = row.get("url")
        if not url or str(row.get("status", row.get("fetch_status", ""))) != "200":
            continue
        if row.get("content_truncated"):
            continue
        host = urlsplit(url).hostname
        if not host:
            continue
        parsed = urlsplit(url)
        parent = host + parsed.path.rsplit("/", 1)[0]
        yield emit(url, channel="commoncrawl", publisher=publisher or host,
                   family=f"cc:{parent}", bundle=f"cc:{url}", source_page=url,
                   reason="indexed URL only; no co-publication evidence", topic=topic,
                   terms=license_reference, role="indexed_document",
                   media_type=(row.get("mime-detected") or row.get("content_mime_detected")
                               or row.get("mime") or row.get("content_mime_type")),
                   related={"crawl": row.get("crawl"),
                            "captured_at": row.get("timestamp") or row.get("fetch_time"),
                            "warc_record": {
                                "filename": row.get("filename") or row.get("warc_filename"),
                                "offset": row.get("offset", row.get("warc_record_offset")),
                                "length": row.get("length", row.get("warc_record_length")),
                            }})


def sec_date_bounds(since, until):
    start, end = date.fromisoformat(since), date.fromisoformat(until)
    if start > end:
        raise ValueError("SEC start date must precede the end date")
    return start.isoformat(), end.isoformat()
