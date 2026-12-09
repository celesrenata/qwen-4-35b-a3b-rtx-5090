#!/usr/bin/env bash
# SUPERSEDED OPERATIONS (2026-12-09): this script implements production protection (windows, deadman, restoration, authorization or manual markers) that the owner removed on 2026-12-09. It is kept as historical evidence of how earlier results were produced. Do not treat it as a requirement and do not reuse it; see docs/OPERATING_POLICY.md and docs/SUPERSEDED_OPERATIONS.md.
# foxfire-restoration-verify: INDEPENDENT post-window production verifier (Operation FOXFIRE, Campaign G; arming lifecycle v2). Runs ON the host. Read-only: it restores nothing, stops
# nothing and edits no unit, drop-in, driver, routing or permission. Its only writes are its own snapshot, arm record, observation log and verdict files.
#
# It is ADDITIVE to, and distinct from, the restoration mechanism: qwen4-window.sh `close`, the qwen4-rtx-exp/foxfire-fl ExecStopPost `restore-prod`, the
# qwen4-window-deadman timer and the foxfire-fl-watch watcher RESTORE production and verify it on their own (identity compare against the armed file). This
# script restores nothing; it re-checks the result from outside, from fresh observations, and only after evidence that THIS window launched and ended.
# Those mechanisms are not replaced, wrapped or weakened and none of them calls this script; it passing, failing or being absent changes nothing they do.
#
# Lifecycle (docs/FOXFIRE_RESTORATION_VERIFIER.md): 1 start before production is stopped; 2 record the pre-window snapshot; 3 observe the exact window launch;
# 4 observe the exact window termination; 5 verify the restored service independently; 6 write a machine-readable verdict.
#   foxfire-restoration-verify.sh arm MANIFEST WINDOW LAUNCH_LOG SNAPSHOT_OUT ARM_RECORD VERDICT_OUT
#       refuses if the window already launched (late start); takes the pre-window snapshot (asserts identity, never overwrites); starts the watch loop in the
#       background in its own process group (NOT a child of the window script); only after the loop confirms it is watching does it write ARM_RECORD atomically.
#   foxfire-restoration-verify.sh check-armed ARM_RECORD MANIFEST WINDOW
#       read-only; exit 0 only if that record is armed and its loop is alive and the window has not launched; else exit 2 with the reason. The window script runs it.
#   foxfire-restoration-verify.sh snapshot OUT
#       before the window (read-only): production MainPID, ExecStart identity (asserted), profiling permissions -> OUT
#   foxfire-restoration-verify.sh verify MANIFEST WINDOW LAUNCH_LOG SNAPSHOT
#       the pre-arming form: start it BEFORE the window is authorized/launched. LAUNCH_LOG is the window script's stdout (holds the LAUNCHED line).
#       With VERDICT_OUT set it also writes the verdict. (`arm-loop` is the internal mode `arm` starts.)
#   foxfire-restoration-verify.sh scan-experimental
#       read-only: list experimental processes by identity; exit 1 if any (used by the final no_experimental_process check).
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
PS=${PS:-ps}
PROCS_PY=${PROCS_PY:-$(cd "$(dirname "$0")" && pwd)/foxfire_experimental_procs.py}   # experimental-process detection by identity (docs in the module); PROC_ROOT overrides /proc for fixtures
READY_S=${READY_S:-15}
PROFILING_FILES=${PROFILING_FILES:-"/proc/sys/kernel/perf_event_paranoid /proc/driver/nvidia/params"}
say() { echo "[restoration-verify $(date +%T)] $*"; }
exec_identity() { "$SYSTEMCTL" show "$UNIT_PROD" -p ExecStart --value 2>/dev/null | grep -oE 'argv\[\]=[^;]*' | head -1 | sha256sum | cut -c1-16; }
profiling_state() { local f; for f in $PROFILING_FILES; do case $f in *nvidia/params) grep -h RestrictProfilingToAdminUsers "$f" 2>/dev/null | head -1 | tr -d ' ' | sed 's/^/nvidia_restrict_profiling=/';; *) echo "perf_event_paranoid=$(cat "$f" 2>/dev/null)";; esac; done; }

