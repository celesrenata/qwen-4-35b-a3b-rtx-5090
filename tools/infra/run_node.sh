#!/usr/bin/env bash
# Run one test shard on this host, in the FOREGROUND (test_firstlight needs SIGINT delivery; never nohup/& this script itself).
# usage: run_node.sh NAME WORKERS [ARGSFILE]   env: PY (python with pytest+xdist+psutil), OUT (result dir), SKIP_RES=1 to drop tests needing unshippable inputs
# Phase 1: all tests except mutators, pytest-xdist -n WORKERS --dist loadgroup, fixed-port modules pinned to one worker.
# Phase 2: mutators, one process, after phase 1. Both are measured; JSON + junit go to $OUT.
set -uo pipefail
cd "$(dirname "$0")/../.."
NAME=$1; N=$2; ARGS=${3:-}
PY=${PY:-python3}; OUT=${OUT:-$HOME/ff-meas}; mkdir -p "$OUT"
export PYTHONPATH=$PWD/tools/infra${PYTHONPATH:+:$PYTHONPATH}
export PATH="$(dirname "$PY"):$HOME/ff-procps/bin:$PATH"   # python3 and ps on NixOS workers (see pyenv.nix)
common=(-q -p no:cacheprovider -p exclusive_plugin -p nixos_ps_plugin)
desel=()
if [ -n "${SKIP_RES:-}" ]; then while read -r l; do desel+=(--deselect "$l"); done < <(grep -v '^#' tools/infra/needs-resources.txt); fi
mut=(); while read -r l; do mut+=("$l"); done < <(grep -v '^#' tools/infra/mutators.txt)
ign=(); for m in "${mut[@]}"; do ign+=(--ignore "$m"); done
target=(); [ -n "$ARGS" ] && target=("@$ARGS")
rc=0
if [ "$N" = 1 ]; then
  $PY tools/infra/measure.py "$OUT/$NAME.json" -- $PY -m pytest "${common[@]}" --junitxml="$OUT/$NAME.xml" "${desel[@]}" "${target[@]}" || rc=$?
else
  $PY tools/infra/measure.py "$OUT/$NAME.p1.json" -- $PY -m pytest "${common[@]}" -n "$N" --dist loadgroup --junitxml="$OUT/$NAME.p1.xml" "${desel[@]}" "${ign[@]}" "${target[@]}" || rc=$?
  if [ -z "$ARGS" ] || grep -qE "$(IFS='|'; echo "${mut[*]}")" "$ARGS"; then
    $PY tools/infra/measure.py "$OUT/$NAME.p2.json" -- $PY -m pytest "${common[@]}" --junitxml="$OUT/$NAME.p2.xml" "${desel[@]}" "${mut[@]}" || rc=$?
  fi
fi
exit $rc
