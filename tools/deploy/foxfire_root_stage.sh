#!/usr/bin/env bash
# FOXFIRE Part A, the root-only steps on esnixi. Run once by the owner:  sudo bash foxfire_root_stage.sh REVISION PLAN_SHA256
# Everything else (pack copy and hash, repo checkout, closure export) is already staged by the agent under INCOMING as the
# unprivileged user. This script only does what needs root, and changes nothing outside the list below:
#   1. imports six store paths from the closure export (adds /nix/store paths; no profile, generation or configuration change)
#   2. creates /var/lib/foxfire/{repo,packs,engine,runs,stage} owned by vllm:vllm 0750
#   3. moves the pack from INCOMING into /var/lib/foxfire/packs (a rename on the same filesystem, else a low-priority copy)
#   4. copies the committed repository tree into /var/lib/foxfire/repo
#   5. registers GC roots for the engine, Python and window paths as symlinks inside /var/lib/foxfire/engine
#   6. runs the staging verifier as vllm (must print STAGING OK) and freezes FL-01 as vllm, printing plan_sha256
# It never stops or starts a service, touches the GPU, edits /etc, runs nixos-rebuild, or reads Inkling's or OmniRoute's files.
set -euo pipefail
INCOMING=${INCOMING:-/home/celes/foxfire-incoming}
ROOT=/var/lib/foxfire
REV=${1:?usage: foxfire_root_stage.sh <committed revision> [expected plan_sha256]}
EXPORT_SHA=cea4bde4005e19fb56f4b83f5a1e6104a0eecce8dc872c4ab6f61aaf7e7b49ad
PACK=qwen4-radixark-nvfp4-text.basalt
PACK_BYTES=44442523556
ENGINE=/nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2
PY=/nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env
WINDOW=/nix/store/73x5bi2hlr8k9hcaa9zpqyhb2vf353vj-qwen4-window
SERVEPY=/nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env
RUN_ROOT=$ROOT/runs/fl-01-r1
EXPECTED_PLAN_SHA=${2:-}
die() { echo "foxfire_root_stage: $*" >&2; exit 1; }
[ "$(id -u)" = 0 ] || die "run as root"
[ "$(hostname)" = esnixi ] || die "this script is for esnixi"
id vllm >/dev/null || die "no vllm user"
[ "$(cat "$INCOMING/repo/.foxfire-revision")" = "$REV" ] || die "staged repo is not revision $REV"

echo "== storage"; df -B1 --output=avail,target /var/lib /nix/store | cat
avail=$(df -B1 --output=avail /var/lib | tail -1 | tr -d ' ')
same_fs=0; [ "$(stat -c %d "$INCOMING/packs/$PACK")" = "$(stat -c %d /var/lib)" ] && same_fs=1
need=$((4 * 1024 * 1024 * 1024)); [ "$same_fs" = 1 ] || need=$((need + PACK_BYTES))
[ "$avail" -gt "$need" ] || die "not enough free space on /var/lib: $avail < $need"

echo "== 1. closure import"
echo "$EXPORT_SHA  $INCOMING/foxfire-closure.nixexport" | sha256sum -c - || die "closure export hash mismatch"
nice -n 19 ionice -c3 nix-store --import < "$INCOMING/foxfire-closure.nixexport" >/dev/null
for p in "$ENGINE" "$PY" "$WINDOW" "$SERVEPY"; do nix-store --verify-path "$p" || die "store path $p does not verify"; done

echo "== 2. directories"
install -d -o vllm -g vllm -m 0750 "$ROOT" "$ROOT/repo" "$ROOT/packs" "$ROOT/engine" "$ROOT/runs" "$ROOT/stage"
[ ! -e "$RUN_ROOT" ] || die "$RUN_ROOT exists: a run already used it"