SELF=$(cd "$(dirname "$0")" && pwd)/$(basename "$0")
ev() { "$PY" "$EVIDENCE_PY" "$@"; }
obs() { [ -n "${OBS:-}" ] && printf '{"event":"%s","epoch":%s,"detail":"%s"}\n' "$1" "$(date +%s)" "$(printf %s "${2:-}" | tr -c 'A-Za-z0-9._:=/ -' '_')" >> "$OBS"; return 0; }
pid_start() { "$PS" -o lstart= -p "$1" 2>/dev/null | tr -s ' ' | sed 's/^ //;s/ $//'; }
pid_cmd() { "$PS" -o command= -p "$1" 2>/dev/null; }
case "${1:-}" in
  snapshot)
    OUT=${2:?usage: snapshot OUT}
    [ ! -e "$OUT" ] || { echo "snapshot: $OUT exists; refusing to overwrite"; exit 2; }
    [ "$("$SYSTEMCTL" is-active "$UNIT_PROD")" = active ] || { echo "snapshot: production is not active"; exit 2; }
    ID=$(exec_identity)
    [ "$ID" = "d1d79869788401f4" ] || { echo "snapshot: ExecStart identity $ID is not d1d79869788401f4"; exit 2; }
    { echo "taken_epoch=$(date +%s)"; echo "main_pid=$("$SYSTEMCTL" show "$UNIT_PROD" -p MainPID --value)"; echo "exec_identity=$ID"; profiling_state; } > "$OUT"
    cat "$OUT"; exit 0;;
  arm)
    MANIFEST=${2:?usage: arm MANIFEST WINDOW LAUNCH_LOG SNAPSHOT_OUT ARM_RECORD VERDICT_OUT}; W=${3:?window}; LOG=${4:?launch log}; SNAPOUT=${5:?snapshot out}; REC=${6:?arm record}; VOUT=${7:?verdict out}
    case "$W" in ''|*[!0-9]*) echo "arm: window must be a number"; exit 2;; esac
    [ -r "$MANIFEST" ] || { echo "arm: manifest unreadable"; exit 2; }
    for f in "$SNAPOUT" "$REC" "$VOUT" "$REC.observations.jsonl" "$REC.ready"; do [ ! -e "$f" ] || { echo "arm: $f exists; refusing to overwrite"; exit 2; }; done
    # late start: the window already launched or is armed; a snapshot taken now is not a pre-window snapshot, so none is taken and no arm record is written
    if grep -q "^LAUNCHED" "$LOG" 2>/dev/null || [ -e /run/qwen4-window/armed ]; then
      echo "arm: REFUSED: the window already launched or is armed (late start); nothing is certified, no snapshot taken"
      ev verdict --out "$VOUT" --window "$W" --verdict REFUSED_NO_EVIDENCE --exit-code 3 --reason "verifier started after the window launched or armed (late start)" \
        --manifest "$MANIFEST" --since "$(date +%s)" --launch-log "$LOG" || true
      exit 3
    fi
    bash "$SELF" snapshot "$SNAPOUT" || { echo "arm: the pre-window snapshot failed; not armed"; exit 2; }
    SINCE=$(date +%s)
    set -m
    nohup bash "$SELF" arm-loop "$MANIFEST" "$W" "$LOG" "$SNAPOUT" "$SINCE" "$REC" "$VOUT" > "$REC.loop.log" 2>&1 < /dev/null &
    LPID=$!
    set +m
    i=0; until [ -e "$REC.ready" ]; do i=$((i+1)); kill -0 "$LPID" 2>/dev/null && [ "$i" -le "$((READY_S*10))" ] || { echo "arm: the watch loop did not start; not armed ($REC.loop.log)"; kill "$LPID" 2>/dev/null; exit 2; }; sleep 0.1; done
    ev arm-record --out "$REC" --pid "$LPID" --pid-starttime "$(pid_start "$LPID")" --since "$SINCE" --window "$W" --manifest "$MANIFEST" --snapshot "$SNAPOUT" \
      --launch-log "$LOG" --verdict-out "$VOUT" || { echo "arm: could not write the arm record; stopping the loop"; kill "$LPID" 2>/dev/null; exit 2; }
    echo "armed: pid $LPID, since $SINCE, record $REC"; exit 0;;
  check-armed)
    REC=${2:?usage: check-armed ARM_RECORD MANIFEST WINDOW}; MANIFEST=${3:?manifest}; W=${4:?window}
    no() { echo "check-armed: NOT ARMED: $*"; exit 2; }
    [ -r "$REC" ] && [ -r "$MANIFEST" ] || no "arm record or manifest unreadable"
    F=$(ev arm-check --record "$REC" --manifest "$MANIFEST" --window "$W" --now "$(date +%s)") || no "$F"
    eval "$F"   # AR_PID AR_START AR_LOG: shell-quoted by arm-check from the validated record
    [ "$(pid_start "$AR_PID")" = "$AR_START" ] && [ -n "$AR_START" ] || no "verifier process $AR_PID is not running (or is a different process)"
    case "$(pid_cmd "$AR_PID")" in *" $SELF arm-loop "*) ;; *) no "process $AR_PID is not this script's arm loop";; esac
    grep -q "^LAUNCHED" "$AR_LOG" 2>/dev/null && no "the launch log already has a LAUNCHED line: the window already launched"
    [ ! -e /run/qwen4-window/armed ] || no "a window is already armed"
    echo "check-armed: armed (pid $AR_PID, window $W)"; exit 0;;
  scan-experimental)   # read-only: list experimental processes by identity (cgroup, executable, controller script, parent chain); exit 1 if any
    VERIFY_SELF_PID=$$ "$PY" "$PROCS_PY"; exit $?;;
  verify|arm-loop) ;;
  *) echo "usage: $0 arm MANIFEST WINDOW LAUNCH_LOG SNAPSHOT_OUT ARM_RECORD VERDICT_OUT | check-armed ARM_RECORD MANIFEST WINDOW | snapshot OUT | scan-experimental | verify MANIFEST WINDOW LAUNCH_LOG SNAPSHOT"; exit 2;;
