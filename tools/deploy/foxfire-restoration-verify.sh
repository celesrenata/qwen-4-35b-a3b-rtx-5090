#!/usr/bin/env bash
# foxfire-restoration-verify: INDEPENDENT post-window production verifier (Operation FOXFIRE, Campaign G). Runs ON the host. Read-only: it restores nothing, stops
# nothing, arms nothing and edits no unit, drop-in, driver, routing or permission.
#
# It is ADDITIVE to, and distinct from, the restoration mechanism: qwen4-window.sh `close`, the qwen4-rtx-exp/foxfire-fl ExecStopPost `restore-prod`, the
# qwen4-window-deadman timer and the foxfire-fl-watch watcher RESTORE production and verify it on their own (identity compare against the armed file). This
# script restores nothing; it re-checks the result from outside, from fresh observations, and only after evidence that THIS window launched and ended.
# Those mechanisms are not replaced, wrapped or weakened; this verifier passing or failing changes nothing they do.
#
#   foxfire-restoration-verify.sh snapshot OUT
#       before the window (read-only): production MainPID, ExecStart identity (asserted), profiling permissions -> OUT
#   foxfire-restoration-verify.sh verify MANIFEST WINDOW LAUNCH_LOG SNAPSHOT
#       start it BEFORE the window is authorized/launched. LAUNCH_LOG is the window script's stdout (holds the LAUNCHED line).
# Exit: 0 production restored and verified; 1 a restoration check failed; 2 usage/precondition; 3 evidence refused (nothing certified).
set -u
UNIT_PROD=${UNIT_PROD:-inkling2-rtx.service}
SYSTEMCTL=${SYSTEMCTL:-systemctl}
NVIDIA_SMI=${NVIDIA_SMI:-nvidia-smi}
CURL=${CURL:-curl}

PY=${FOXFIRE_PY:-python3}
LOG_DIR=${LOG_DIR:-/var/lib/qwen4-rtx-exp/window}
PORT_PROD=${PORT_PROD:-18081}
POLL=${POLL:-5}
WAIT_LAUNCH_S=${WAIT_LAUNCH_S:-900}
WAIT_END_S=${WAIT_END_S:-3000}
EVIDENCE_PY=${EVIDENCE_PY:-$(cd "$(dirname "$0")/../wildfire" && pwd)/window_evidence.py}
PROFILING_FILES=${PROFILING_FILES:-"/proc/sys/kernel/perf_event_paranoid /proc/driver/nvidia/params"}
say() { echo "[restoration-verify $(date +%T)] $*"; }
exec_identity() { "$SYSTEMCTL" show "$UNIT_PROD" -p ExecStart --value 2>/dev/null | grep -oE 'argv\[\]=[^;]*' | head -1 | sha256sum | cut -c1-16; }
profiling_state() { local f; for f in $PROFILING_FILES; do case $f in *nvidia/params) grep -h RestrictProfilingToAdminUsers "$f" 2>/dev/null | head -1 | tr -d ' ' | sed 's/^/nvidia_restrict_profiling=/';; *) echo "perf_event_paranoid=$(cat "$f" 2>/dev/null)";; esac; done; }

case "${1:-}" in
  snapshot)
    OUT=${2:?usage: snapshot OUT}
    [ ! -e "$OUT" ] || { echo "snapshot: $OUT exists; refusing to overwrite"; exit 2; }
    [ "$("$SYSTEMCTL" is-active "$UNIT_PROD")" = active ] || { echo "snapshot: production is not active"; exit 2; }
    ID=$(exec_identity)
    [ "$ID" = "d1d79869788401f4" ] || { echo "snapshot: ExecStart identity $ID is not d1d79869788401f4"; exit 2; }
    { echo "taken_epoch=$(date +%s)"; echo "main_pid=$("$SYSTEMCTL" show "$UNIT_PROD" -p MainPID --value)"; echo "exec_identity=$ID"; profiling_state; } > "$OUT"
    cat "$OUT"; exit 0;;
  verify) ;;
  *) echo "usage: $0 snapshot OUT | verify MANIFEST WINDOW LAUNCH_LOG SNAPSHOT"; exit 2;;
esac
MANIFEST=${2:?manifest}; W=${3:?window}; LOG=${4:?launch log}; SNAP=${5:?snapshot}
case "$W" in ''|*[!0-9]*) echo "window must be a number"; exit 2;; esac
[ -r "$MANIFEST" ] && [ -r "$SNAP" ] || { echo "manifest or snapshot unreadable"; exit 2; }
SINCE=$(date +%s)   # nothing observed before this instant can be evidence for this window
say "window $W; evidence must postdate $SINCE; waiting for LAUNCHED in $LOG"

