#!/usr/bin/env bash
# SUPERSEDED OPERATIONS (2026-12-09): this script implements production protection (windows, deadman, restoration, authorization or manual markers) that the owner removed on 2026-12-09. It is kept as historical evidence of how earlier results were produced. Do not treat it as a requirement and do not reuse it; see docs/OPERATING_POLICY.md and docs/SUPERSEDED_OPERATIONS.md.
# FOXFIRE Part A, the root-only steps on esnixi. The owner runs it once, from a root-owned copy extracted from the verified
# repository archive (docs/FL01_OWNER_AUTHORIZATION_REQUEST.md, Part A):
#     bash /root/foxfire/foxfire_root_stage.sh /root/foxfire/foxfire-repo.tar <archive sha256> <expected plan_sha256>
#
# Provenance: the archive's SHA-256 is the one value the owner checks by hand; this script came out of that archive. Everything
# else is checked here against identities embedded below: the closure export (SHA-256), each imported store path (NAR hash,
# recomputed by `nix-store --verify-path` and compared with the builder's), the pack (size, then SHA-256 by the verifier), the
# archive's entries (no absolute paths, no `..`, regular files and directories only).
# Ownership: everything under /var/lib/foxfire is root:vllm and read-only for vllm, except runs/ and the ledger file (vllm:vllm),
# the only things the unprivileged run writes. Files staged by `celes` are copied or renamed only after checks; nothing is
# overwritten: an existing destination must already be exactly what is expected, or the script stops.
# It never stops or starts a service, touches the GPU, edits /etc, changes Nix trust settings, runs nixos-rebuild, or reads
# Inkling's or OmniRoute's files. It checks that production's main PID is the same at the end as at the start.
set -euo pipefail
umask 027
TAR=${1:?usage: foxfire_root_stage.sh ARCHIVE ARCHIVE_SHA256 PLAN_SHA256}
TAR_SHA=${2:?archive sha256}
PLAN_EXPECTED=${3:?expected plan_sha256}
INCOMING=/home/celes/foxfire-incoming
ROOT=/var/lib/foxfire
PACK=qwen4-radixark-nvfp4-text.basalt
PACK_BYTES=44442523556
EXPORT_SHA=2ee6aab650f57a35f625eab4808b0e288a68c495e77ee8f1f8dfae48e253487f
ENGINE=/nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2
PY=/nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env
WINDOW=/nix/store/wgjhrs59vrmba78mp0xd56j7m64qq2v2-qwen4-window
SERVEPY=/nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env
NARS="$ENGINE=sha256:1s0dwr61spzcs3w6k1hb3wzlk56k6ji6aqc6ggrsj7bqsrf3fjkc
$PY=sha256:11cdwmp1bgia7hhqar7wgw1f9hbdb3090b0g6ipwjx23z1wavamm
$WINDOW=sha256:1wlf67bdnrrx14arn23yih9m2wv55fvjj7b1ykh9rj5jfbxvgvsa
$SERVEPY=sha256:1swq55a07scmvdf90wplwp6vyrnbpavdjdg56sa8chlf317gsn0g
/nix/store/8q9mhwzlmv51h1wv3lry614lipkc7jm6-python3.14-ml-dtypes-0.7.0=sha256:090xy2w8z7ay37ks3nzaacbdp7lj2xcdx2g0g9362fbhydlyspzc
/nix/store/kz2lmqk5gdw553dibi2gs9x8vda93jcb-python3.14-safetensors-0.8.0=sha256:189g8vsqi02qlnhwlwg3j32kksgaqg43iwgbw1y7qmcg8dr5a9xj"
RUN_ROOT=$ROOT/runs/fl-01-r2
LEDGER=$ROOT/repo/docs/QUANTIZATION_EXECUTION_LEDGER.md
WINDOW_S=1800
die() { echo "foxfire_root_stage: $*" >&2; exit 1; }
regular() { [ -f "$1" ] && [ ! -L "$1" ]; }
say() { echo "== $*"; }