echo "== 3. pack"
if [ ! -e "$ROOT/packs/$PACK" ]; then
  if [ "$same_fs" = 1 ]; then mv "$INCOMING/packs/$PACK" "$ROOT/packs/$PACK"
  else nice -n 19 ionice -c3 cp --sparse=never "$INCOMING/packs/$PACK" "$ROOT/packs/$PACK.part" && mv "$ROOT/packs/$PACK.part" "$ROOT/packs/$PACK"; fi
fi
chown vllm:vllm "$ROOT/packs/$PACK"; chmod 0440 "$ROOT/packs/$PACK"
[ "$(stat -c %s "$ROOT/packs/$PACK")" = "$PACK_BYTES" ] || die "pack size mismatch"

echo "== 4. repository $REV"
if [ -z "$(ls -A "$ROOT/repo")" ]; then
  tar -C "$INCOMING/repo" -cf - . | runuser -u vllm -- tar -C "$ROOT/repo" -xf -
fi
[ "$(cat "$ROOT/repo/.foxfire-revision")" = "$REV" ] || die "repo in $ROOT/repo is not $REV"

echo "== 5. GC roots"
for pair in "basalt:$ENGINE" "foxfire-python:$PY" "window:$WINDOW" "serve-python:$SERVEPY"; do
  nix-store --add-root "$ROOT/engine/${pair%%:*}" -r "${pair#*:}" >/dev/null
done

echo "== 6. verify (as vllm; hashes the 44 GB pack)"
cd "$ROOT/repo"
runuser -u vllm -- env PYTHONDONTWRITEBYTECODE=1 nice -n 19 ionice -c3 "$PY/bin/python3" tools/deploy/foxfire_stage.py verify results/firstlight/stage-manifest.json --root "$ROOT" --require-build
# the variables FL-01 is frozen with. Part C passes this file through sudo (`sudo env $(cat ...)`) because sudo drops FOXFIRE_*.
printf '%s\n' "FOXFIRE_ENGINE_ROOT=$ENGINE" "FOXFIRE_ENGINE_BIN=$ENGINE/bin/basalt" "FOXFIRE_PY=$PY/bin/python3" \
  "FOXFIRE_PACK=$ROOT/packs/$PACK" "FOXFIRE_CLOSURE_MANIFEST=$ROOT/repo/results/firstlight/closure-manifest.txt" \
  "FOXFIRE_RUN_ROOT=$RUN_ROOT" "PYTHONDONTWRITEBYTECODE=1" > "$ROOT/stage/fl-01.env"
chmod 0644 "$ROOT/stage/fl-01.env"
runuser -u vllm -- env -i PATH=/run/current-system/sw/bin HOME="$ROOT/stage" PYTHONDONTWRITEBYTECODE=1 \
  FOXFIRE_ENGINE_ROOT="$ENGINE" FOXFIRE_ENGINE_BIN="$ENGINE/bin/basalt" FOXFIRE_PY="$PY/bin/python3" \
  FOXFIRE_PACK="$ROOT/packs/$PACK" FOXFIRE_CLOSURE_MANIFEST="$ROOT/repo/results/firstlight/closure-manifest.txt" FOXFIRE_RUN_ROOT="$RUN_ROOT" \
  nice -n 19 ionice -c3 "$PY/bin/python3" tools/quantize/experiments.py freeze fl-01-load-greedy --write "$ROOT/stage/fl-01.plan.json" > "$ROOT/stage/fl-01.freeze.out"
plan=$("$PY/bin/python3" -c 'import json,sys; print(json.load(open(sys.argv[1]))["plan_sha256"])' "$ROOT/stage/fl-01.plan.json")
echo "plan_sha256=$plan"
if [ -n "$EXPECTED_PLAN_SHA" ]; then
  [ "$plan" = "$EXPECTED_PLAN_SHA" ] && echo "plan matches the precomputed value" || die "plan_sha256 differs from the precomputed $EXPECTED_PLAN_SHA: do not authorize, report"
fi
echo "FOXFIRE PART A COMPLETE"