esac
MODE=$1
MANIFEST=${2:?manifest}; W=${3:?window}; LOG=${4:?launch log}; SNAP=${5:?snapshot}
case "$W" in ''|*[!0-9]*) echo "window must be a number"; exit 2;; esac
[ -r "$MANIFEST" ] && [ -r "$SNAP" ] || { echo "manifest or snapshot unreadable"; exit 2; }
STRICT=0; ARMED_SEEN=0; CHECKS=$(mktemp); VERDICT_OUT=${VERDICT_OUT:-}; OBS=${OBS:-}
if [ "$MODE" = arm-loop ]; then
  SINCE=${6:?since}; REC=${7:?record}; VERDICT_OUT=${8:?verdict out}; OBS=$REC.observations.jsonl; STRICT=1   # strict: the armed file must be SEEN and then seen to go
else
  SINCE=$(date +%s)   # nothing observed before this instant can be evidence for this window
fi
rec() { printf '%s\t%s\t%s\n' "$1" "$2" "$(printf %s "${3:-}" | tr '\t\n' '  ')" >> "$CHECKS"; }
finish() {   # VERDICT EXIT_CODE REASON: write the machine-readable verdict (when asked for) and exit
  if [ -n "$VERDICT_OUT" ]; then
    ev verdict --out "$VERDICT_OUT" --window "$W" --verdict "$1" --exit-code "$2" --reason "${3:-}" --manifest "$MANIFEST" --since "$SINCE" --launch-log "$LOG" \
      --log-dir "$LOG_DIR" --snapshot "$SNAP" --observations "${OBS:-}" --checks "$CHECKS" || echo "restoration-verify: could not write the verdict $VERDICT_OUT"
  fi
  rm -f "$CHECKS"; exit "$2"
}
poll_armed() { if [ -e /run/qwen4-window/armed ] && [ "$ARMED_SEEN" = 0 ]; then ARMED_SEEN=1; obs armed_seen "window armed file present"; fi; }
if [ "$MODE" = arm-loop ]; then
  trap 'say "DISARMED: the verifier was stopped before the window ended"; finish DISARMED 3 "verifier stopped before the window ended"' TERM INT HUP
  obs verifier_armed "since $SINCE"; : > "$REC.ready"
fi
say "window $W; evidence must postdate $SINCE; waiting for LAUNCHED in $LOG"
# 1. wait for the window to launch (refuse after the timeout: a window that never launched is never certified), then for it to end
i=0; until grep -q "^LAUNCHED" "$LOG" 2>/dev/null; do poll_armed; i=$((i+POLL)); [ "$i" -le "$WAIT_LAUNCH_S" ] || { say "REFUSED: no LAUNCHED line within ${WAIT_LAUNCH_S}s; the window never launched"; finish REFUSED_NO_EVIDENCE 3 "launch not observed: no LAUNCHED line within ${WAIT_LAUNCH_S}s"; }; sleep "$POLL"; done
poll_armed; obs launched "LAUNCHED line in $(basename "$LOG")"
say "launched; waiting for the window to end"
i=0; while [ -e /run/qwen4-window/armed ]; do i=$((i+POLL)); [ "$i" -le "$WAIT_END_S" ] || { say "REFUSED: window still armed after ${WAIT_END_S}s"; finish REFUSED_NO_EVIDENCE 3 "termination not observed: window still armed after ${WAIT_END_S}s"; }; sleep "$POLL"; done
if [ "$STRICT" = 1 ] && [ "$ARMED_SEEN" = 0 ]; then
  say "REFUSED: the armed file was never seen; the exact window termination was not observed"; finish REFUSED_NO_EVIDENCE 3 "termination not observed: the armed file was never seen while this verifier was watching"
