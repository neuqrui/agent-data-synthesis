#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
exec "${OFFICE_PYTHON:-python3}" -B "$ROOT/office-task-pipeline/pipeline.py" generate "$@"
