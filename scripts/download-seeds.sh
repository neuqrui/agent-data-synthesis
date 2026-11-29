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

cache="$ROOT/.seed-cache"
mkdir -p "$cache"
download() {
    local name="$1"
    shift
    curl -q --fail --location --retry 3 --silent --show-error \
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
