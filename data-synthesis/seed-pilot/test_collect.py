"""Offline regressions for catalog formats, publication groups and collection."""

from collections import Counter, deque
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
from urllib.request import Request
from zipfile import ZipFile

import collect
from seed_http import PublicHTTP, _Redirects
from source_adapters import cc_candidates, cc_rows, datagov_candidates, oer_candidates, sec_candidates


class FixtureHTTP:
    def __init__(self, replies):
        self.replies = iter(replies)
        self.errors = []
        self.requests = []

    def json(self, url, **kwargs):
        self.requests.append((url, kwargs))
        return next(self.replies)

    text = json

    def note(self, source, error):
        self.errors.append((source, error))


def representative(url, bundle):
    return collect.attachment(
        url, publisher="publisher", family="family", bundle=bundle, source_page="https://www.eia.gov/",
        reason="release page", topic="energy", terms=None,
    )


class CatalogTests(unittest.TestCase):
    def test_datagov_cursor_and_document_roles(self):
        record = {"identifier": "set1", "publisher": "Agency", "dcat": {
            "accessLevel": "public", "license": "https://example.org/license",
            "distribution": [{"downloadURL": "https://example.org/endpoint", "mediaType": "text/csv",
                              "describedBy": "https://example.org/dictionary.pdf"}],
        }}
        client = FixtureHTTP([{"results": [record], "after": "token&cursor"},
                              {"results": [{"identifier": "closed", "dcat": {"accessLevel": "non-public"}}]}])
        rows = list(datagov_candidates(client, collect.attachment, query="transit", topic="transport",
                                       pages=2, page_size=2, api_key="test-key"))
        self.assertEqual([row["role"] for row in rows], ["data", "data_dictionary"])
        self.assertEqual({row["bundle_id"] for row in rows}, {"datagov:set1"})
        self.assertEqual(rows[0]["file_ext"], "csv")
        self.assertEqual(parse_qs(urlsplit(client.requests[1][0]).query)["after"], ["token&cursor"])

    def test_sec_exhibit_is_scoped_to_filing(self):
        primary = {"name": "Company", "filings": {"recent": {
            "form": ["8-K", "10-Q"], "accessionNumber": ["0000000001-26-000001", "0000000001-24-000003"],
            "primaryDocument": ["submission.htm", "older.htm"], "filingDate": ["2026-03-04", "2024-05-04"],
            "reportDate": ["2026-03-03", "2024-05-03"],
        }}}
        client = FixtureHTTP([primary, {"directory": {"item": [{"name": "ex99-1.htm"}, {"name": "design.css"}]}}])
        rows = list(sec_candidates(client, collect.attachment, cik="1", filing_limit=2, exhibit_limit=1,
                                   date_from="2025-01-01", date_to="2026-11-27"))
        self.assertEqual([row["role"] for row in rows], ["filing", "exhibit", "company_xbrl"])
        self.assertEqual(rows[0]["bundle_id"], rows[1]["bundle_id"])
        self.assertNotEqual(rows[0]["bundle_id"], rows[2]["bundle_id"])
        self.assertEqual(rows[0]["related"]["report_period"], "2026-03-03")

    def test_oer_rejects_restricted_titles_and_pdf_landing_pages(self):
        textbook = {"id": 6, "title": "Methods", "license": "Attribution", "formats": [
            {"type": "PDF", "url": "https://example.org/landing"},
            {"type": "PDF", "url": "https://example.org/methods.pdf"},
        ]}
        client = FixtureHTTP([{"data": [textbook, {**textbook, "id": 7, "license": "Attribution-NonCommercial"}],
                               "links": {"next": None}}])
        rows = [row for row in oer_candidates(client, collect.attachment, pages=3, page_size=10) if row]
        self.assertEqual([row["bundle_id"] for row in rows], ["oer:otl:6"])
        self.assertEqual(len(client.requests), 1)

    def test_cc_is_discovery_and_does_not_guess_a_bundle(self):
        index = {"id": "CC-MAIN-test", "cdx-api": "https://index.commoncrawl.org/CC-MAIN-test-index"}
        captures = "\n".join(json.dumps({"url": url, "status": "200", "mime-detected": "application/pdf",
                                        "offset": 0, "filename": "capture.warc.gz"})
                             for url in ("https://www.eia.gov/archive/a", "https://www.eia.gov/archive/b"))
        client = FixtureHTTP([[index], captures])
        rows = list(cc_candidates(cc_rows(client, prefix="https://www.eia.gov/archive/", crawl=None,
                                         page_limit=1, page_size=1), collect.attachment))
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["source_family"], rows[1]["source_family"])
        self.assertNotEqual(rows[0]["bundle_id"], rows[1]["bundle_id"])
        self.assertEqual(rows[0]["related"]["warc_record"]["offset"], 0)


