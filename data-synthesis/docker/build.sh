#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
RUNTIME_IMAGE="${OFFICE_RUNTIME_IMAGE:-office-runtime:1}"
SYNTH_IMAGE="${OFFICE_SYNTH_IMAGE:-office-synth:1}"

docker build -t "$RUNTIME_IMAGE" "$ROOT/runtime"
docker build --build-arg "RUNTIME_IMAGE=$RUNTIME_IMAGE" -t "$SYNTH_IMAGE" "$ROOT/synth"
docker run --rm "$SYNTH_IMAGE" opencode --version
docker run --rm "$RUNTIME_IMAGE" python -c 'import openpyxl, odf, docx, pptx'
