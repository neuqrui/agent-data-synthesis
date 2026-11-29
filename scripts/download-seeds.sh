#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
MANIFEST="$ROOT/datasets/seed-screen/source_packages.jsonl"
URL=https://huggingface.co/datasets/neuqrui/agent-data-synthesis-seeds/resolve/main
[[ ! -s "$MANIFEST" ]] || exit 0
if [[ -e "$ROOT/datasets" ]]; then
    echo "Existing datasets/ has no source package manifest. Choose an empty checkout or supply OFFICE_SEED_PACKAGES." >&2
    exit 1
fi

if [[ -z "${HF_TOKEN:-}" ]]; then
    token_path="${HF_TOKEN_PATH:-${HF_HOME:-$HOME/.cache/huggingface}/token}"
    if [[ -s "$token_path" ]]; then
        HF_TOKEN=$(<"$token_path")
    else
        read -rsp 'Hugging Face read token (with access to neuqrui/agent-data-synthesis-seeds): ' HF_TOKEN
        echo
    fi
fi
if [[ ! "$HF_TOKEN" =~ ^hf_[A-Za-z0-9]+$ ]]; then
    echo 'Set HF_TOKEN to a Hugging Face read token with access to the dataset.' >&2
    exit 1
fi

cache="$ROOT/.seed-cache"
mkdir -p "$cache"
download() {
    local name="$1"
    shift
    printf 'header = "Authorization: Bearer %s"\n' "$HF_TOKEN" |
        curl -q --config - --fail --location --retry 3 --silent --show-error \
             --output "$cache/$name" "$@" "$URL/$name?download=true"
}

download SHA256SUMS
parts=()
while read -r digest name; do
    if [[ ! "$digest" =~ ^[0-9a-f]{64}$ || ! "$name" =~ ^source-packages\.tar\.zst\.part-[0-9]{2}$ ]]; then
        echo 'Unexpected entry in the dataset checksum file.' >&2
        exit 1
    fi
    parts+=("$cache/$name")
    if [[ -f "$cache/$name" ]] && printf '%s  %s\n' "$digest" "$cache/$name" | sha256sum --check --status; then
        continue
    fi
    echo "Downloading $name"
    if ! download "$name" --continue-at - || ! printf '%s  %s\n' "$digest" "$cache/$name" | sha256sum --check --status; then
        download "$name"
        printf '%s  %s\n' "$digest" "$cache/$name" | sha256sum --check --status
    fi
done < "$cache/SHA256SUMS"
[[ "${#parts[@]}" -gt 0 ]]

stage="$(mktemp -d "$ROOT/.seed-cache/extract.XXXXXX")"
trap 'rm -rf -- "$stage"' EXIT
cat "${parts[@]}" | tar --zstd -xf - -C "$stage"
test -s "$stage/datasets/seed-screen/source_packages.jsonl"
mv -T "$stage/datasets" "$ROOT/datasets"