# 1. wait for the window to launch (refuse after the timeout: a window that never launched is never certified), then for it to end
i=0; until grep -q "^LAUNCHED" "$LOG" 2>/dev/null; do i=$((i+POLL)); [ "$i" -le "$WAIT_LAUNCH_S" ] || { say "REFUSED: no LAUNCHED line within ${WAIT_LAUNCH_S}s; the window never launched"; exit 3; }; sleep "$POLL"; done
say "launched; waiting for the window to end"
i=0; while [ -e /run/qwen4-window/armed ]; do i=$((i+POLL)); [ "$i" -le "$WAIT_END_S" ] || { say "REFUSED: window still armed after ${WAIT_END_S}s"; exit 3; }; sleep "$POLL"; done

# 2. evidence gate: this window (number, plan ids, host plan hashes) launched and terminated after this verifier started. Nothing below runs without it.
DM=0; "$SYSTEMCTL" is-active -q qwen4-window-deadman.timer 2>/dev/null && DM=1
WT=0; "$SYSTEMCTL" is-active -q foxfire-fl-watch.service 2>/dev/null && WT=1
WT2=0; "$SYSTEMCTL" is-active -q foxfire-fl.service 2>/dev/null && WT2=1
MAIN=$("$SYSTEMCTL" show "$UNIT_PROD" -p MainPID --value 2>/dev/null)
"$PY" "$EVIDENCE_PY" --manifest "$MANIFEST" --window "$W" --since "$SINCE" --launch-log "$LOG" --log-dir "$LOG_DIR" --snapshot "$SNAP" \
  --main-pid "$MAIN" --armed-present 0 --deadman-active "$DM" --watcher-active "$((WT|WT2))" \
  || { say "REFUSED: no evidence that window $W launched and terminated after this verifier started; production state is NOT certified"; exit 3; }

# independent restoration
ok=1
bad() { say "FAIL: $*"; ok=0; }
[ "$("$SYSTEMCTL" is-active "$UNIT_PROD")" = active ] || bad "production service not active"   # systemctl is-active inkling2-rtx.service
ID=$(exec_identity)
[ "$ID" = "d1d79869788401f4" ] || bad "ExecStart identity $ID, required d1d79869788401f4"
M=$("$SYSTEMCTL" show inkling2-rtx.service -p MainPID --value)
case "$M" in ''|0|*[!0-9]*) bad "no production MainPID"; M=0;; esac
ls -l /proc/$M/fd 2>/dev/null | grep -q 5090.lock || bad "the GPU lease 5090.lock is not held by production MainPID $M"
APPS=$("$NVIDIA_SMI" --query-compute-apps=pid,used_memory --format=csv,noheader,nounits); rc=$?
[ $rc = 0 ] || bad "GPU process query exit code $rc"
[ -n "$APPS" ] || bad "GPU process query returned no process: production holds none"
while IFS=, read -r p mem; do
  [ -n "$p" ] || continue
  p=$(echo "$p" | tr -d ' '); mem=$(echo "$mem" | tr -d ' ')
  case "$p$mem" in *[!0-9]*) bad "GPU process query value not finite: pid='$p' used_memory='$mem'"; continue;; esac
  grep -q inkling2-rtx.service /proc/$p/cgroup 2>/dev/null || bad "GPU compute process $p is not production's (cgroup)"
done <<< "$APPS"
GMEM=$("$NVIDIA_SMI" --query-gpu=memory.used --format=csv,noheader,nounits 2>/dev/null | head -1 | tr -d ' ')
case "$GMEM" in ''|*[!0-9]*) bad "GPU memory.used not a finite number: '$GMEM'";; esac
"$CURL" -sf -m5 "http://127.0.0.1:$PORT_PROD/v1/models" | grep -q inkling-2-mini || bad "/v1/models did not answer with the production model"
# the one production request: stateless, non-streaming, 8 tokens, no tools, no session; it changes nothing in production
CHAT=$("$CURL" -sf -m60 "http://127.0.0.1:$PORT_PROD/v1/chat/completions" -H "Content-Type: application/json" \
  -d '{"model":"inkling-2-mini","messages":[{"role":"user","content":"ok"}],"max_tokens":8,"temperature":0,"stream":false}')
echo "$CHAT" | grep -q '"choices"' && ! echo "$CHAT" | grep -q '"error"' || bad "production chat completion failed"
EXP=$(pgrep -fa "basalt-qwen4|foxfire-fl" | grep -v "pgrep" | grep -vE "^$$ "); [ -z "$EXP" ] || bad "experimental process remains: $EXP"
[ -e /run/qwen4-window/armed ] && bad "a maintenance window is armed"
NOW=$(profiling_state); WAS=$(grep -E '^(perf_event_paranoid|nvidia_restrict_profiling)=' "$SNAP")
[ "$NOW" = "$WAS" ] || bad "profiling permissions changed since the pre-window snapshot: was [$(echo $WAS)] now [$(echo $NOW)]"
[ "$ok" = 1 ] && say "VERIFIED window $W: production restored (identity $ID, MainPID $M)" || say "restoration verification FAILED for window $W"
[ "$ok" = 1 ]
