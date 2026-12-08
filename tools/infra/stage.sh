#!/usr/bin/env bash
# Stage a tracked-files snapshot of a git ref plus the ignored test inputs into DEST (local, or HOST:DEST over ssh).
# usage: stage.sh REF DEST [MAIN_CHECKOUT]   (reversible: DEST is a plain directory, rm -rf it to undo)
set -euo pipefail
REF=$1; DEST=$2; MAIN=${3:-$(cd "$(git rev-parse --git-common-dir)/.." && pwd)}
HERE=$(cd "$(dirname "$0")" && pwd)
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
git archive "$REF" -o "$TMP/src.tar"
grep -v '^#' "$HERE/inputs.list" > "$TMP/files"
if [[ $DEST == *:* ]]; then
  H=${DEST%%:*}; P=${DEST#*:}
  ssh "$H" "mkdir -p '$P'" && ssh "$H" "tar -x -C '$P'" < "$TMP/src.tar"
  rsync -a --exclude='*.safetensors' --exclude=__pycache__ --files-from="$TMP/files" "$MAIN/" "$DEST/"
else
  mkdir -p "$DEST" && tar -x -C "$DEST" -f "$TMP/src.tar"
  rsync -a --exclude='*.safetensors' --exclude=__pycache__ --files-from="$TMP/files" "$MAIN/" "$DEST/"
fi
