#!/usr/bin/env bash
# Stage a git clone (full history: ledger tests call `git show`) of REF plus the ignored test inputs into DEST
# (a local directory, or HOST:DIR over ssh). Reversible: DEST is a plain directory, rm -rf it to undo.
# usage: stage.sh REF DEST [MAIN_CHECKOUT]
set -euo pipefail
REF=$1; DEST=$2; MAIN=${3:-$(cd "$(git rev-parse --git-common-dir)/.." && pwd)}
HERE=$(cd "$(dirname "$0")" && pwd)
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
git clone -q --no-checkout "$MAIN" "$TMP/repo"
git -C "$TMP/repo" checkout -q --detach "$(git rev-parse "$REF")"
grep -v '^#' "$HERE/inputs.list" > "$TMP/files"
[[ $DEST == *:* ]] || mkdir -p "$DEST"
rsync -a --delete-excluded "$TMP/repo/" "$DEST/"
rsync -a -r --exclude='*.safetensors' --exclude=__pycache__ --files-from="$TMP/files" "$MAIN/" "$DEST/"
# results/*/raw is git-ignored and 7.8 GB in total; the suite only reads small logs/json, so files over 20 MB (nsys traces) stay home.
rsync -a --max-size=20M --prune-empty-dirs --include='results/' --include='results/*/' --include='results/*/raw/***' --exclude='*' "$MAIN/" "$DEST/"
