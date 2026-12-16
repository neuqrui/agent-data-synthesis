#!/usr/bin/env bash
# One served checkpoint per output directory. Run from the synthesis checkout.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
root="$(cd "$here/../.." && pwd)"
work="${WORK_DATA:-$root/generated/general-work}"
py="${PYTHON:-python3}"
: "${MODEL:?Set the served model ID}" "${BASE_URL:?Set the OpenAI compatible /v1 URL}"
if [[ -z "${STANDARD_BASE_URL:-}" ]]; then STANDARD_BASE_URL="$BASE_URL"; fi
tag="${1:?Provide a unique experiment label}"
[[ "$tag" =~ ^[a-zA-Z0-9_][a-zA-Z0-9._-]*$ ]] || exit 2
dir="$work/results/$tag"
mkdir -p "$work/results"
mkdir "$dir"
if ! MODEL_TIMEOUT=600 MODEL_REASONING_EFFORT="" MODEL_EXTRA_BODY="{}" SCOPE=full \
    bash "$root/benchmarks/OfficeQA-Pro/run.sh" --output "$dir" --max-tokens 32768 \
    --model "$MODEL" --base-url "$STANDARD_BASE_URL" --workers 12; then
    # ToolSpace also returns 1 when one or more questions have no score.
    "$py" - "$dir/officeqa-pro/summary.json" <<'CHECK'
import json, sys
from pathlib import Path
summary = json.loads(Path(sys.argv[1]).read_text())
if not summary.get("full_suite") or len(summary["tasks"]) != 133 or not summary["scored"]:
    raise SystemExit("Incomplete OfficeQA-Pro run")
print("OfficeQA-Pro reported errors. Retaining all 133 tasks, missing rewards count as zero.", file=sys.stderr)
CHECK
fi
export OPENCODE_DISABLE_PRUNE=1
"$py" "$here/eval_officeqa_opencode_docker.py" --model "$MODEL" --base-url "$BASE_URL" \
    --out-dir "$dir/opencode" --timeout 2400 --concurrency 12 --turn-tokens 32768 \
    --context-limit 262144 --temperature 0.0 --disable-prune --image office-synth:1 \
    --with-officeqa-tools --allow-network --resume
for suite in mcp23 office30; do
    timeout=1200
    if [[ "$suite" == office30 ]]; then timeout=1800; fi
    "$py" -B "$root/data-synthesis/office-task-pipeline/infer.py" --tasks "$work/$suite.txt" \
        --output "$dir/$suite" --model "$MODEL" --base-url "$BASE_URL" --harness opencode \
        --temperature 0.7 --max-tokens 32768 --enable-thinking --workers 8 \
        --timeout "$timeout" --offline --verify
done
"$py" "$here/summarize.py" --run "$tag" "$dir" --csv "$dir/scores.csv"