[ "$(id -u)" = 0 ] || die "run as root"
[ "$(uname -n)" = esnixi ] || die "this script is for esnixi"
id vllm >/dev/null && getent group vllm >/dev/null || die "no vllm user or group"
PROD_PID0=$(systemctl show inkling2-rtx.service -p MainPID --value)
for p in "$ROOT" "$ROOT"/repo "$ROOT"/packs "$ROOT"/engine "$ROOT"/runs "$ROOT"/stage; do [ -L "$p" ] && die "$p is a symlink"; done
[ ! -e "$RUN_ROOT" ] || die "$RUN_ROOT exists: a run already used it"

say "1. archive"
regular "$TAR" && [ "$(stat -c %u "$TAR")" = 0 ] || die "$TAR must be a root-owned regular file (copy it first)"
echo "$TAR_SHA  $TAR" | sha256sum -c --quiet - || die "archive SHA-256 mismatch"
bad=$(tar -tvf "$TAR" | awk '{t=substr($1,1,1); p=$NF} t!="-" && t!="d" {print "type " t ": " p} p ~ /^\// || p ~ /(^|\/)\.\.(\/|$)/ {print "path: " p}')
[ -z "$bad" ] || die "archive has entries that are not plain files or directories, or escape the tree: $bad"

say "2. storage"
df -B1 --output=avail,target /var/lib /nix/store | cat
avail=$(df -B1 --output=avail /var/lib | tail -1 | tr -d ' ')
same_fs=0; [ -e "$INCOMING/packs/$PACK" ] && [ "$(stat -c %d "$INCOMING/packs/$PACK")" = "$(stat -c %d /var/lib)" ] && same_fs=1
need=$((4 << 30)); [ "$same_fs" = 1 ] || [ -e "$ROOT/packs/$PACK" ] || need=$((need + PACK_BYTES))
[ "$avail" -gt "$need" ] || die "not enough free space on /var/lib: $avail < $need"

say "3. closure import"
WORK=$(mktemp -d); trap 'rm -rf "$WORK"' EXIT
regular "$INCOMING/foxfire-closure.nixexport" || die "closure export missing or not a regular file"
cp --no-preserve=all "$INCOMING/foxfire-closure.nixexport" "$WORK/closure.nixexport"
echo "$EXPORT_SHA  $WORK/closure.nixexport" | sha256sum -c --quiet - || die "closure export SHA-256 mismatch"
nice -n 19 ionice -c3 nix-store --import < "$WORK/closure.nixexport" >/dev/null
while IFS='=' read -r path nar; do
  nix-store --verify-path "$path" || die "$path does not verify"
  got=$(nix-store -q --hash "$path"); [ "$got" = "$nar" ] || die "$path NAR hash $got, builder recorded $nar"
done <<< "$NARS"
echo "6 store paths imported and verified against the builder's NAR hashes"

say "4. directories (root:vllm, read-only for vllm; runs/ writable by vllm)"
install -d -o root -g vllm -m 0750 "$ROOT" "$ROOT/repo" "$ROOT/packs" "$ROOT/engine" "$ROOT/stage"
install -d -o vllm -g vllm -m 0750 "$ROOT/runs"

say "5. pack"
dst=$ROOT/packs/$PACK
if [ -e "$dst" ]; then
  regular "$dst" && [ "$(stat -c %s "$dst")" = "$PACK_BYTES" ] || die "$dst exists and is not the expected pack"
else
  src=$INCOMING/packs/$PACK
  regular "$src" || die "$src missing or not a regular file"
  [ "$(stat -c %h "$src")" = 1 ] || die "$src has other hard links"
  [ "$(stat -c %s "$src")" = "$PACK_BYTES" ] || die "$src size mismatch"
  if [ "$same_fs" = 1 ]; then mv -n "$src" "$dst"
  else nice -n 19 ionice -c3 cp --no-preserve=all "$src" "$dst.part" && mv -n "$dst.part" "$dst"; fi
  [ -e "$dst" ] || die "pack move failed"
