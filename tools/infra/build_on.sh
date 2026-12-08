#!/usr/bin/env bash
# Fresh, timed build of one known derivation on a gremlin, pulling the drv and its INPUT outputs (not its own output) from a
# source builder over ssh-ng. Reversible: adds store paths only. The build runs locally (--builders '') so the time is that node's.
#   build_on.sh DEST_HOST DRV [SRC_HOST=gremlin-1] [LABEL]
# MODE=check (env): copy the recorded output from SRC too and run `nix build --rebuild` (check mode). That times a full build and
# compares it with the recorded bits WITHOUT creating a second, different file tree under the same store path. The default mode
# (a plain build) does create one when the build is not bit-reproducible: the CUDA engines are not (see builds-and-feedback.md).
# NOTE: an unprivileged user cannot override `builders`; --builders '' below is ignored, local slots are used first (max-jobs=auto).
# Prints copy seconds / bytes-of-nar, build seconds, host peak memory (via measure.py in ~/ff-stage), out path and narHash.
set -euo pipefail
dest="$1"; drv="$2"; src="${3:-gremlin-1}"; label="${4:-$(basename "$drv" .drv | cut -c34-)}"
ssh "$dest" bash -s -- "$drv" "$src" "$label" "${MODE:-build}" <<'REMOTE'
set -euo pipefail
drv="$1"; src="$2"; label="$3"; MODE="$4"
export NIX_SSHOPTS='-o StrictHostKeyChecking=accept-new'
mkdir -p ~/ff-meas/build; cd ~/ff-meas/build
out=$(ssh -n "$src" nix-store -q --outputs "$drv")
if [ "${MODE:-build}" = check ]; then ssh -n "$src" "nix-store -qR --include-outputs $drv | grep -v '\.drv\$'" > "in-$label.txt"
else ssh -n "$src" "nix-store -qR --include-outputs $drv | grep -v '\.drv\$' | grep -vxF '$out' || true" > "in-$label.txt"; fi
t0=$(date +%s%N); nix copy --from "ssh-ng://$src" --derivation "$drv" 2>&1 | tail -1
n_all=$(wc -l < "in-$label.txt")
n_missing=$(for p in $(cat "in-$label.txt"); do [ -e "$p" ] || echo "$p"; done | wc -l)
if [ "$n_missing" -gt 0 ]; then nix copy --from "ssh-ng://$src" $(cat "in-$label.txt") > "copy-$label.log" 2>&1; fi
t1=$(date +%s%N)
echo "label=$label input_outputs=$n_all missing_before_copy=$n_missing copy_ms=$(( (t1-t0)/1000000 ))"
flag=""; [ "${MODE:-build}" = check ] && flag="--rebuild"
[ -e "$out" ] && [ -z "$flag" ] && { echo "output already present on $(hostname); not a fresh build" >&2; exit 4; }
~/ff-pyenv/bin/python ~/ff-stage/tools/infra/measure.py "build-$label.json" -- nix build $flag --builders '' -L --no-link "$drv^out" > "build-$label.log" 2>&1 || true
grep -E "may not be deterministic|differs" "build-$label.log" | cut -c1-200 || true
cat "build-$label.json" | tr -d '\n'; echo
echo "out=$out"; nix path-info --json --json-format 1 "$out" 2>/dev/null | grep -o '"narHash":"[^"]*"' || true
REMOTE
