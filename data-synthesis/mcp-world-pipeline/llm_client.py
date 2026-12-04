#!/usr/bin/env python3
"""OpenAI-compatible LLM client supporting multi-endpoint local vLLM and rate-limited remote APIs (e.g. GLM-5.3)."""

from __future__ import annotations

import json
import os
import re
import threading
import time
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from pipeline import credential_env, request_body_for_endpoint


class TokenBucketRateLimiter:
    """Thread-safe RPM rate limiter for remote APIs (e.g. 60 RPM GLM-5.3)."""

    def __init__(self, rpm: float) -> None:
        self.rpm = float(rpm)
        self.min_interval = 60.0 / self.rpm if self.rpm > 0 else 0.0
        self._lock = threading.Lock()
        self._next_allowed = 0.0

    def acquire(self) -> None:
        if self.min_interval <= 0:
            return
        with self._lock:
            now = time.monotonic()
            wait = self._next_allowed - now
            if wait > 0:
                self._next_allowed += self.min_interval
            else:
                self._next_allowed = now + self.min_interval
        if wait > 0:
            time.sleep(wait)


class EndpointPool:
    """Least-loaded endpoint selector with optional global RPM limiter."""

    def __init__(self, endpoints: list[str], rpm_limit: float = 0.0) -> None:
        self._endpoints = [e.rstrip("/") for e in endpoints]
        self._inflight = {e: 0 for e in self._endpoints}
        self._rr = 0
        self._lock = threading.Lock()
        self.limiter = TokenBucketRateLimiter(rpm_limit) if rpm_limit > 0 else None

    def acquire(self) -> str:
        with self._lock:
            min_load = min(self._inflight.values())
            n = len(self._endpoints)
            for off in range(n):
                idx = (self._rr + off) % n
                url = self._endpoints[idx]
                if self._inflight[url] == min_load:
                    self._inflight[url] += 1
                    self._rr = (idx + 1) % n
                    return url
            url = self._endpoints[0]
            self._inflight[url] += 1
            return url

    def release(self, url: str) -> None:
        with self._lock:
            self._inflight[url] = max(0, self._inflight[url] - 1)


def strip_thinking(text: str) -> str:
    if "</think>" in text:
        return text.split("</think>")[-1].strip()
    return text.strip()


def extract_json_block(text: str) -> Any:
    cleaned = strip_thinking(text)
    # Try fenced json block first
    m = re.search(r"```(?:json)?\s*\n(.*?)\n```", cleaned, re.DOTALL)
    candidates = [m.group(1).strip()] if m else []
    candidates.append(cleaned)
    # Also try outermost {...} or [...]
    for open_ch, close_ch in (("{", "}"), ("[", "]")):
        i = cleaned.find(open_ch)
        j = cleaned.rfind(close_ch)
        if i != -1 and j > i:
            candidates.append(cleaned[i : j + 1])
    last_err = None
    for cand in candidates:
        try:
            return json.loads(cand)
        except Exception as exc:
            last_err = exc
    raise ValueError(f"Failed to parse JSON from LLM output: {last_err}\nSnippet: {cleaned[:500]}")


def extract_python_block(text: str) -> str:
    cleaned = strip_thinking(text)
    blocks = re.findall(r"```(?:python|py)?\s*\n(.*?)\n```", cleaned, re.DOTALL)
    if blocks:
        best = max(blocks, key=len)
        return best.strip() + "\n"
    # Fallback: strip opening fence even if closing fence is absent
    cleaned = re.sub(r"^.*?```(?:python|py)?\s*\n", "", cleaned, count=1, flags=re.DOTALL)
    cleaned = re.sub(r"\n```.*$", "", cleaned, flags=re.DOTALL)
    return cleaned.strip() + "\n"


def chat_completion(
    *,
    base_url: str,
    model: str,
    messages: list[dict[str, Any]],
    api_key: str | None = None,
    temperature: float = 0.4,
    max_tokens: int = 8192,
    timeout: int = 300,
    extra_body: dict[str, Any] | None = None,
    limiter: TokenBucketRateLimiter | None = None,
    max_retries: int = 5,
) -> str:
    url = base_url.rstrip("/") + "/chat/completions"
    cap = os.environ.get("SYNTH_API_OUTPUT_TOKENS")
    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": min(max_tokens, int(cap)) if cap else max_tokens,
    }
    if extra_body:
        payload.update(request_body_for_endpoint(base_url, extra_body))
    data = json.dumps(payload).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    key_env = credential_env(base_url)
    api_key = api_key or (os.environ.get(key_env) if key_env else None)
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    else:
        headers["Authorization"] = "Bearer dummy"

    for attempt in range(max_retries):
        if limiter is not None:
            limiter.acquire()
        req = Request(url, data=data, headers=headers, method="POST")
        try:
            with urlopen(req, timeout=timeout) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            choice = body["choices"][0]["message"]
            content = choice.get("content") or ""
            if not content and choice.get("reasoning_content"):
                # Fallback if upstream reasoning parser placed everything in reasoning_content
                content = choice["reasoning_content"]
            return content
        except HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="replace")[:500]
            if exc.code in (429, 500, 502, 503, 504) and attempt + 1 < max_retries:
                backoff = min(60.0, 2.0 ** (attempt + 1))
                time.sleep(backoff)
                continue
            raise RuntimeError(f"HTTP {exc.code} from {url}: {err_body}") from exc
        except (URLError, TimeoutError, OSError) as exc:
            if attempt + 1 < max_retries:
                time.sleep(min(30.0, 2.0 ** (attempt + 1)))
                continue
            raise RuntimeError(f"Network error calling {url}: {exc}") from exc
    raise RuntimeError(f"Exhausted retries calling {url}")
