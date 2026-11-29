#!/bin/bash
# OpenCode keeps its session database under $HOME. The pipeline mounts a
# per-stage directory there so a later --continue sees the same session,
# and so concurrent tasks do not share one database.
set -euo pipefail
export HOME="${HOME:-/tmp/home}"
export XDG_DATA_HOME="${XDG_DATA_HOME:-$HOME}"
export UV_CACHE_DIR="${UV_CACHE_DIR:-$HOME/uv-cache}"
mkdir -p "$HOME" "$UV_CACHE_DIR"
cd /work
exec "$@"
