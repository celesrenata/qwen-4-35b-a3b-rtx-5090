#!/usr/bin/env bash
# Prove each POSTINT patch set applies ALONE on series.integrated: fresh a8c99e07 tree per set, GNU patch -p1 (the nix patchPhase's tool),
# series.integrated then exactly that set's patch(es). Runs on a gremlin (GNU patch); the tree is streamed from UPSTREAM_CLONE.
#   apply_alone.sh HOST UPSTREAM_CLONE   (run from the worktree root)
set -euo pipefail
host="$1"; clone="$2"; root="$(cd "$(dirname "$0")/../.." && pwd)"
tar -C "$root" -cf - patches | ssh "$host" 'rm -rf /tmp/pi-alone && mkdir -p /tmp/pi-alone && tar -C /tmp/pi-alone -xf -'
git -C "$clone" archive a8c99e072946458da9744423202cb2d3795cefa9 | ssh "$host" 'mkdir -p /tmp/pi-alone/a8c && tar -C /tmp/pi-alone/a8c -xf -'
ssh "$host" bash -s <<'REMOTE'
set -u
cd /tmp/pi-alone
patch --version | head -1
for set in PI-UNITY PI-DF2/solo-1850 PI-DF2/batched-1843 PI-I8HEAD; do
  rm -rf w; cp -r a8c w; cd w; ok=1
  echo "=== $set: series.integrated"
  for p in $(grep -v '^#' ../patches/basalt/series.integrated | awk '{print $1}'); do patch -p1 --no-backup-if-mismatch -s < ../patches/basalt/$p || { echo "BASE FAIL $p"; ok=0; }; done
  for f in ../patches/postint/$set/*.patch; do echo "--- $(basename $f)"; patch -p1 --no-backup-if-mismatch < $f > ../apply.log 2>&1 || ok=0; grep -E "^patch |offset|fuzz|FAILED|rejects|^Hunk" ../apply.log | grep -v "^patching file" || true; echo "patched files: $(grep -c '^patching file' ../apply.log)"; done
  echo "RESULT $set applies_alone=$ok rejects=$(find . -name '*.rej' | wc -l)"; cd ..
done
REMOTE
