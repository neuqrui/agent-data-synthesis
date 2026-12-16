#!/usr/bin/env bash
# UniAgent V1 GRPO with a colocated FSDP2 actor and vLLM on one node.
set -euo pipefail

usage() {
    cat <<'EOF'
Usage:
  train_grpo.sh setup
  train_grpo.sh prepare
  train_grpo.sh config 1-8 [Hydra overrides...]
  train_grpo.sh smoke 1-8 [Hydra overrides...]
  train_grpo.sh train 1-8 [Hydra overrides...]

smoke runs one optimization step with 4 rollouts per prompt. Single-GPU mode runs a colocated actor and rollout on one device.
Train on idle GPUs selected automatically, or set CUDA_VISIBLE_DEVICES to a list of GPU indices.
Optional overrides: MODEL_PATH, MANIFEST, TASK_ROOT, TRAIN_FILE, GRPO_PYTHON,
CUDA_COMPAT_DIR, RUN_DIR, MAX_PROMPT_LENGTH, MAX_RESPONSE_LENGTH, TURN_TOKENS,
TRAIN_PROMPTS, ROLLOUTS, GPU_MEM_UTIL, TOTAL_EPOCHS, TOTAL_STEPS, LR.
EOF
}

mode="${1:---help}"
if [[ "$mode" == --help || "$mode" == -h ]]; then
    usage
    exit 0
fi
shift

recipe="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
repo="$(cd "$recipe/../.." && pwd)"
home_dir="$(dirname "$repo")"
data_synthesis="${DATA_SYNTHESIS:-$home_dir/agent-data-synthesis}"
dataset="${TASK_DATASET:-$data_synthesis/generated/general-work}"
task_root="${TASK_ROOT:-$dataset/train}"
manifest="${MANIFEST:-$dataset/manifest.jsonl}"
checkpoint="${MODEL_PATH:-$home_dir/checkpoints/qwen3_5_4b_office_mcp_sft_v3_med_ge080/global_step_177/huggingface}"
pipeline="$data_synthesis/data-synthesis/office-task-pipeline"
train_file="${TRAIN_FILE:-$dataset/rl/train.parquet}"
env_dir="${UNI_AGENT_GRPO_ENV:-$repo/outputs/.mcp_grpo_env}"
compat_dir="${CUDA_COMPAT_DIR:-$repo/outputs/.cuda-compat-13/usr/local/cuda-13.0/compat}"

cd "$repo"
export PYTHONPATH="$repo:$repo/verl${PYTHONPATH:+:$PYTHONPATH}"
export PATH="$HOME/.local/bin:$PATH"
if [[ -e "$compat_dir/libcuda.so.1" ]]; then
    export LD_LIBRARY_PATH="$compat_dir${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
fi
if [[ "$mode" == setup ]]; then
    UV_PROJECT_ENVIRONMENT="$env_dir" uv sync --frozen --all-packages --python 3.12 --extra fsdp --extra vllm
    exec uv pip install --python "$env_dir/bin/python" swanlab==0.8.4
fi

if [[ -x "$env_dir/bin/python" ]]; then
    default_python="$env_dir/bin/python"
else
    default_python="$repo/.venv/bin/python"
fi
python_bin="${GRPO_PYTHON:-$default_python}"

prepare() {
    "$python_bin" -B "$recipe/mcp_grpo.py" --manifest "$manifest" --task-root "$task_root" --output "$train_file" --expected "${EXPECTED_TASKS:-398}"
}

if [[ "$mode" == prepare ]]; then
    prepare
    exit 0
fi
case "$mode" in
    config|smoke|train) ;;
    *) usage >&2; exit 2 ;;
esac

if [[ ! "${1:-}" =~ ^[1-8]$ ]]; then
    usage >&2
    exit 2
fi
gpus="$1"
shift

if [[ ! -f "$checkpoint/config.json" || ! -f "$pipeline/infer.py" ]]; then
    printf 'Missing checkpoint or MCP inference runner: %s or %s\n' "$checkpoint" "$pipeline" >&2
    exit 2
fi

prompt_limit="${MAX_PROMPT_LENGTH:-8192}"
response_limit="${MAX_RESPONSE_LENGTH:-32768}"
turn_limit="${TURN_TOKENS:-4096}"
rollouts="${ROLLOUTS:-4}"
prompts="${TRAIN_PROMPTS:-$((2 * gpus))}"
steps="${TOTAL_STEPS:-null}"
epochs="${TOTAL_EPOCHS:-1}"
save_freq="${SAVE_FREQ:-5}"
resume_mode="${RESUME_MODE:-disable}"
warmup_batches="${WARMUP_BATCHES:-1}"
eager=False
compile_fsdp=True
if [[ "$mode" == smoke || "${SMOKE_CONFIG:-0}" == 1 ]]; then
    response_limit="${MAX_RESPONSE_LENGTH:-8192}"
    turn_limit="${TURN_TOKENS:-2048}"
    prompts="${TRAIN_PROMPTS:-$gpus}"
    steps="${TOTAL_STEPS:-1}"
    save_freq="${SAVE_FREQ:--1}"
    warmup_batches=0
    eager=True
    compile_fsdp=False
