"""Bounded HTTP access for the raw seed collector."""

from collections import defaultdict
from http.client import HTTPException
import json
import re
from threading import Lock
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import BaseHandler, HTTPRedirectHandler, Request, build_opener


def valid_host(host):
    return bool(re.fullmatch(r"(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]*", host))


def source_host(url):
    try:
        parsed = urlsplit(url)
        if parsed.scheme == "https" and parsed.hostname and parsed.netloc.lower() == parsed.hostname:
            return parsed.hostname if valid_host(parsed.hostname) else None
    except ValueError:
        pass
    return None


class _Redirects(HTTPRedirectHandler):
    def __init__(self, allowed):
        self.allowed = allowed

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not self.allowed(newurl):
            raise ValueError("redirected outside the source allowlist")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class _Throttle(BaseHandler):
    def __init__(self, sec_user_agent):
        self.sec_user_agent = sec_user_agent
        self.lock = Lock()
        self.next_request = defaultdict(float)

    def https_request(self, request):
        host = source_host(request.full_url)
        bucket = "sec.gov" if host and host.endswith(".sec.gov") else host
        if bucket == "sec.gov" and not self.sec_user_agent:
            raise ValueError("Set SEC_USER_AGENT to a project name and contact email for EDGAR")
        request.add_unredirected_header(
            "User-Agent", self.sec_user_agent if bucket == "sec.gov" else "OfficeSeedCollector/1.0"
        )
        interval = 1.2 if bucket == "index.commoncrawl.org" else 0.5
        with self.lock:
            now = time.monotonic()
            due = max(now, self.next_request[bucket])
            self.next_request[bucket] = due + interval
        if due > now:
            time.sleep(due - now)
        return request


class PublicHTTP:
    def __init__(self, hosts, sec_user_agent=None):
        self.hosts = set(hosts)
        self.errors = []
        self.opener = build_opener(_Redirects(self.allowed), _Throttle(sec_user_agent))

    def allowed(self, url):
        return source_host(url) in self.hosts

    def note(self, source, error):
        self.errors.append({"source": getattr(error, "url", None) or source, "error": str(error)})

    def open(self, url, headers=None):
        if not self.allowed(url):
            raise ValueError("URL is outside the source allowlist")
        request = Request(url)
        for key, value in (headers or {}).items():
            # Authentication is for the catalog host alone, never an origin listed in a catalog record.
            if key.casefold() != "x-api-key" or not url.startswith("https://api.gsa.gov/technology/datagov/v4/"):
                raise ValueError("Unexpected credential destination or request header")
            request.add_unredirected_header(key, value)
        for attempt in range(2):
            try:
                return self.opener.open(request, timeout=25)
            except HTTPError as exc:
                if attempt or exc.code not in {429, 500, 502, 503, 504}:
                    raise
                retry_after = exc.headers.get("Retry-After")
                if retry_after and (not retry_after.isdecimal() or int(retry_after) > 15):
                    raise
                exc.close()
                time.sleep(int(retry_after) if retry_after else 3)

    def text(self, url, *, headers=None, max_bytes=24 * 1024**2):
        with self.open(url, headers) as response:
            content = response.read(max_bytes + 1)
        if len(content) > max_bytes:
            raise ValueError("source index exceeds the metadata size limit")
        return content.decode("utf-8-sig")

    def json(self, url, **kwargs):
        return json.loads(self.text(url, **kwargs))


FETCH_ERRORS = (OSError, HTTPException, ValueError, KeyError, TypeError)
