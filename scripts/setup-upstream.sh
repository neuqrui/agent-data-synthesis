#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
UPSTREAM="https://github.com/ifm-ai/file-manipulation-pipeline.git"
REVISION="c0bcfb24c0ed093303d5990839db9c820537bd9c"
VENDOR="$ROOT/data-synthesis/vendor"
DEST="$VENDOR/file-manipulation-pipeline"

if [[ -e "$DEST" ]]; then
  if [[ "$(git -C "$DEST" rev-parse HEAD 2>/dev/null || true)" != "$REVISION" ]]; then
    echo "Unexpected checkout at $DEST. Preserve it separately before setting up the pinned dependency." >&2
    exit 1
  fi
else
  mkdir -p "$VENDOR"
  stage="$(mktemp -d "$VENDOR/.upstream.XXXXXX")"
  trap 'rm -rf -- "$stage"' EXIT
  git init -q "$stage"
  git -C "$stage" remote add origin "$UPSTREAM"
  git -C "$stage" fetch --depth 1 origin "$REVISION"
  git -C "$stage" checkout -q --detach FETCH_HEAD
  if ! "${OFFICE_PYTHON:-python3}" -c 'import os, sys; os.rename(sys.argv[1], sys.argv[2])' "$stage" "$DEST"; then
    [[ "$(git -C "$DEST" rev-parse HEAD 2>/dev/null || true)" == "$REVISION" ]]
  fi
fi
printf 'Using file-manipulation-pipeline at %s\n' "$REVISION"
