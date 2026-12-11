#!/usr/bin/env bash
# CROWN CR-03: put engine store paths and the screening tools on esnixi (no GPU work, no service touched).
#   cr03_ship.sh paths  FROM_HOST STORE_PATH...     copy the paths (and only the closure paths esnixi lacks) from a Gremlin's store with nix-store --export/--import,
#                                                    then print each bin/basalt sha256 as esnixi computes it
#   cr03_ship.sh tools                                rsync tools/crown/*.py, tools/crown/jobs and the lv05 probe tools to esnixi:/var/lib/foxfire/crown/idx/{tools,jobs}
#   cr03_ship.sh env ENGINE ENGINE_SHA256 TESTS       write esnixi:/var/lib/foxfire/crown/idx/jobs/cr03.env for job_cr03_tests.sh
# The Mac relays the stream (the Gremlins do not reach esnixi); the export is limited to the closure paths esnixi does not have.
set -euo pipefail
MC=${CR03_MC:-/Users/celes/sources/celesrenata/qwen-4-35b-a3b-rtx-5090}
DEST=root@esnixi
CR=/var/lib/foxfire/crown/idx
cmd=${1:-}; shift || true
case "$cmd" in
  paths)
    from=$1; shift
    closure=$(ssh -n "$from" "nix-store -qR $*")
    missing=$(printf '%s\n' $closure | ssh "$DEST" 'while read p; do [ -e "$p" ] || echo "$p"; done')
    n=$(printf '%s\n' $missing | grep -c . || true)
    echo "closure $(printf '%s\n' $closure | wc -l | tr -d ' ') paths, $n missing on esnixi"
    if [ "$n" -gt 0 ]; then
      ssh -n "$from" "nix-store --export $(printf '%s ' $missing)" | ssh "$DEST" 'nix-store --import' | tail -3
    fi
    for p in "$@"; do
      echo "$p $(ssh "$DEST" "sha256sum $p/bin/basalt 2>/dev/null | cut -d' ' -f1")"
    done
    ;;
  tools)
    ssh "$DEST" "mkdir -p $CR/tools $CR/jobs"
    rsync -a "$MC"/tools/crown/cr03_*.py "$MC"/tools/leviathan/lv05_ctxprobe.py "$MC"/tools/leviathan/lv05_trace_run.py \
          "$MC"/tools/leviathan/lv05_selmatch.py "$DEST:$CR/tools/"
    rsync -a "$MC"/tools/crown/jobs/job_cr03*.sh "$DEST:$CR/jobs/"
    ssh "$DEST" "ls -l $CR/tools $CR/jobs | head -30"
    ;;
  env)
    engine=$1; sha=$2; tests=$3
    ssh "$DEST" "mkdir -p $CR/jobs && printf 'CR03_ENGINE=%s\nCR03_ENGINE_SHA256=%s\nCR03_TESTS=%s\n' $engine $sha $tests > $CR/jobs/cr03.env && cat $CR/jobs/cr03.env"
    ;;
  *) sed -n 2,9p "$0"; exit 2;;
esac
