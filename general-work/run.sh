#!/usr/bin/env bash
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
root="$(dirname "$here")"
export DATA_SYNTHESIS="$root"
work="${WORK_DATA:-$root/generated/general-work}"
ua="${UNI_AGENT_DIR:-$root/generated/general-work/uni-agent}"
py="${PYTHON:-python3}"
mode="${1:-help}"
if (( $# )); then shift; fi
case "$mode" in
    sft|rl|config) "$py" "$here/splits.py" "$work" ;;
esac
case "$mode" in
    prepare) exec "$py" "$here/prepare.py" "$work" "$@" ;;
    sft)
        export TRAIN_FILE="$work/sft.parquet" MAX_LENGTH=98304 TRUNCATION=right SP_SIZE=1
        export TRAIN_BATCH_SIZE=8 LR=1e-5 TOTAL_EPOCHS=3 SAVE_FREQ=after_each_epoch TEST_FREQ=-1
        export LOGGER='["console","tensorboard"]' EXPERIMENT_NAME=qwen3_5_4b_general_work_sft_449
        export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
        exec bash "$ua/examples/office_sft/train_qwen3_5_4b_sft.sh" 2 "${SFT_OUT:-$work/sft-449}" model.use_fused_kernels=true "$@" ;;
    setup-rl) exec bash "$ua/examples/office_grpo/train_grpo.sh" setup ;;
    rl|config)
        export MODEL_PATH="${MODEL_PATH:-${SFT_OUT:-$work/sft-449}/global_step_168/huggingface}"
        export TASK_ROOT="$work/train" MANIFEST="$work/manifest.jsonl" TRAIN_FILE="$work/rl/train.parquet"
        export RUBRIC_JUDGE_URL="${RUBRIC_JUDGE_URL:-http://127.0.0.1:8035/v1}" RUBRIC_JUDGE_MODEL=Qwen3.8-27B
        export OPENCODE_DISABLE_PRUNE=1 GRPO_LENGTH_TURN_PENALTY_MAX=0.10
        export GRPO_LENGTH_TURN_PENALTY_QUANTILE=0.25 GRPO_LENGTH_TURN_PENALTY_POS_THRESHOLD=0.50
        export LR=1e-6 TRAIN_PROMPTS=8 ROLLOUTS=8 MAX_PROMPT_LENGTH=8192 MAX_RESPONSE_LENGTH=88064 TURN_TOKENS=8192
        export SAVE_FREQ=1 TOTAL_EPOCHS=3 RESUME_MODE=disable ROLLOUT_CONCURRENCY=32 GPU_MEM_UTIL=0.50
        export ROLLOUT_MAX_SEQS=32 ROLLOUT_MAX_BATCHED_TOKENS=16384 PAD_ACTOR_BATCH_TO_DP=1
        export EXPERIMENT_NAME=4b-sft449-398-tokmean-lenpen-noprune-allwork-lr1e6-96k
        [[ "$mode" == config ]] || mode=train
        exec bash "$ua/examples/office_grpo/train_grpo.sh" "$mode" 4 \
            trainer.max_actor_ckpt_to_keep="${KEEP_CHECKPOINTS:-10}" "$@" ;;
    *) echo 'Usage: bash general-work/run.sh prepare|sft|setup-rl|config|rl' >&2; exit 2 ;;
esac
