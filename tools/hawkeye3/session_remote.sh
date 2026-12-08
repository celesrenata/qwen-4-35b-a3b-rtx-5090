#!/usr/bin/env bash
# HAWKEYE3 GPU session (adapted from tools/photon/session_remote.sh: own deadman unit name, 10-minute gap, per-command time budget, cleanup of this engine only).
# Runs ON esnixi (root). Usage: session_remote.sh NAME CAP_SEC CMDFILE OUTDIR
# Takes the exclusive GPU lock (flock /run/foxfire-gpu.lock, held by this process for the whole session, released at exit), then:
# arm deadman -> stop inkling2-rtx -> commands -> restore (also on EXIT/INT/TERM) -> cancel deadman -> verify identity and /v1/models.
# Env for tests: SYSTEMCTL, SYSTEMD_RUN, NVSMI, LOCKFILE, UNIT. DRY_RUN=1 prints the plan only (no lock, no service, no GPU).
set -u
export PATH=/run/wrappers/bin:/run/current-system/sw/bin:/root/.nix-profile/bin:$PATH
export LD_LIBRARY_PATH=/run/opengl-driver/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}
NAME=$1; CAP=$2; CMDS=$3; OUT=$4
SYSTEMCTL=${SYSTEMCTL:-systemctl}; SYSTEMD_RUN=${SYSTEMD_RUN:-systemd-run}; NVSMI=${NVSMI:-nvidia-smi}
UNIT=${UNIT:-inkling2-rtx.service}; WANT_ID=${WANT_ID:-d1d79869788401f4}; URL=${URL:-http://127.0.0.1:18081/v1/models}
LOCKFILE=${LOCKFILE:-/run/foxfire-gpu.lock}; MIN_FREE_MIB=1024
export BENCH_DIR=${BENCH_DIR:-/root/photon/bin}
ENGINE_PAT=${ENGINE_PAT:-hawkeye3-0.7.0/bin/basalt|hawkeye3-0.7.0.*serve.server}
mkdir -p "$OUT"; LOG=$OUT/session-$NAME.log
log() { echo "$(date -Is) $*" | tee -a "$LOG"; }
run() { if [ "${DRY_RUN:-0}" = 1 ]; then log "DRY: $*"; else "$@"; fi; }
exec_id() { "$SYSTEMCTL" show "$UNIT" -p ExecStart --value 2>/dev/null | grep -oE 'argv\[\]=[^;]*' | head -1 | sha256sum | cut -c1-16; }
PL0=""
restored=0
restore() {
  [ $restored = 1 ] && return; restored=1
  [ "${DRY_RUN:-0}" = 1 ] || { pkill -TERM -f "$ENGINE_PAT" 2>/dev/null; sleep 5; pkill -KILL -f "$ENGINE_PAT" 2>/dev/null; sleep 3; } 2>/dev/null
  log "restore: start $UNIT"
  run "$SYSTEMCTL" reset-failed "$UNIT" 2>/dev/null || true
  run "$SYSTEMCTL" start "$UNIT" || log "restore: start failed"
  run "$SYSTEMCTL" stop hawkeye3-deadman.timer 2>/dev/null || true
  [ "${DRY_RUN:-0}" = 1 ] && return
  for _ in $(seq 1 ${WAIT_TRIES:-120}); do [ "$("$SYSTEMCTL" is-active "$UNIT")" = active ] && curl -sf --max-time 5 "$URL" >/dev/null && break; sleep 5; done
  a=$("$SYSTEMCTL" is-active "$UNIT"); id=$(exec_id); curl -sf --max-time 5 "$URL" >/dev/null && m=OK || m=FAIL
  pl=$("$NVSMI" --query-gpu=power.limit --format=csv,noheader,nounits | head -1)
  log "restore: active=$a identity=$id (want $WANT_ID) models=$m power_limit=$pl (start: $PL0)"
  [ "$a" = active ] && [ "$id" = "$WANT_ID" ] && [ "$m" = OK ] && log "RESTORE VERIFIED" || log "RESTORE NOT VERIFIED"
}
trap restore EXIT; trap 'log "signal"; exit 143' INT TERM HUP
if [ "${DRY_RUN:-0}" != 1 ]; then
  exec 9>"$LOCKFILE" || { log "cannot open $LOCKFILE"; restored=1; exit 13; }
  flock 9; log "holding $LOCKFILE for the session"   # blocks while R0M-KV qualification (or anything else) holds it
  since=$(date -d "$("$SYSTEMCTL" show "$UNIT" -p ActiveEnterTimestamp --value)" +%s 2>/dev/null || echo 0); gap=$(( since + 600 - $(date +%s) )); [ $gap -gt 0 ] && { log "waiting ${gap}s for the 10 minute gap"; sleep $gap; }
  PL0=$("$NVSMI" --query-gpu=power.limit --format=csv,noheader,nounits | head -1)
  [ "$(exec_id)" = "$WANT_ID" ] || { log "identity before run is not $WANT_ID"; restored=1; exit 11; }
else log "DRY: would take flock $LOCKFILE for the whole session"; fi
log "session $NAME cap ${CAP}s"
run "$SYSTEMD_RUN" --unit=hawkeye3-deadman --on-active="$CAP" bash -c "$SYSTEMCTL reset-failed $UNIT; $SYSTEMCTL restart $UNIT" || { log "could not arm deadman, nothing stopped"; restored=1; exit 12; }
log "deadman armed (+${CAP}s)"
run "$SYSTEMCTL" stop "$UNIT"
rc_all=0
if [ "${DRY_RUN:-0}" != 1 ]; then
  sleep ${SETTLE:-5}
  export OUT; END=$(( $(date +%s) + CAP - 150 ))
  while IFS= read -r line; do
    [ -z "$line" ] && continue
    case "$line" in \#*) continue;; esac
    free=$("$NVSMI" --query-gpu=memory.free --format=csv,noheader,nounits | head -1)
    if [ "${free:-0}" -lt $MIN_FREE_MIB ]; then log "ABORT: free VRAM $free MiB < $MIN_FREE_MIB"; rc_all=20; break; fi
    log "RUN (free ${free} MiB): $line"; left=$(( END - $(date +%s) )); [ $left -lt 60 ] && { log "ABORT: no time left ($left s)"; rc_all=21; break; }; timeout -k 20 $left bash -c "$line" >>"$OUT/session-$NAME.out" 2>&1; rc=$?; log "EXIT $rc"; [ $rc -ne 0 ] && { rc_all=$rc; log "stopping session on failure"; break; }
  done < "$CMDS"
else while IFS= read -r line; do [ -n "$line" ] && log "DRY: would run: $line"; done < "$CMDS"; fi
exit $rc_all