fi
for value in "$prompt_limit" "$response_limit" "$turn_limit" "$rollouts" "$prompts"; do
    [[ "$value" =~ ^[1-9][0-9]*$ ]] || { echo 'Batch and token limits must be positive integers.' >&2; exit 2; }
done
if (( rollouts < 2 || turn_limit > response_limit )); then
    echo 'Use at least two rollouts and a per-turn limit within the response budget.' >&2
    exit 2
fi
pad_args=()
if [[ "${PAD_ACTOR_BATCH_TO_DP:-0}" == 1 ]]; then
    pad_args+=(+trainer.v1.pad_actor_batch_to_dp=True)
elif (( prompts * rollouts % gpus )); then
    echo 'The rollout batch must divide evenly across ranks or enable PAD_ACTOR_BATCH_TO_DP=1.' >&2
    exit 2
fi
context="$((prompt_limit + response_limit))"
run_dir="${RUN_DIR:-$repo/outputs/mcp_grpo/$(date +%Y%m%d-%H%M%S)-${mode}-${gpus}gpu}"

args=(
    trainer.use_v1=True
    trainer.v1.trainer_mode=colocate_async
    ${pad_args[@]+"${pad_args[@]}"}
    "trainer.v1.colocate_async.num_warmup_batches=$warmup_batches"
    transfer_queue.enable=True
    trainer.nnodes=1
    "trainer.n_gpus_per_node=$gpus"
    "trainer.total_epochs=$epochs"
    "trainer.total_training_steps=$steps"
    "trainer.default_local_dir=$run_dir/checkpoints"
    "trainer.experiment_name=${EXPERIMENT_NAME:-4b-general-work-$gpus-gpu}"
    trainer.project_name=uni-agent-mcp-grpo
    "trainer.save_freq=$save_freq"
    "trainer.resume_mode=$resume_mode"
    trainer.val_before_train=False
    trainer.test_freq=-1
    'trainer.logger=[console,swanlab]'
    "data.train_files=$train_file"
    # V1 constructs a validation loader even when validation is disabled.
    "data.val_files=${VAL_FILE:-$train_file}"
    "data.val_max_samples=${VAL_MAX_SAMPLES:--1}"
    "data.train_batch_size=$prompts"
    "data.max_prompt_length=$prompt_limit"
    "data.max_response_length=$response_limit"
    data.return_raw_chat=True
    data.filter_overlong_prompts=True
    data.truncation=error
    data.seed=42
    data.dataloader_num_workers=2
    +data.apply_chat_template_kwargs.enable_thinking=True
    algorithm.adv_estimator=grpo
    algorithm.norm_adv_by_std_in_grpo=True
    algorithm.use_kl_in_reward=False
    algorithm.filter_groups.enable=False
    critic.enable=False
    actor_rollout_ref.hybrid_engine=True
    "actor_rollout_ref.model.path=$checkpoint"
    actor_rollout_ref.model.trust_remote_code=True
    actor_rollout_ref.model.enable_gradient_checkpointing=True
    actor_rollout_ref.model.use_remove_padding=True
    actor_rollout_ref.model.use_fused_kernels=True
    actor_rollout_ref.actor.strategy=fsdp2
    actor_rollout_ref.actor.fsdp_config.strategy=fsdp2
    actor_rollout_ref.actor.fsdp_config.dtype=bfloat16
    actor_rollout_ref.actor.fsdp_config.fsdp_size=-1
    actor_rollout_ref.actor.fsdp_config.param_offload=True
    actor_rollout_ref.actor.fsdp_config.optimizer_offload=True
    "actor_rollout_ref.actor.fsdp_config.use_torch_compile=$compile_fsdp"
    actor_rollout_ref.actor.freeze_vision_tower=True
    actor_rollout_ref.actor.use_kl_loss=False
    actor_rollout_ref.actor.loss_agg_mode=token-mean
    actor_rollout_ref.actor.use_dynamic_bsz=True
    actor_rollout_ref.actor.ppo_epochs=1
    "actor_rollout_ref.actor.ppo_mini_batch_size=$prompts"
    "actor_rollout_ref.actor.ppo_max_token_len_per_gpu=$context"
    "actor_rollout_ref.actor.optim.lr=${LR:-1e-6}"
    actor_rollout_ref.actor.optim.lr_warmup_steps=0
    'actor_rollout_ref.actor.checkpoint.save_contents=[model,optimizer,extra,hf_model]'
    actor_rollout_ref.rollout.name=vllm
    actor_rollout_ref.rollout.mode=async
    "actor_rollout_ref.rollout.n=$rollouts"
    actor_rollout_ref.rollout.tensor_model_parallel_size=1
    "actor_rollout_ref.rollout.gpu_memory_utilization=${GPU_MEM_UTIL:-0.32}"
    "actor_rollout_ref.rollout.max_model_len=$context"
    "actor_rollout_ref.rollout.max_num_batched_tokens=${ROLLOUT_MAX_BATCHED_TOKENS:-8192}"
    "actor_rollout_ref.rollout.max_num_seqs=${ROLLOUT_MAX_SEQS:-16}"
    "actor_rollout_ref.rollout.enforce_eager=$eager"
    "actor_rollout_ref.rollout.log_prob_max_token_len_per_gpu=$context"
    "actor_rollout_ref.rollout.prompt_length=$prompt_limit"
    "actor_rollout_ref.rollout.response_length=$response_limit"
    actor_rollout_ref.rollout.enable_chunked_prefill=True
    "++actor_rollout_ref.rollout.engine_kwargs.vllm.gdn_prefill_backend=${GDN_PREFILL_BACKEND:-triton}"
    actor_rollout_ref.rollout.free_cache_engine=True
    actor_rollout_ref.rollout.load_format=dummy
    actor_rollout_ref.rollout.calculate_log_probs=True
    actor_rollout_ref.rollout.checkpoint_engine.backend=nccl
    actor_rollout_ref.rollout.temperature=1.0
    actor_rollout_ref.rollout.top_p=1.0
    actor_rollout_ref.rollout.multi_turn.enable=True
    actor_rollout_ref.rollout.multi_turn.format=qwen3_coder
    ++actor_rollout_ref.rollout.agent.agent_loop_manager_class=uni_agent.framework.entry.AgentFrameworkRolloutAdapter
    ++actor_rollout_ref.rollout.custom.agent_framework.gateway_count=1
    '++actor_rollout_ref.rollout.custom.agent_framework.allowed_request_sampling_param_keys=[max_tokens]'
    "++actor_rollout_ref.rollout.custom.agent_framework.log_dir=$run_dir/gateway"
    ++actor_rollout_ref.rollout.custom.agent_framework.agent_runners.mcp.runner_fqn=examples.office_grpo.mcp_grpo.run_mcp_episode
    ++actor_rollout_ref.rollout.custom.agent_framework.agent_runners.mcp.dispatch_mode=ray_task
    ++actor_rollout_ref.rollout.custom.agent_framework.agent_runners.mcp.trajectory_selection.custom_select_function.path=pkg://examples.office_grpo.mcp_grpo
    ++actor_rollout_ref.rollout.custom.agent_framework.agent_runners.mcp.trajectory_selection.custom_select_function.name=select_opencode_work_trajectory
    "++actor_rollout_ref.rollout.custom.agent_framework.agent_runners.mcp.max_concurrent_sessions=${ROLLOUT_CONCURRENCY:-$((gpus * 4))}"
    "++actor_rollout_ref.rollout.custom.agent_framework.agent_runners.mcp.runner_kwargs.task_root=$task_root"
    "++actor_rollout_ref.rollout.custom.agent_framework.agent_runners.mcp.runner_kwargs.pipeline=$pipeline"
    "++actor_rollout_ref.rollout.custom.agent_framework.agent_runners.mcp.runner_kwargs.rollout_dir=$run_dir/rollouts"
    ++actor_rollout_ref.rollout.custom.agent_framework.agent_runners.mcp.runner_kwargs.model_name=qwen35-4b-sftv3
    "++actor_rollout_ref.rollout.custom.agent_framework.agent_runners.mcp.runner_kwargs.timeout=${EPISODE_TIMEOUT:-1800}"
    "++actor_rollout_ref.rollout.custom.agent_framework.agent_runners.mcp.runner_kwargs.context=$context"
    "++actor_rollout_ref.rollout.custom.agent_framework.agent_runners.mcp.runner_kwargs.turn_tokens=$turn_limit"
    "++actor_rollout_ref.rollout.custom.agent_framework.agent_runners.mcp.runner_kwargs.rubric_judge_url=${RUBRIC_JUDGE_URL:-}"
    "++actor_rollout_ref.rollout.custom.agent_framework.agent_runners.mcp.runner_kwargs.rubric_judge_model=${RUBRIC_JUDGE_MODEL:-Qwen3.8-27B}"
    reward.reward_manager.name=naive
    reward.custom_reward_function.path=pkg://uni_agent.framework.task_runner
    reward.custom_reward_function.name=score_from_runner_result
)