fi
obs armed_removed "window armed file removed"
# 2. evidence gate: this window (number, plan ids, host plan hashes) launched and terminated after this verifier started. Nothing below runs without it.
DM=0; "$SYSTEMCTL" is-active -q qwen4-window-deadman.timer 2>/dev/null && DM=1
WT=0; "$SYSTEMCTL" is-active -q foxfire-fl-watch.service 2>/dev/null && WT=1
WT2=0; "$SYSTEMCTL" is-active -q foxfire-fl.service 2>/dev/null && WT2=1
MAIN=$("$SYSTEMCTL" show "$UNIT_PROD" -p MainPID --value 2>/dev/null)
EVOUT=$(ev --manifest "$MANIFEST" --window "$W" --since "$SINCE" --launch-log "$LOG" --log-dir "$LOG_DIR" --snapshot "$SNAP" \
  --main-pid "$MAIN" --armed-present 0 --deadman-active "$DM" --watcher-active "$((WT|WT2))"); EVRC=$?
echo "$EVOUT"
if [ "$EVRC" != 0 ]; then
  rec window_evidence fail "$(echo "$EVOUT" | head -3)"
  say "REFUSED: no evidence that window $W launched and terminated after this verifier started; production state is NOT certified"
  finish REFUSED_NO_EVIDENCE 3 "evidence gate refused (see checks)"
fi
rec window_evidence pass "launch and termination evidence after the verifier started"
# independent restoration
ok=1
bad() { say "FAIL: $2"; rec "$1" fail "$2"; ok=0; }
[ "$("$SYSTEMCTL" is-active "$UNIT_PROD")" = active ] || bad service_active "production service not active"   # systemctl is-active inkling2-rtx.service
ID=$(exec_identity)
[ "$ID" = "d1d79869788401f4" ] || bad exec_identity "ExecStart identity $ID, required d1d79869788401f4"
M=$("$SYSTEMCTL" show inkling2-rtx.service -p MainPID --value)
case "$M" in ''|0|*[!0-9]*) bad main_pid "no production MainPID"; M=0;; esac
ls -l /proc/$M/fd 2>/dev/null | grep -q 5090.lock || bad gpu_lease "the GPU lease 5090.lock is not held by production MainPID $M"
APPS=$("$NVIDIA_SMI" --query-compute-apps=pid,used_memory --format=csv,noheader,nounits); rc=$?
[ $rc = 0 ] || bad gpu_query "GPU process query exit code $rc"
[ -n "$APPS" ] || bad gpu_processes "GPU process query returned no process: production holds none"
while IFS=, read -r p mem; do
  [ -n "$p" ] || continue
  p=$(echo "$p" | tr -d ' '); mem=$(echo "$mem" | tr -d ' ')
  case "$p$mem" in *[!0-9]*) bad gpu_processes "GPU process query value not finite: pid='$p' used_memory='$mem'"; continue;; esac
  grep -q inkling2-rtx.service /proc/$p/cgroup 2>/dev/null || bad gpu_processes "GPU compute process $p is not production's (cgroup)"
done <<< "$APPS"
GMEM=$("$NVIDIA_SMI" --query-gpu=memory.used --format=csv,noheader,nounits 2>/dev/null | head -1 | tr -d ' ')
case "$GMEM" in ''|*[!0-9]*) bad gpu_memory "GPU memory.used not a finite number: '$GMEM'";; esac
"$CURL" -sf -m5 "http://127.0.0.1:$PORT_PROD/v1/models" | grep -q inkling-2-mini || bad models "/v1/models did not answer with the production model"
# the one production request: stateless, non-streaming, 8 tokens, no tools, no session; it changes nothing in production
CHAT=$("$CURL" -sf -m60 "http://127.0.0.1:$PORT_PROD/v1/chat/completions" -H "Content-Type: application/json" \
  -d '{"model":"inkling-2-mini","messages":[{"role":"user","content":"ok"}],"max_tokens":8,"temperature":0,"stream":false}')
echo "$CHAT" | grep -q '"choices"' && ! echo "$CHAT" | grep -q '"error"' || bad chat "production chat completion failed"
# identity-based (cgroup/service, executable, controller script, parent chain), not a command-line substring: an operator shell that merely names foxfire-fl is not experimental
EXP=$(VERIFY_SELF_PID=$$ "$PY" "$PROCS_PY"); EXPRC=$?
[ "$EXPRC" = 0 ] || bad no_experimental_process "experimental process remains (rc $EXPRC): $(echo "$EXP" | tr '\n' ';')"
[ -e /run/qwen4-window/armed ] && bad no_armed_window "a maintenance window is armed"
NOW=$(profiling_state); WAS=$(grep -E '^(perf_event_paranoid|nvidia_restrict_profiling)=' "$SNAP")
[ "$NOW" = "$WAS" ] || bad profiling_unchanged "profiling permissions changed since the pre-window snapshot: was [$(echo $WAS)] now [$(echo $NOW)]"
if [ "$ok" = 1 ]; then
  say "VERIFIED window $W: production restored (identity $ID, MainPID $M)"
  finish VERIFIED 0 "production restored and independently verified"
fi
say "restoration verification FAILED for window $W"
finish RESTORE_FAILED 1 "one or more restoration checks failed"
