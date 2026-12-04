#!/usr/bin/env python3
"""Stdio MCP server exposing a stateful, searchable Markdown Wiki / Policy Knowledge Base."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
from pathlib import Path

from mcp.server.mcpserver import MCPServer


def _safe_slug(doc_id: str) -> str:
    clean = re.sub(r"[^A-Za-z0-9._-]+", "_", doc_id.strip())
    if not clean or clean in (".", ".."):
        raise ValueError(f"Invalid doc_id: {doc_id!r}")
    if not clean.endswith(".md"):
        clean += ".md"
    return clean


def build_server(kb_dir: Path, *, server_name: str = "wiki_kb", readonly: bool = False) -> MCPServer:
    kb_dir.mkdir(parents=True, exist_ok=True)
    server = MCPServer(server_name)

    def kb_list_docs() -> str:
        """List all documents in the company knowledge base with title, size, and first line."""
        docs = []
        for p in sorted(kb_dir.glob("*.md")):
            text = p.read_text(encoding="utf-8", errors="replace")
            first_line = next((l.strip().lstrip("# ") for l in text.splitlines() if l.strip()), p.stem)
            docs.append({"doc_id": p.stem, "filename": p.name, "title": first_line[:140], "chars": len(text)})
        return json.dumps({"count": len(docs), "documents": docs}, ensure_ascii=False)

    def kb_search(query: str, max_results: int = 5) -> str:
        """Search all knowledge base documents by keywords and return matching excerpts."""
        tokens = [t.lower() for t in re.findall(r"[A-Za-z0-9_]+", query) if len(t) >= 2]
        hits = []
        for p in sorted(kb_dir.glob("*.md")):
            text = p.read_text(encoding="utf-8", errors="replace")
            low = text.lower()
            score = sum(low.count(t) for t in tokens)
            if score > 0:
                lines = [l for l in text.splitlines() if any(t in l.lower() for t in tokens)]
                hits.append({
                    "doc_id": p.stem,
                    "score": score,
                    "matching_lines": lines[:8],
                })
        hits.sort(key=lambda x: -x["score"])
        return json.dumps({"query": query, "results": hits[:max(1, min(max_results, 20))]}, ensure_ascii=False)

    def kb_read_doc(doc_id: str) -> str:
        """Read the full Markdown content of a knowledge base document by doc_id."""
        try:
            path = kb_dir / _safe_slug(doc_id)
        except ValueError as exc:
            return json.dumps({"error": str(exc)})
        if not path.is_file():
            return json.dumps({"error": f"Document not found: {doc_id}", "available": [p.stem for p in sorted(kb_dir.glob("*.md"))]})
        return json.dumps({"doc_id": path.stem, "content": path.read_text(encoding="utf-8")}, ensure_ascii=False)

    server.add_tool(kb_list_docs)
    server.add_tool(kb_search)
    server.add_tool(kb_read_doc)

    if not readonly:
        def kb_write_doc(doc_id: str, content: str, mode: str = "replace") -> str:
            """Create, replace, or append to a Markdown document in the knowledge base (mode: replace|append)."""
            try:
                path = kb_dir / _safe_slug(doc_id)
            except ValueError as exc:
                return json.dumps({"error": str(exc)})
            if mode == "append" and path.is_file():
                prev = path.read_text(encoding="utf-8")
                final = prev.rstrip() + "\n\n" + content.strip() + "\n"
            else:
                final = content.rstrip() + "\n"
            tmp = path.with_suffix(path.suffix + f".tmp.{os.getpid()}")
            tmp.write_text(final, encoding="utf-8")
            os.replace(tmp, path)
            return json.dumps({"success": True, "doc_id": path.stem, "chars": len(final)}, ensure_ascii=False)

        server.add_tool(kb_write_doc)

    return server


def dump_tool_schemas(server: MCPServer, schema_out: Path, server_name: str) -> None:
    tools = asyncio.run(server.list_tools())
    entries = []
    for t in tools:
        sch = getattr(t, "input_schema", None) or {"type": "object", "properties": {}}
        entries.append({
            "server": server_name,
            "raw_name": t.name,
            "type": "function",
            "function": {"name": t.name, "description": t.description or t.name, "parameters": sch},
        })
    schema_out.parent.mkdir(parents=True, exist_ok=True)
    tmp = schema_out.with_suffix(schema_out.suffix + f".tmp.{os.getpid()}")
    tmp.write_text(json.dumps(entries, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, schema_out)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--kb-dir", type=Path, required=True)
    p.add_argument("--server-name", default="wiki_kb")
    p.add_argument("--readonly", action="store_true")
    p.add_argument("--schema-out", type=Path, default=None)
    p.add_argument("--dump-only", action="store_true")
    args = p.parse_args()
    srv = build_server(args.kb_dir, server_name=args.server_name, readonly=args.readonly)
    if args.schema_out is not None:
        dump_tool_schemas(srv, args.schema_out, args.server_name)
    if args.dump_only:
        return
    srv.run(transport="stdio")


if __name__ == "__main__":
    main()