if [[ "$mode" == config ]]; then
    CUDA_VISIBLE_DEVICES="" exec "$python_bin" -B -m verl.trainer.main_ppo --cfg job --resolve "${args[@]}" "$@"
fi

# Schedule only on fully idle devices to leave evaluation and serving jobs alone.
CUDA_VISIBLE_DEVICES="$(
    GPU_MEMORY="$(nvidia-smi --query-gpu=index,memory.used --format=csv,noheader,nounits)" GPU_COUNT="$gpus" GPU_IDLE_MAX_MIB="${GPU_IDLE_MAX_MIB:-1024}" "$python_bin" -B - <<'PY'

import os
import sys

used = dict(tuple(v.strip() for v in line.split(",")) for line in os.environ["GPU_MEMORY"].splitlines())
requested = os.environ.get("CUDA_VISIBLE_DEVICES")
limit = int(os.environ["GPU_IDLE_MAX_MIB"])
idle = [idx for idx in used if int(used[idx]) < limit]
count = int(os.environ["GPU_COUNT"])
if requested:
    selected = requested.split(",")
    if len(selected) != count or len(set(selected)) != count or any(idx not in idle for idx in selected):
        sys.exit(f"Expected {count} idle GPU indices, received {requested}. Idle GPUs: {', '.join(idle) or 'none'}")
