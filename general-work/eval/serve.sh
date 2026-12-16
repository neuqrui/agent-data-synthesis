#!/usr/bin/env bash
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
: "${MODEL:?Set the served model ID}" "${MODEL_PATH:?Set the local HF checkpoint directory}"
case "${1:-opencode}" in
    standard) length=131072; seqs=24; port=8011 ;;
    opencode) length=262144; seqs=20; BIND_HOST="${BIND_HOST:-$(ip -4 route get 1.1.1.1 | awk '{for(i=1;i<=NF;i++) if($i=="src") print $(i+1)}')}"; port=8012 ;;
    *) echo 'Expected standard or opencode' >&2; exit 2 ;;
esac
exec vllm serve "$MODEL_PATH" --served-model-name "$MODEL" --host "${BIND_HOST:-127.0.0.1}" \
    --port "${PORT:-$port}" --tensor-parallel-size 1 --language-model-only --gdn-prefill-backend triton \
    --max-model-len "$length" --gpu-memory-utilization 0.85 --max-num-seqs "$seqs" \
    --max-num-batched-tokens 16384 --enable-auto-tool-choice --tool-call-parser qwen3_coder \
    --reasoning-parser-plugin "$here/../../benchmarks/qwen3_safe_reasoning_parser.py" \
    --reasoning-parser qwen3_safe --enable-prefix-caching
