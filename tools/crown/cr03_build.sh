#!/usr/bin/env bash
# CROWN CR-03: regenerate the engine patch dir from the basalt worktree and build on the Gremlins.
#   cr03_build.sh [--branch NAME] [--dir indexer|indexer-dbg] [--no-build] ATTR...
# Default: branch crown-idx (base 836ce585 = LV-01 BASIN + LV-05 serving fixes) -> QW/patches/crown/indexer, then
# `sched.py build .worktrees/crown-idx ATTR...` from the main checkout (Gremlins only; nothing compiles on the Mac).
# The patch dir is committed in the qwen worktree first: source_to_closure.sh stages `git archive HEAD`.
# The dbg dir is a branch stacked on crown-idx: its patches are crown-idx..crown-idx-dbg.
# indexer-2179 (branch crown-idx-2179: test + butterfly kernel) and indexer-2179t (branch crown-idx-2179t: the test only, the A/B baseline) are #2179.
set -euo pipefail
BW=${CR03_BW:-/tmp/wt-crown-idx}
MC=${CR03_MC:-/Users/celes/sources/celesrenata/qwen-4-35b-a3b-rtx-5090}
QW=${CR03_QW:-$MC/.worktrees/crown-idx}
BASE=836ce585
branch=crown-idx; dir=indexer; build=1
while [ $# -gt 0 ]; do
  case "$1" in
    --branch) branch="$2"; shift 2;;
    --dir) dir="$2"; shift 2;;
    --no-build) build=0; shift;;
    *) break;;
  esac
done
case "$dir" in indexer) from=$BASE;; indexer-dbg) from=crown-idx;; indexer-2179|indexer-2179t) from=crown-idx;; *) echo "unknown patch dir $dir" >&2; exit 2;; esac
out="$QW/patches/crown/$dir"
mkdir -p "$out"
rm -f "$out"/*.patch
git -C "$BW" format-patch -q --no-signature -o "$out" "$from..$branch"
n=$(ls "$out"/*.patch 2>/dev/null | wc -l | tr -d ' ')
echo "$dir: $n patches from $from..$branch (tip $(git -C "$BW" rev-parse --short "$branch"))"
git -C "$QW" add -A "patches/crown/$dir"
if ! git -C "$QW" diff --cached --quiet -- "patches/crown/$dir"; then
  git -C "$QW" commit -q -m "crown-idx: patches/crown/$dir regenerated from $branch $(git -C "$BW" rev-parse --short "$branch") ($n patches)" -- "patches/crown/$dir"
fi
if [ "$build" = 1 ] && [ $# -gt 0 ]; then
  cd "$MC"
  FOXFIRE_HOSTS="${FOXFIRE_HOSTS:-gremlin-2 gremlin-3}" python3 tools/infra/sched.py build .worktrees/crown-idx "$@"
fi
