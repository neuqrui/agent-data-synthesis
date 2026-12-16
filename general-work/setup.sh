#!/usr/bin/env bash
# Materialize a pinned copy of the training code without changing a user's working clone.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
ua="${UNI_AGENT_DIR:-$here/../generated/general-work/uni-agent}"
ua_rev=fbed8b542c190049ee8daab1dacb37eebaf83f1b
verl_rev=2bc6ac46043e31855cea194236ff7548c91817c8
if [[ ! -e "$ua" ]]; then
    git clone --filter=blob:none --no-checkout https://github.com/verl-project/uni-agent.git "$ua"
    git -C "$ua" checkout --detach "$ua_rev"
fi
[[ "$(git -C "$ua" rev-parse HEAD)" == "$ua_rev" ]] || { echo "Expected Uni-Agent $ua_rev" >&2; exit 1; }
if [[ ! -f "$ua/verl/verl/trainer/ppo/v1/trainer_base.py" ]]; then
    git -C "$ua" submodule update --init --depth 1 verl
fi
[[ "$(git -C "$ua/verl" rev-parse HEAD)" == "$verl_rev" ]] || { echo "Expected verl $verl_rev" >&2; exit 1; }
apply_once() {
    if ! git -C "$1" apply --reverse --check "$2" 2>/dev/null; then
        git -C "$1" apply --check "$2"
        git -C "$1" apply "$2"
    fi
}
apply_once "$ua" "$here/patches/gateway.patch"
apply_once "$ua/verl" "$here/patches/verl.patch"
for name in office_sft office_grpo; do
    dest="$ua/examples/$name"
    if [[ ! -e "$dest" && ! -L "$dest" ]]; then ln -s "$here/examples/$name" "$dest"; fi
    [[ "$dest" -ef "$here/examples/$name" ]] || { echo "Existing example at $dest" >&2; exit 1; }
done
echo "Training workspace: $ua"
