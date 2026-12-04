#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PYTHON="${OFFICE_PYTHON:-python3}"
if [[ "${1:-}" == --help ]]; then
    echo 'Usage: bash data-synthesis/run.sh [--demo] [--limit N] [--workers N] [--out PATH]'
    exit 0
fi
"$PYTHON" -c 'import sys; sys.exit("Python 3.11+ is required") if sys.version_info < (3, 11) else None'

provider=()
if [[ -n "${MOONSHOT_API_KEY:-}" && -z "${OPENROUTER_API_KEY:-}" ]]; then
    provider=(--base-url "${MOONSHOT_BASE_URL:-https://api.moonshot.ai/v1}" --model kimi-k2.6)
elif [[ -z "${OPENROUTER_API_KEY:-}" ]]; then
    read -rsp 'OpenRouter API key: ' OPENROUTER_API_KEY
    echo
    export OPENROUTER_API_KEY
fi

if [[ "${1:-}" == --demo ]]; then
    shift
    packages="$ROOT/examples/demo/source_packages.jsonl"
    out="$ROOT/generated/demo"
else
    packages="${OFFICE_SEED_PACKAGES:-$ROOT/datasets/seed-screen/source_packages.jsonl}"
    out="$ROOT/generated/batch"
fi

bash "$ROOT/scripts/setup-upstream.sh"
export OFFICE_RUNTIME_IMAGE="${OFFICE_RUNTIME_IMAGE:-ghcr.io/neuqrui/agent-data-synthesis:runtime-1}"
export OFFICE_SYNTH_IMAGE="${OFFICE_SYNTH_IMAGE:-ghcr.io/neuqrui/agent-data-synthesis:synth-1}"
for image in "$OFFICE_RUNTIME_IMAGE" "$OFFICE_SYNTH_IMAGE"; do
    if ! docker image inspect "$image" > /dev/null 2>&1; then
        if ! docker pull "$image"; then
            bash "$ROOT/data-synthesis/docker/build.sh"
            break
        fi
    fi
done
if [[ "$packages" == "$ROOT/datasets/seed-screen/source_packages.jsonl" && ! -s "$packages" ]]; then
    bash "$ROOT/scripts/download-seeds.sh"
fi

exec "$PYTHON" -B "$ROOT/data-synthesis/office-task-pipeline/generate_batch.py" \
    --packages "$packages" --out "$out" --workers 2 "${provider[@]}" \
    --precheck-review-endpoints "${VERIFIER_PRECHECK_ENDPOINTS-http://127.0.0.1:18522/v1,http://127.0.0.1:18523/v1}" "$@"
