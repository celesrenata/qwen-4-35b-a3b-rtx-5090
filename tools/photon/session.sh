#!/usr/bin/env bash
# Controller side (Mac). Usage: session.sh [--dry-run] NAME CMDFILE [CAP_SEC=2400]
# Blocks until the CONVERGENCE gate file exists (polls every 5 min), ships session_remote.sh and CMDFILE to esnixi, runs them under
# systemd-run (survives ssh drops) holding `flock /run/foxfire-gpu.lock` for the WHOLE session, then fetches the output directory.
# CMDFILE: one shell line per command, run on esnixi with $B = directory of the bench binaries (BENCH_DIR) and $OUT = session dir.
# --dry-run touches no GPU, service or remote host: it prints the plan and runs session_remote.sh in DRY_RUN mode locally.
set -u
DRY=0; [ "${1:-}" = --dry-run ] && { DRY=1; shift; }
NAME=${1:?name}; CMDS=${2:?cmdfile}; CAP=${3:-2400}
HOST=${HOST:-root@192.168.133.3}; HERE=$(cd "$(dirname "$0")" && pwd)
GATE=${GATE:-/Users/celes/sources/celesrenata/qwen-4-35b-a3b-rtx-5090/.agents/tasks/foxfire-convergence2/exec/convergence-gpu-done.json}
LOCK=/run/foxfire-gpu.lock
RAW=${RAW:-$HERE/../../results/photon/raw}; OUT=/root/photon/$NAME
if [ $CAP -gt 2700 ]; then echo "CAP_SEC $CAP exceeds the 45 minute session limit (2700)" >&2; exit 2; fi
if [ $DRY = 1 ]; then
  echo "plan: wait for gate $GATE (now: $([ -e "$GATE" ] && echo PRESENT || echo ABSENT; true)); ship session_remote.sh + $CMDS to $HOST:$OUT;"
  echo "      systemd-run photon-sess-$NAME -> flock $LOCK (whole session) -> arm deadman photon-deadman +${CAP}s -> check free VRAM >= 1024 MiB ->"
  echo "      stop inkling2-rtx -> run cmds -> reset-failed + start inkling2-rtx -> cancel deadman -> verify active, ExecStart identity d1d79869788401f4, /v1/models;"
  echo "      power limit untouched (575 W); fetch $OUT -> $RAW/$NAME. Sessions must be >= 10 min apart (checked from $RAW/.last-session)."
  DRY_RUN=1 SYSTEMCTL=${SYSTEMCTL:-true} bash "$HERE/session_remote.sh" "$NAME" "$CAP" "$CMDS" "${TMPDIR:-/tmp}/photon-dry-$NAME"; exit 0
fi
while [ ! -e "$GATE" ]; do echo "$(date -Is) gate absent ($GATE); polling in 5 min"; sleep 300; done
mkdir -p "$RAW"
if [ -e "$RAW/.last-session" ]; then
  age=$(( $(date +%s) - $(cat "$RAW/.last-session") )); [ $age -lt 600 ] && { echo "last session ended ${age}s ago; waiting $((600-age))s"; sleep $((600-age)); }
fi
ssh "$HOST" "mkdir -p $OUT" && scp -q "$HERE/session_remote.sh" "$CMDS" ${PHOTON_EXTRA:-} "$HOST:$OUT/" || exit 1
ssh "$HOST" "systemd-run --unit=photon-sess-$NAME --collect --wait -q --setenv=PATH=/run/current-system/sw/bin:/run/wrappers/bin ${BENCH_DIR:+--setenv=BENCH_DIR=$BENCH_DIR} bash $OUT/session_remote.sh $NAME $CAP $OUT/$(basename "$CMDS") $OUT" </dev/null; rc=$?
mkdir -p "$RAW/$NAME"; rsync -a "$HOST:$OUT/" "$RAW/$NAME/"; date +%s > "$RAW/.last-session"
echo "session $NAME rc=$rc; raw in $RAW/$NAME"; tail -3 "$RAW/$NAME/session-$NAME.log"; exit $rc
