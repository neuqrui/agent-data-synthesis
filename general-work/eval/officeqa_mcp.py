#!/usr/bin/env python3
"""Zero-dependency stdio MCP server exposing official OfficeQA-Pro tools
(search_corpus, read_document, web_search, submit_answer) inside Docker."""
from __future__ import annotations

import argparse
import json
import sys
import types
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

# Stub optional third-party imports used only by evaluate.py CLI runner
for _mod in ("dotenv", "openai"):
    if _mod not in sys.modules:
        _m = types.ModuleType(_mod)
        _m.load_dotenv = lambda *a, **k: None
        _m.OpenAI = object
        sys.modules[_mod] = _m

sys.path.insert(0, "/opt/officeqa_code")
import evaluate  # noqa: E402

TOOLS = [
    {
        "name": "search_corpus",
        "description": (
            "Search the local U.S. Treasury Bulletin corpus using full-text BM25 index. "
            "Use distinctive keywords, years, and table titles to locate exact files, pages, and element IDs."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search keywords (e.g. \"national defense 1940 expenditures\")."},
                "max_results": {"type": "integer", "description": "Maximum search hits to return (1-20, default 8).", "default": 8},
            },
            "required": ["query"],
        },
    },
    {
        "name": "read_document",
        "description": (
            "Read a local parsed Treasury Bulletin JSON document by filename (e.g. treasury_bulletin_1941_01.json or .txt), "
            "optionally specifying page number or exact element_id returned by search_corpus."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "filename": {"type": "string", "description": "Document filename shown by search_corpus."},
                "page": {"type": "integer", "description": "Optional 1-based page number to read."},
                "element_id": {"type": "integer", "description": "Optional exact element_id returned by search_corpus."},
                "max_chars": {"type": "integer", "description": "Optional character cap (default 18000)."},
            },
            "required": ["filename"],
        },
    },
    {
        "name": "web_search",
        "description": (
            "Search the public web when the local Treasury Bulletin corpus is insufficient "
            "(e.g., external CPI/inflation series or reference definitions)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Web search query."},
                "max_results": {"type": "integer", "description": "Max results (1-10, default 5).", "default": 5},
            },
            "required": ["query"],
        },
    },
    {
        "name": "submit_answer",
        "description": (
            "Submit your final verified concise answer. Writes the answer to /work/answer.txt for official grading."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "answer": {"type": "string", "description": "Concise final answer matching the requested units and rounding."},
                "rationale": {"type": "string", "description": "Optional brief explanation of sources and calculation."},
            },
            "required": ["answer"],
        },
    },
]


def do_web_search(query: str, max_results: int = 5) -> str:
    query = str(query or "").strip()
    if not query:
        return "web_search requires a query."
    try:
        from ddgs import DDGS  # type: ignore
        results = DDGS(timeout=15).text(query, max_results=max(1, min(int(max_results), 10)))
        if not results:
            return "No web results found."
        lines = []
        for idx, item in enumerate(results, 1):
            lines.append(f"{idx}. {item.get(title, )}\n   URL: {item.get(href, )}\n   {item.get(body, )}")
        return "\n".join(lines)
    except ImportError:
        pass
    except Exception as exc:
        return f"web_search failed: {type(exc).__name__}: {exc}"

    # Fallback: DuckDuckGo Instant Answer / HTML via stdlib urllib
    try:
        url = "https://api.duckduckgo.com/?" + urllib.parse.urlencode({"q": query, "format": "json", "no_html": 1})
        req = urllib.request.Request(url, headers={"User-Agent": "OfficeQA-Agent/1.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="ignore"))
        out = []
        if data.get("AbstractText"):
            out.append(f"Abstract: {data[AbstractText]} ({data.get(AbstractURL, )})")
        for topic in (data.get("RelatedTopics") or [])[:max_results]:
            if isinstance(topic, dict) and topic.get("Text"):
                out.append(f"- {topic[Text]} ({topic.get(FirstURL, )})")
        return "\n".join(out) if out else "No instant web results returned."
    except Exception as exc:
        return f"web_search unavailable (network/proxy): {type(exc).__name__}: {exc}"


def send(msg: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(msg, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", required=True)
    ap.add_argument("--index", required=True)
    ap.add_argument("--answer-file", default="/work/answer.txt")
    args = ap.parse_args()

    store = evaluate.CorpusStore(Path(args.corpus), Path(args.index), 18000, ensure_index=False)
    ans_path = Path(args.answer_file)

    for raw in sys.stdin:
        raw = raw.strip()
        if not raw:
            continue
        try:
            req = json.loads(raw)
        except Exception:
            continue
        req_id = req.get("id")
        method = req.get("method", "")
        params = req.get("params") or {}

        if method == "initialize":
            send({
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": params.get("protocolVersion", "2024-11-05"),
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "officeqa-mcp", "version": "1.0.0"},
                },
            })
        elif method == "notifications/initialized":
            continue
        elif method == "ping":
            send({"jsonrpc": "2.0", "id": req_id, "result": {}})
        elif method == "tools/list":
            send({"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}})
        elif method == "tools/call":
            name = params.get("name", "")
            targs = params.get("arguments") or {}
            try:
                if name == "search_corpus":
                    text = store.search(
                        str(targs.get("query", "")),
                        max_results=int(targs.get("max_results", 8)),
                    )
                elif name == "read_document":
                    text = store.read(
                        str(targs.get("filename", "")),
                        page=int(targs["page"]) if targs.get("page") is not None else None,
                        max_chars=int(targs["max_chars"]) if targs.get("max_chars") is not None else None,
                        element_id=int(targs["element_id"]) if targs.get("element_id") is not None else None,
                    )
                elif name == "web_search":
                    text = do_web_search(
                        str(targs.get("query", "")),
                        max_results=int(targs.get("max_results", 5)),
                    )
                elif name == "submit_answer":
                    ans = str(targs.get("answer", "")).strip()
                    ans_path.parent.mkdir(parents=True, exist_ok=True)
                    ans_path.write_text(ans + "\n", encoding="utf-8")
                    text = f"Answer submitted and saved to {ans_path}: {ans}"
                else:
                    text = f"Unknown tool: {name}"
                send({
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {"content": [{"type": "text", "text": text}], "isError": False},
                })
            except Exception as exc:
                send({
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {"content": [{"type": "text", "text": f"Tool error: {type(exc).__name__}: {exc}"}], "isError": True},
                })
        elif req_id is not None:
            send({"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}})


if __name__ == "__main__":
    main()
