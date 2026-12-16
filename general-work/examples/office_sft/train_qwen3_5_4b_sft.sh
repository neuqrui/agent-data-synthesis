#!/usr/bin/env bash
# Qwen3.5 multi-turn SFT. Launch with general-work/run.sh sft.
set -euo pipefail

if [ "$#" -lt 2 ]; then
    echo "Usage: $0 <nproc_per_node> <save_path> [extra_hydra_overrides...]"
    echo "Env vars: MODEL_PATH, TRAIN_FILE, VAL_FILE, MAX_LENGTH, TRAIN_BATCH_SIZE, LR, TOTAL_EPOCHS, SP_SIZE, USE_PEFT, USE_UV"
    exit 1
fi

NPROC_PER_NODE="$1"
SAVE_PATH="$2"
shift 2

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
DATASET_FILE="${SCRIPT_DIR}/qwen35_multiturn_dataset.py"

# ---- User-adjustable parameters ----
MODEL_PATH="${MODEL_PATH:?Set MODEL_PATH to a local Qwen3.5-4B directory}"
TRAIN_FILE="${TRAIN_FILE:-${REPO_ROOT}/data/office_sft/train.parquet}"
VAL_FILE="${VAL_FILE:-}"

MAX_LENGTH="${MAX_LENGTH:-32768}"
SP_SIZE="${SP_SIZE:-1}"
MAX_TOKEN_LEN_PER_GPU="${MAX_TOKEN_LEN_PER_GPU:-$((MAX_LENGTH / SP_SIZE))}"
TRAIN_BATCH_SIZE="${TRAIN_BATCH_SIZE:-16}"
MICRO_BATCH_SIZE_PER_GPU="${MICRO_BATCH_SIZE_PER_GPU:-1}"
TRUNCATION="${TRUNCATION:-right}"

USE_PEFT="${USE_PEFT:-0}"
LORA_RANK="${LORA_RANK:-32}"
LORA_ALPHA="${LORA_ALPHA:-64}"
LORA_TARGETS="${LORA_TARGETS:-all-linear}"

if [ "${USE_PEFT}" = "1" ]; then
    LR="${LR:-1e-4}"
else
    LR="${LR:-1e-5}"
fi
WEIGHT_DECAY="${WEIGHT_DECAY:-0.01}"
LR_WARMUP_RATIO="${LR_WARMUP_RATIO:-0.05}"
TOTAL_EPOCHS="${TOTAL_EPOCHS:-3}"
SAVE_FREQ="${SAVE_FREQ:-after_each_epoch}"
TEST_FREQ="${TEST_FREQ:-after_each_epoch}"

PROJECT_NAME="${PROJECT_NAME:-uni-agent-office-sft}"
EXPERIMENT_NAME="${EXPERIMENT_NAME:-qwen3_5_4b_office_sft}"
LOGGER="${LOGGER:-[\"console\"]}"

# Set USE_UV=1 to run inside uni-agent locked uv env (transformers 5.12 + fla 0.5.2 + verl),
# or USE_UV=0 to use TORCHRUN from the active Python environment.
USE_UV="${USE_UV:-1}"
TORCHRUN_BIN="${TORCHRUN_BIN:-torchrun}"
# ---- End user-adjustable parameters ----

if [ ! -f "${TRAIN_FILE}" ]; then
    echo "Error: TRAIN_FILE not found: ${TRAIN_FILE}" >&2
    exit 1
fi

if [ ! -d "${MODEL_PATH}" ]; then
    echo "Error: MODEL_PATH directory not found: ${MODEL_PATH}" >&2
    exit 1
fi

VAL_ARG="data.val_files=null"
if [ -n "${VAL_FILE}" ] && [ -f "${VAL_FILE}" ]; then
    VAL_ARG="data.val_files=${VAL_FILE}"
fi

EXTRA_ARGS=()
if [ "${USE_PEFT}" = "1" ]; then
    EXTRA_ARGS+=(
        "model.lora_rank=${LORA_RANK}"
        "model.lora_alpha=${LORA_ALPHA}"
        "model.target_modules=${LORA_TARGETS}"
    )
fi

if [ "${USE_UV}" = "1" ]; then
    export PATH="${HOME}/.local/bin:${PATH}"
    LAUNCH_CMD=(uv run --locked --all-packages --python 3.12 --extra fsdp torchrun)
else
    LAUNCH_CMD=("${TORCHRUN_BIN}")
fi

cd "${REPO_ROOT}"
export PYTHONPATH="${REPO_ROOT}:${REPO_ROOT}/verl:${PYTHONPATH:-}"

"${LAUNCH_CMD[@]}" \
    --standalone \
    --nnodes=1 \
    --nproc_per_node="${NPROC_PER_NODE}" \
    -m verl.trainer.sft_trainer \
    data.train_files="${TRAIN_FILE}" \
    "${VAL_ARG}" \
    data.messages_key=messages \
    data.tools_key=tools \
    data.enable_thinking_key=enable_thinking \
    data.custom_cls.path="${DATASET_FILE}" \
    data.custom_cls.name=Qwen35MultiTurnSFTDataset \
    data.pad_mode=no_padding \
    data.use_dynamic_bsz=true \
    data.max_length="${MAX_LENGTH}" \
    data.truncation="${TRUNCATION}" \
    data.max_token_len_per_gpu="${MAX_TOKEN_LEN_PER_GPU}" \
    data.train_batch_size="${TRAIN_BATCH_SIZE}" \
    data.micro_batch_size_per_gpu="${MICRO_BATCH_SIZE_PER_GPU}" \
    model.path="${MODEL_PATH}" \
    model.trust_remote_code=true \
    model.use_remove_padding=true \
    model.enable_gradient_checkpointing=true \
    engine=fsdp \
    engine.strategy=fsdp2 \
    engine.dtype=bfloat16 \
    engine.ulysses_sequence_parallel_size="${SP_SIZE}" \
    optim.lr="${LR}" \
    optim.weight_decay="${WEIGHT_DECAY}" \
    optim.lr_scheduler_type=cosine \
    optim.lr_warmup_steps_ratio="${LR_WARMUP_RATIO}" \
    checkpoint.save_contents="[\"model\",\"optimizer\",\"extra\",\"hf_model\"]" \
    trainer.default_local_dir="${SAVE_PATH}" \
    trainer.project_name="${PROJECT_NAME}" \
    trainer.experiment_name="${EXPERIMENT_NAME}" \
    trainer.logger="${LOGGER}" \
    trainer.total_epochs="${TOTAL_EPOCHS}" \
    trainer.save_freq="${SAVE_FREQ}" \
    trainer.test_freq="${TEST_FREQ}" \
    trainer.n_gpus_per_node="${NPROC_PER_NODE}" \
    ${EXTRA_ARGS[@]+"${EXTRA_ARGS[@]}"} \
    "$@"