elif len(idle) >= count:
    selected = idle[:count]
else:
    sys.exit(f"Requested {count} GPUs. Only {len(idle)} idle GPU(s): {', '.join(idle) or 'none'}")
print(",".join(selected))
PY
)"
export CUDA_VISIBLE_DEVICES
export CUDA_DEVICE_ORDER=PCI_BUS_ID
# Qwen3.5's GDN backward uses TileLang. Pick a Hopper-capable compiler in the job environment.
if [[ -z "${CUDA_HOME:-}" ]]; then
    wheel_cuda="$("$python_bin" -B -c 'from sysconfig import get_path; print(get_path("purelib") + "/nvidia/cu13")')"
    if [[ -x "$wheel_cuda/bin/nvcc" ]]; then
        CUDA_HOME="$wheel_cuda"
    else
        CUDA_HOME=/usr/local/cuda
    fi
fi
export CUDA_HOME
export PATH="$CUDA_HOME/bin:$PATH"
export TORCH_NCCL_AVOID_RECORD_STREAMS=1
export TOKENIZERS_PARALLELISM=false
export TENSORBOARD_DIR="${TENSORBOARD_DIR:-$run_dir/tensorboard}"
export SWANLAB_MODE="${SWANLAB_MODE:-local}"
export SWANLAB_LOG_DIR="${SWANLAB_LOG_DIR:-$run_dir/swanlog}"
# Optional: SWANLAB_RUN_ID plus SWANLAB_RESUME=must continues an existing cloud run.
# An empty value makes swanlab reject Settings.run.id on import, so drop it.
if [[ -n "${SWANLAB_RUN_ID:-}" ]]; then
    export SWANLAB_RUN_ID
else
    unset SWANLAB_RUN_ID
fi
if [[ -n "${SWANLAB_RESUME:-}" ]]; then
    export SWANLAB_RESUME
else
    unset SWANLAB_RESUME
fi
export UNI_AGENT_GATEWAY_BIND_ADDRESS="$(ip -4 route get 1.1.1.1 |
    awk '{for(i=1;i<NF;i++) if($i=="src"){print $(i+1);exit}}')"
# Start a local Ray runtime with this job's visible-GPU set.
unset RAY_ADDRESS
export RAY_TMPDIR="${RAY_TMPDIR:-/tmp/uni-grpo-${UID}-$$}"

"$python_bin" -B - "$gpus" <<'PY'
from importlib.util import find_spec
import sys
import torch

needed = [name for name in ("vllm", "transfer_queue") if find_spec(name) is None]
if needed:
    sys.exit(f"Missing {' or '.join(needed)}. Use the recipe's setup mode or set GRPO_PYTHON.")
if torch.cuda.device_count() != int(sys.argv[1]):
    sys.exit(f"CUDA preflight failed for PyTorch {torch.__version__}. Check CUDA_COMPAT_DIR on older NVIDIA drivers.")
for index in range(int(sys.argv[1])):
    torch.empty(1, device=f"cuda:{index}")
PY
docker image inspect office-mcp-synth:1 >/dev/null
if [[ ! -f "$train_file" ]]; then
    prepare
fi
mkdir -p "$run_dir"
printf 'Run directory: %s\nGPUs: %s\n' "$run_dir" "$CUDA_VISIBLE_DEVICES"
"$python_bin" -u -B -m verl.trainer.main_ppo "${args[@]}" "$@" 2>&1 | tee "$run_dir/train.log"