fi
chown root:vllm "$dst"; chmod 0440 "$dst"
# the SHA-256 is checked in step 8 (verifier), after the owner change; FL-01 re-hashes it again when it runs

say "6. repository"
if [ -n "$(ls -A "$ROOT/repo")" ] && [ "$(cat "$ROOT/repo/.foxfire-archive-sha256" 2>/dev/null)" = "$TAR_SHA" ]; then
  echo "already extracted from this archive"
else
  if [ -n "$(ls -A "$ROOT/repo")" ]; then   # an earlier archive: kept aside intact, never overwritten; its ledger is carried forward
    old=$(cat "$ROOT/repo/.foxfire-archive-sha256" 2>/dev/null || echo unknown)
    prev=$ROOT/repo.prev-${old:0:12}-$(date +%Y%m%dT%H%M%S)
    [ ! -e "$prev" ] || die "$prev exists"
    mv "$ROOT/repo" "$prev"; install -d -o root -g vllm -m 0750 "$ROOT/repo"
    echo "previous repository kept at $prev"
  fi
  tar -xf "$TAR" -C "$ROOT/repo" --no-same-owner --no-same-permissions
  echo "$TAR_SHA" > "$ROOT/repo/.foxfire-archive-sha256"
  chown -R root:vllm "$ROOT/repo"; chmod -R u=rwX,g=rX,o= "$ROOT/repo"
  if [ -n "${prev:-}" ] && [ -f "$prev/docs/QUANTIZATION_EXECUTION_LEDGER.md" ]; then
    # append-only: the live ledger must extend the committed one byte for byte; then it replaces it (authorizations and
    # consumptions of earlier attempts stay on record, so a consumed authorization can never be reused)
    n=$(stat -c %s "$LEDGER")
    cmp -s -n "$n" "$LEDGER" "$prev/docs/QUANTIZATION_EXECUTION_LEDGER.md" || die "the live ledger in $prev does not extend the committed one; stopping"
    cp --no-preserve=all "$prev/docs/QUANTIZATION_EXECUTION_LEDGER.md" "$LEDGER"
    echo "ledger carried forward from $prev ($(stat -c %s "$LEDGER") bytes, committed prefix $n bytes)"
  fi
  chown vllm:vllm "$LEDGER"; chmod 0640 "$LEDGER"           # the only repository file the run appends to
fi

say "7. GC roots"
for pair in "basalt=$ENGINE" "foxfire-python=$PY" "window=$WINDOW" "serve-python=$SERVEPY"; do
  r=$ROOT/engine/${pair%%=*}
  { [ ! -e "$r" ] && [ ! -L "$r" ]; } || { [ -L "$r" ] && [ "$(readlink "$r")" = "${pair#*=}" ]; } || die "$r exists and is not the expected root"
  nix-store --add-root "$r" -r "${pair#*=}" >/dev/null
done

say "8. verify (as vllm; hashes the 44 GB pack)"
cd "$ROOT/repo"
runuser -u vllm -- env -i PATH=/run/current-system/sw/bin PYTHONDONTWRITEBYTECODE=1 nice -n 19 ionice -c3 \
  "$PY/bin/python3" tools/deploy/foxfire_stage.py verify results/firstlight/stage-manifest.json --root "$ROOT" --require-build | tee "$ROOT/stage/verify.out"
grep -qx "STAGING OK" "$ROOT/stage/verify.out" || die "staging verifier did not print STAGING OK"

say "9. FL-01 freeze (as vllm)"
FX=(FOXFIRE_ENGINE_ROOT="$ENGINE" FOXFIRE_ENGINE_BIN="$ENGINE/bin/basalt" FOXFIRE_PY="$PY/bin/python3" FOXFIRE_PACK="$ROOT/packs/$PACK"
    FOXFIRE_CLOSURE_MANIFEST="$ROOT/repo/results/firstlight/closure-manifest.txt" FOXFIRE_RUN_ROOT="$RUN_ROOT")
