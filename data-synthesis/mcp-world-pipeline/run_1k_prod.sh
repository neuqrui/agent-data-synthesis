#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
exec "${PYTHON:-python3}" -B "$root/workflow/run.py" synthesize --route mcp --count 1000 "$@"