class CollectorTests(unittest.TestCase):
    def test_refuses_non_allowlisted_redirect(self):
        client = PublicHTTP({"www.eia.gov"})
        redirects = _Redirects(client.allowed)
        req = Request("https://www.eia.gov/outlooks/")
        with self.assertRaisesRegex(ValueError, "allowlist"):
            redirects.redirect_request(req, None, 302, "Moved", {}, "https://127.0.0.1/a.pdf")
        self.assertFalse(client.allowed("https://www.eia.gov@localhost/a.pdf"))

    def test_discovery_merges_identical_urls_without_dropping_bundle_memberships(self):
        url = "https://www.eia.gov/a.pdf"
        rows = collect.candidates_from_queues(
            [[representative(url, "first")], [representative(url, "second")]], FixtureHTTP([]), 10,
        )
        self.assertEqual({row["bundle_id"] for row in collect.memberships(rows[url])}, {"first", "second"})

    def test_acquire_deduplicates_and_reports_bundles(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "blobs").mkdir()
            fixture = root / "input.pdf"
            fixture.write_bytes(b"%PDF-1.7\n%%EOF\n")
            url1, url2 = "https://www.eia.gov/a.pdf", "https://www.eia.gov/b.pdf"
            result = [
                collect.acquire(PublicHTTP({"www.eia.gov"}), representative(url, bundle),
                                root / "blobs", {url: fixture})
                for url, bundle in [(url1, "release-a"), (url2, "release-b")]
            ]
            report = collect.summarize(root, dict(zip((url1, url2), result)), 2, [], {}, 0)
            self.assertEqual(report["unique_files"], 1)
            self.assertEqual(report["bundles"], 2)
            self.assertEqual(len(list((root / "blobs").iterdir())), 1)

    def test_resume_keeps_downloads_and_does_not_redownload(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            remotes = ["https://www.eia.gov/file1.pdf", "https://www.eia.gov/file2.pdf"]
            files = [root / "pdf1", root / "pdf2"]
            for i, path in enumerate(files):
                path.write_bytes(f"%PDF-1.7\nversion {i}\n%%EOF\n".encode())
            manifest = root / "discovery.json"
            manifest.write_text(json.dumps({"candidates": [representative(u, "release") for u in remotes]}))
            args = ["collect.py", "--out", directory, "--from-manifest", str(manifest), "--limit", "1"]
            with patch("sys.argv", args), patch.object(collect, "pilot_records", return_value=dict(zip(remotes, files))):
                self.assertEqual(collect.main(), 0)
            args[-1] = "2"
            with patch("sys.argv", args), patch.object(collect, "pilot_records", return_value=dict(zip(remotes, files))):
                self.assertEqual(collect.main(), 0)
            self.assertEqual(len((root / "files.jsonl").read_text().splitlines()), 2)
            self.assertEqual(len(json.loads((root / "bundles.json").read_text())[0]["file_ids"]), 2)

    def test_blob_is_shared_when_same_bytes_have_different_extensions(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            blobs = root / "blobs"
            blobs.mkdir()
            fixture = root / "workbook"
            with ZipFile(fixture, "w") as archive:
                archive.writestr("xl/workbook.xml", "<workbook/>")
            sources = ["https://www.eia.gov/a.xlsx", "https://www.eia.gov/a.zip"]
            client = PublicHTTP({"www.eia.gov"})
            paths = [collect.acquire(client, representative(url, "release"), blobs,
                                     dict.fromkeys(sources, fixture))["local_path"] for url in sources]
            self.assertEqual(paths[0], paths[1])

    def test_batch_reserves_quota_slots(self):
        first = representative("https://www.eia.gov/a.pdf", "one")
        second = representative("https://www.eia.gov/b.pdf", "two")
        pending = deque([first, second])
        self.assertEqual(collect.take_batch(pending, Counter(), Counter(), {"official": 1}, 1, 4), [first])
        self.assertEqual(list(pending), [second])


if __name__ == "__main__":
    unittest.main()