runuser -u vllm -- env -i PATH=/run/current-system/sw/bin HOME="$ROOT/stage" PYTHONDONTWRITEBYTECODE=1 "${FX[@]}" \
  nice -n 19 ionice -c3 "$PY/bin/python3" tools/quantize/experiments.py freeze fl-01-load-greedy > "$ROOT/stage/fl-01.plan.json"
plan=$("$PY/bin/python3" -c 'import json,sys; print(json.load(open(sys.argv[1]))["plan_sha256"])' "$ROOT/stage/fl-01.plan.json")
echo "plan_sha256=$plan"
[ "$plan" = "$PLAN_EXPECTED" ] || die "plan_sha256 $plan differs from the expected $PLAN_EXPECTED: do not authorize, report"

say "10. owner commands (root-owned; nothing here runs them)"
q() { printf '%q' "$1"; }
{ echo '#!/usr/bin/env bash'
  echo '# FL-01 Part B: records the single-use authorization for exactly this plan. The owner runs it; it is never run by an agent.'
  echo 'set -euo pipefail'
  echo 'name=${1:?usage: fl-01-authorize.sh "<owner name>" "<window note>"}; note=${2:?window note}'
  echo "cd $(q "$ROOT/repo")"
  echo "exec runuser -u vllm -- env -i PATH=/run/current-system/sw/bin PYTHONDONTWRITEBYTECODE=1 $(q "$PY/bin/python3") -c 'import sys; sys.path.insert(0, \"tools\"); import foxfire_env; from foxfire_quantize import ledger; e = ledger.record_authorization(\"gpu:fl-01-load-greedy\", sys.argv[1], note=sys.argv[2], experiment_id=\"fl-01-load-greedy\", plan_sha256=\"$plan\"); print(\"recorded\", e[\"auth_id\"], e[\"plan_sha256\"])' \"\$name\" \"\$note\""
} > "$ROOT/stage/fl-01-authorize.sh"
{ echo '#!/usr/bin/env bash'
  echo '# FL-01 Part C: the maintenance window. Stops Inkling once, runs the frozen plan once, restores and verifies production.'
  echo 'set -euo pipefail'
  for kv in "${FX[@]}"; do echo "export $(q "$kv")"; done
  echo 'export PYTHONDONTWRITEBYTECODE=1'
  echo "export FL_RW_PATHS=$(q "$RUN_ROOT $LEDGER")"
  echo "cd $(q "$ROOT/repo")"
  echo "exec $(q "$WINDOW/bin/qwen4-window") run $WINDOW_S --precheck runuser -p -u vllm $(q "$PY/bin/python3") tools/quantize/experiments.py check-gpu fl-01-load-greedy -- -- $(q "$PY/bin/python3") $(q "$ROOT/repo/tools/quantize/experiments.py") execute fl-01-load-greedy"
} > "$ROOT/stage/fl-01-window.sh"
chown root:root "$ROOT/stage/fl-01-authorize.sh" "$ROOT/stage/fl-01-window.sh"; chmod 0500 "$ROOT/stage/fl-01-authorize.sh" "$ROOT/stage/fl-01-window.sh"
chmod 0640 "$ROOT/stage/fl-01.plan.json" "$ROOT/stage/verify.out"; chgrp vllm "$ROOT/stage/fl-01.plan.json" "$ROOT/stage/verify.out"
sha256sum "$ROOT/stage/fl-01-authorize.sh" "$ROOT/stage/fl-01-window.sh" "$ROOT/stage/fl-01.plan.json"

[ "$(systemctl show inkling2-rtx.service -p MainPID --value)" = "$PROD_PID0" ] || die "production main PID changed during staging"
echo "production untouched: inkling2-rtx.service main PID $PROD_PID0, $(systemctl is-active inkling2-rtx.service)"
echo "FOXFIRE PART A COMPLETE"
