#!/usr/bin/env bash
# SUPERSEDED OPERATIONS (2026-12-09): this script implements production protection (windows, deadman, restoration, authorization or manual markers) that the owner removed on 2026-12-09. It is kept as historical evidence of how earlier results were produced. Do not treat it as a requirement and do not reuse it; see docs/OPERATING_POLICY.md and docs/SUPERSEDED_OPERATIONS.md.
# qwen4-window: a bounded, self-restoring GPU window for the experimental Qwen4 service on the production host.
# Runs ON the host (as root). Nothing in it depends on the SSH session that started it.
#
#   preflight            read-only checks; changes nothing                       (safe any time)
#   open <max_seconds>   stop production, start qwen4-rtx-exp, wait until healthy   (PRODUCTION-IMPACTING: needs owner approval)
#   close [--reason R]   stop qwen4-rtx-exp, start production, verify identity       (idempotent, also called by the safety nets)
#   run <window_seconds> [--precheck CMD ARG... --] -- CMD...   FIRST LIGHT: one absolute deadline (T0 + window, T0 before anything is
#                        stopped); stop production within STOP_BUDGET, run CMD as the sandboxed transient unit foxfire-fl.service under
#                        the 5090 lease until the deadline minus kill and restore budgets, restore and verify production, write an
#                        outage record that says whether the deadline was met (PRODUCTION-IMPACTING: needs owner approval).
#                        Returns as soon as CMD is launched; a host-local watcher unit and an absolute deadman timer do the rest
#   watch                internal: waits for foxfire-fl.service to end, then closes the window (started by `run`)
#   record-prod          read-only: write production's unit, binary and artifact identities to the log directory
#   restore-prod         only start production again if a window is armed; non-blocking (called from ExecStopPost)
#   status               print the window state
#
# Independent recovery mechanisms (any one is enough):
#   1. a transient systemd timer (qwen4-window-deadman) armed BEFORE production is stopped; it runs `close` at max_seconds + grace
#   2. qwen4-rtx-exp.service ExecStopPost runs `restore-prod` whenever the experiment stops for any reason (crash, stop, kill)
#   3. qwen4-rtx-exp.service RuntimeMaxSec hard-stops the experiment, which triggers 2
#   4. the experimental unit is never wantedBy anything: a reboot brings production back through its normal configuration
# Rules: no kills by process name; one start attempt per restore, no retry loop; reset-failed at most once; production unit and its
# drop-ins are never edited; Request routing is never touched.
set -u
UNIT_PROD=${UNIT_PROD:-inkling2-rtx.service}
UNIT_EXP=${UNIT_EXP:-qwen4-rtx-exp.service}
DEADMAN=${DEADMAN:-qwen4-window-deadman}
PORT_PROD=${PORT_PROD:-18081}
PORT_EXP=${PORT_EXP:-18082}
STATE_DIR=${STATE_DIR:-/run/qwen4-window}
LOG_DIR=${LOG_DIR:-/var/lib/qwen4-rtx-exp/window}
READY_TIMEOUT=${READY_TIMEOUT:-900}
PROD_READY_TIMEOUT=${PROD_READY_TIMEOUT:-600}
GRACE=${GRACE:-300}
MAX_WINDOW=${MAX_WINDOW:-7200}
GPU_FREE_MIB=${GPU_FREE_MIB:-1500}      # production's memory must be released below this before the experiment starts
MIN_MEM_AVAIL_GIB=${MIN_MEM_AVAIL_GIB:-40}
SYSTEMCTL=${SYSTEMCTL:-systemctl}
SYSTEMD_RUN=${SYSTEMD_RUN:-systemd-run}
NVIDIA_SMI=${NVIDIA_SMI:-nvidia-smi}
CURL=${CURL:-curl}
SELF=${SELF:-$(readlink -f "$0" 2>/dev/null || echo "$0")}
LOCK_FILE=${LOCK_FILE:-/run/arcane-gpu/5090.lock}   # the host's 5090 lease (flock, held by production for its lifetime)
FL_UNIT=${FL_UNIT:-foxfire-fl.service}
FL_WATCH=${FL_WATCH:-foxfire-fl-watch}
FL_USER=${FL_USER:-vllm}                            # the user that owns the lease file (0660 root:vllm)
FL_GROUP=${FL_GROUP:-vllm}
FL_GRACE_STOP=${FL_GRACE_STOP:-30}                  # SIGINT first, SIGKILL after this many seconds
ACTIVE_CONN_MAX=${ACTIVE_CONN_MAX:-0}               # established connections to production allowed when the window opens
PROC_ROOT=${PROC_ROOT:-/proc}
SS=${SS:-ss}
FLOCK=${FLOCK:-flock}
PROD_PROBE_URL=${PROD_PROBE_URL:-}                  # optional: POST PROD_PROBE_BODY here after the restore (a one-token request)
PROD_PROBE_BODY=${PROD_PROBE_BODY:-}
POLL=${POLL:-3}
# run mode: one absolute deadline D = T0 + window, T0 taken before anything is armed or stopped. Every phase has a budget inside D:
#   production stop <= STOP_BUDGET, GPU release <= GPU_FREE_BUDGET, the run ends by D - RESTORE_BUDGET - FL_GRACE_STOP (RuntimeMaxSec),
#   SIGKILL by D - RESTORE_BUDGET, deadman at D - RESTORE_BUDGET, production healthy and verified by D. A phase that overruns its budget
#   abandons the run and restores production; a restore that ends after D is reported as DEADLINE MISSED, never hidden.
STOP_BUDGET=${STOP_BUDGET:-60}
GPU_FREE_BUDGET=${GPU_FREE_BUDGET:-60}
RESTORE_BUDGET=${RESTORE_BUDGET:-180}
MIN_RUN=${MIN_RUN:-300}
LOCK_WAIT=${LOCK_WAIT:-900}                         # a closer waits this long for the lock; `run` holds it only for its bounded stop phase
FL_RW_PATHS=${FL_RW_PATHS:-}                        # run mode: the only paths the unprivileged unit may write (besides the lease directory)
FL_SANDBOX=${FL_SANDBOX:-1}
DATE=${DATE:-date}

die() { echo "qwen4-window: $*" >&2; exit 1; }
log() { mkdir -p "$LOG_DIR" 2>/dev/null; printf '%s %s\n' "$(date -Is)" "$*" | tee -a "$LOG_DIR/window.log" >&2; }
healthy() { "$CURL" -sf -m3 "http://127.0.0.1:$1/health" >/dev/null; }
active() { "$SYSTEMCTL" is-active -q "$1"; }
gpu_used_mib() { "$NVIDIA_SMI" --query-gpu=memory.used --format=csv,noheader,nounits 2>/dev/null | head -1 | tr -d ' '; }
prod_identity() { # what must be true again after a restore: the same ExecStart command line
  "$SYSTEMCTL" show "$UNIT_PROD" -p ExecStart --value 2>/dev/null | grep -oE 'argv\[\]=[^;]*' | head -1 | sha256sum | cut -c1-16
}
mem_avail_gib() { awk '/MemAvailable/ {printf "%d", $2/1048576}' "${MEMINFO:-/proc/meminfo}"; }
LOCKED=0
lock() { # one command at a time; a command that already holds the lock (open calling close) keeps it
  [ "$LOCKED" = 1 ] && return 0
  mkdir -p "$STATE_DIR"; exec 9>"$STATE_DIR/lock"; flock -w "$LOCK_WAIT" 9 || die "another qwen4-window command held the lock for ${LOCK_WAIT}s"; LOCKED=1
}
lock_is_free() { # probe without taking it: true when no command holds the lock (a subshell's fd closes at once)
  mkdir -p "$STATE_DIR"; ( exec 8>"$STATE_DIR/lock"; flock -n 8 ) 2>/dev/null
}
now() { "$DATE" +%s; }
armed_get() { grep "^$1=" "$STATE_DIR/armed" 2>/dev/null | head -1 | cut -d= -f2-; }
tl() { mkdir -p "$STATE_DIR"; echo "$1=$(now)" >> "$STATE_DIR/timeline"; }
prod_state() { "$SYSTEMCTL" show "$UNIT_PROD" -p ActiveState --value 2>/dev/null; }
wait_prod_down() { # stop was issued without blocking; true once the unit is inactive or failed, within $1 seconds
  local budget=$1 end i s
  end=$(( $(now) + budget ))
  for i in $(seq 1 $(( budget / POLL + 1 ))); do
    s=$(prod_state)
    case $s in inactive|failed) return 0;; esac
    [ "$(now)" -ge "$end" ] && break
    sleep "$POLL"
  done
  s=$(prod_state); case $s in inactive|failed) return 0;; esac
  return 1
}
outage_report() { # the timeline of an armed run window and whether production was back, healthy and verified, by the deadline
  local result=$1 f d t0 stop healthy
  [ -e "$STATE_DIR/armed" ] || return 0
  d=$(armed_get deadline); t0=$(armed_get t0)
  [ -n "$d" ] || return 0
  tl "end_$result"
  stop=$(grep '^stop_issued=' "$STATE_DIR/timeline" 2>/dev/null | head -1 | cut -d= -f2)
  healthy=$(grep '^prod_healthy=' "$STATE_DIR/timeline" 2>/dev/null | tail -1 | cut -d= -f2)
  f="$LOG_DIR/outage-$t0.txt"; mkdir -p "$LOG_DIR"
  {
    echo "t0=$t0 deadline=$d window_s=$(( d - t0 )) result=$result"
    cat "$STATE_DIR/timeline" 2>/dev/null
    if [ -n "$stop" ] && [ -n "$healthy" ]; then
      echo "outage_s=$(( healthy - stop ))"
      if [ "$healthy" -le "$d" ] && [ "$result" = verified ]; then echo "deadline: MET (production healthy $(( d - healthy ))s before the deadline)"
      elif [ "$healthy" -le "$d" ]; then echo "deadline: production healthy in time, but $result"
      else echo "deadline: MISSED by $(( healthy - d ))s"; fi
    elif [ -n "$stop" ]; then echo "outage_s=unknown: production not healthy at report time ($result)"; echo "deadline: NOT MET ($result)"
    else echo "outage_s=0: production was never stopped"; fi
  } > "$f"
  log "outage record $f: $(grep -E '^(outage_s|deadline)' "$f" | tr '\n' ' ')"
}
try_lock() { # for ExecStopPost: if a close is running it restores production itself, and waiting here would deadlock its `systemctl stop`
  [ "$LOCKED" = 1 ] && return 0
  mkdir -p "$STATE_DIR"; exec 9>"$STATE_DIR/lock"; flock -n 9 || return 1; LOCKED=1
}

wait_gpu_free() { # production's process has exited; wait for the driver to release its memory
  local i used
  for i in $(seq 1 $(( GPU_FREE_BUDGET / POLL + 1 ))); do
    used=$(gpu_used_mib); used=${used:-0}
    [ "$used" -lt "$GPU_FREE_MIB" ] && return 0
    sleep "$POLL"
  done
  return 1
}

preflight() {
  local ok=0 m
  active "$UNIT_PROD" || { echo "FAIL production unit $UNIT_PROD is not active; refusing to touch an unhealthy base"; ok=1; }
  healthy "$PORT_PROD" || { echo "FAIL production /health on $PORT_PROD does not answer"; ok=1; }
  "$SYSTEMCTL" cat "$UNIT_EXP" >/dev/null 2>&1 || { echo "FAIL $UNIT_EXP is not installed"; ok=1; }
  active "$UNIT_EXP" && { echo "FAIL $UNIT_EXP is already active"; ok=1; }
  [ -e "$STATE_DIR/armed" ] && { echo "FAIL a window is already armed ($STATE_DIR/armed)"; ok=1; }
  "$SYSTEMCTL" is-active -q "$DEADMAN.timer" 2>/dev/null && { echo "FAIL deadman timer already pending"; ok=1; }
  m=$(mem_avail_gib); [ "${m:-0}" -ge "$MIN_MEM_AVAIL_GIB" ] || echo "NOTE MemAvailable ${m:-?} GiB now; production stop frees its share before the experiment loads"
  echo "prod identity $(prod_identity)  gpu_used_mib $(gpu_used_mib)  mem_avail_gib ${m:-?}"
  [ $ok = 0 ] && echo "preflight ok" || echo "preflight FAILED"
  return $ok
}

restore_prod_nonblocking() { # shared by ExecStopPost and close
  [ -e "$STATE_DIR/armed" ] || { log "restore-prod: no armed window, leaving production as it is"; return 0; }
  if active "$UNIT_PROD"; then log "restore-prod: production already active"; return 0; fi
  wait_gpu_free || log "restore-prod: GPU memory still above ${GPU_FREE_MIB} MiB; starting production anyway (its lease launcher waits)"
  if "$SYSTEMCTL" is-failed -q "$UNIT_PROD"; then log "restore-prod: production unit failed state, one reset-failed"; "$SYSTEMCTL" reset-failed "$UNIT_PROD"; fi
  log "restore-prod: starting $UNIT_PROD"
  "$SYSTEMCTL" start --no-block "$UNIT_PROD"
}

open_window() {
  local max=${1:?max_seconds} t i
  case $max in ''|*[!0-9]*) die "max_seconds must be an integer";; esac
  [ "$max" -ge 300 ] && [ "$max" -le "$MAX_WINDOW" ] || die "max_seconds must be 300..$MAX_WINDOW"
  lock
  preflight || die "preflight failed; nothing was changed"
  mkdir -p "$STATE_DIR" "$LOG_DIR"
  { echo "opened=$(date -Is)"; echo "max_seconds=$max"; echo "prod_identity=$(prod_identity)"; echo "prod_main_pid=$("$SYSTEMCTL" show "$UNIT_PROD" -p MainPID --value)"; } > "$STATE_DIR/armed"
  # arm the independent safety net BEFORE anything is stopped
  t=$(( max + GRACE ))
  "$SYSTEMD_RUN" --unit="$DEADMAN" --on-active="${t}s" --collect --description="qwen4-window deadman: restore production" "$SELF" close --reason deadman >/dev/null \
    || { rm -f "$STATE_DIR/armed"; die "could not arm the deadman timer; nothing was stopped"; }
  log "armed: max ${max}s, deadman at +${t}s"
  log "stopping $UNIT_PROD"
  "$SYSTEMCTL" stop "$UNIT_PROD" || { log "production stop failed"; close_window --reason open-failed-stop; die "production stop failed"; }
  for i in $(seq 1 30); do active "$UNIT_PROD" || break; sleep 1; done
  active "$UNIT_PROD" && { close_window --reason open-still-active; die "production still active after stop"; }
  wait_gpu_free || { log "GPU memory not released"; close_window --reason gpu-not-free; die "GPU memory not released"; }
  log "starting $UNIT_EXP"
  "$SYSTEMCTL" start --no-block "$UNIT_EXP"
  for i in $(seq 1 $(( READY_TIMEOUT / POLL ))); do
    sleep "$POLL"
    if "$SYSTEMCTL" is-failed -q "$UNIT_EXP"; then log "$UNIT_EXP failed"; close_window --reason exp-failed; exit 3; fi
    if healthy "$PORT_EXP"; then log "ready: experimental service answers on $PORT_EXP after $(( i * POLL ))s"; echo "READY $PORT_EXP"; return 0; fi
  done
  log "experimental service not ready after ${READY_TIMEOUT}s"
  close_window --reason exp-not-ready
  exit 3
}

close_window() {
  local reason=unspecified want got i rc
  [ "${1:-}" = "--reason" ] && reason=${2:-unspecified}
  lock
  log "close: reason=$reason"
  if active "$UNIT_EXP" || "$SYSTEMCTL" is-failed -q "$UNIT_EXP"; then
    "$SYSTEMCTL" stop "$UNIT_EXP" || log "close: stop of $UNIT_EXP returned an error"
  fi
  if [ ! -e "$STATE_DIR/armed" ]; then
    log "close: no armed window (already closed, or the host rebooted); production is left exactly as it is"
    return 0
  fi
  want=$(armed_get prod_identity)
  tl "close_$reason"
  local rr; rr=$(armed_get run_root)
  [ -n "$rr" ] && [ -d "$rr" ] && rmdir "$rr" 2>/dev/null && log "close: removed the unused empty run root $rr"
  tl restore_issued
  restore_prod_nonblocking
  for i in $(seq 1 $(( PROD_READY_TIMEOUT / POLL ))); do
    if "$SYSTEMCTL" is-failed -q "$UNIT_PROD"; then
      log "RESTORE FAILED: $UNIT_PROD is failed; inspect: journalctl -u $UNIT_PROD -n 50"; outage_report restore-failed; return 1
    fi
    if active "$UNIT_PROD" && healthy "$PORT_PROD"; then
      tl prod_healthy
      got=$(prod_identity)
      if [ -n "$want" ] && [ "$want" != "$got" ]; then log "RESTORE MISMATCH: identity $got, recorded $want"; outage_report identity-mismatch; return 1; fi
      "$SYSTEMCTL" stop "$DEADMAN.timer" >/dev/null 2>&1 || true
      log "restored: production healthy, identity ${got}, reason=$reason"
      if verify_prod; then tl verified; outage_report verified; rc=0
      else log "RESTORED BUT NOT VERIFIED: see the verify lines above"; outage_report not-verified; rc=1; fi
      rm -f "$STATE_DIR/armed" "$STATE_DIR/fl-started" "$STATE_DIR/timeline"
      return $rc
    fi
    sleep "$POLL"
  done
  log "RESTORE NOT READY after ${PROD_READY_TIMEOUT}s"
  outage_report restore-not-ready
  return 1
}

gpu_pids() { "$NVIDIA_SMI" --query-compute-apps=pid --format=csv,noheader 2>/dev/null | tr -d ' ' | grep -E '^[0-9]+$'; }
pid_in_unit() { grep -q "$2" "$PROC_ROOT/$1/cgroup" 2>/dev/null; }
verify_prod() { # after a restore: GPU ownership and the production endpoint itself, not just /health
  local ok=0 owners=0 pid
  for pid in $(gpu_pids); do pid_in_unit "$pid" "$UNIT_PROD" && owners=$((owners+1)) || { log "verify: GPU process $pid is not in $UNIT_PROD"; ok=1; }; done
  [ "$owners" -ge 1 ] && log "verify: $owners GPU process(es) belong to $UNIT_PROD" || { log "verify: no GPU process belongs to $UNIT_PROD"; ok=1; }
  if "$CURL" -sf -m 10 "http://127.0.0.1:$PORT_PROD/v1/models" >/dev/null; then log "verify: GET /v1/models answers"; else log "verify: GET /v1/models failed"; ok=1; fi
  if [ -n "$PROD_PROBE_URL" ]; then
    if "$CURL" -sf -m 120 -X POST -H 'Content-Type: application/json' -d "$PROD_PROBE_BODY" "$PROD_PROBE_URL" >/dev/null; then log "verify: probe request answered"
    else log "verify: probe request failed"; ok=1; fi
  fi
  return $ok
}
active_conns() { "$SS" -Htn state established "( sport = :$PORT_PROD )" 2>/dev/null | wc -l | tr -d ' '; }
record_prod() { # production's configuration and artifact identities, written before anything is stopped
  local f="$LOG_DIR/prod-record-$(date +%Y%m%dT%H%M%S).txt" exe
  mkdir -p "$LOG_DIR"
  {
    echo "recorded=$(date -Is)"
    echo "unit=$UNIT_PROD active=$("$SYSTEMCTL" is-active "$UNIT_PROD" 2>&1) main_pid=$("$SYSTEMCTL" show "$UNIT_PROD" -p MainPID --value 2>/dev/null)"
    echo "exec_identity=$(prod_identity)"
    echo "--- systemctl cat"; "$SYSTEMCTL" cat "$UNIT_PROD" 2>&1
    echo "--- systemctl show"; "$SYSTEMCTL" show "$UNIT_PROD" -p ExecStart -p FragmentPath -p DropInPaths -p Environment -p User 2>&1
    echo "--- artifacts (binary sha256; model files by size and mtime: set HASH_ARTIFACTS=1 to hash them, slow)"
    for exe in $("$SYSTEMCTL" show "$UNIT_PROD" -p ExecStart --value 2>/dev/null | grep -oE 'path=[^ ;]+' | cut -d= -f2 | sort -u); do
      [ -f "$exe" ] && echo "binary $exe $(sha256sum "$exe" | cut -d' ' -f1)"
    done
    for exe in $("$SYSTEMCTL" show "$UNIT_PROD" -p ExecStart --value 2>/dev/null | grep -oE '[^ ]+\.(basalt|gguf)' | sort -u); do
      [ -f "$exe" ] && echo "model $exe $(stat -c '%s %Y' "$exe" 2>/dev/null)${HASH_ARTIFACTS:+ sha256=$(sha256sum "$exe" | cut -d' ' -f1)}"
    done
    echo "--- gpu"; "$NVIDIA_SMI" --query-gpu=name,memory.used,memory.total --format=csv,noheader 2>&1
    echo "gpu_pids: $(gpu_pids | tr '\n' ' ')"
    echo "established_connections_to_$PORT_PROD: $(active_conns)"
  } > "$f"
  echo "$f"
}
run_fl() { # run <window_seconds> [--precheck CMD ARG... --] -- CMD...
  local W=${1:-}; shift || true
  local pre=()
  if [ "${1:-}" = "--precheck" ]; then   # runs BEFORE anything is stopped or armed; a non-zero exit changes nothing
    shift
    while [ $# -gt 0 ] && [ "$1" != "--" ]; do pre+=("$1"); shift; done
    [ "${1:-}" = "--" ] && shift   # the terminator of the precheck; the separator before the command follows
  fi
  [ "${1:-}" = "--" ] && shift
  [ $# -gt 0 ] || die "usage: run <window_seconds> [--precheck CMD ARG... --] -- CMD..."
  case $W in ''|*[!0-9]*) die "window_seconds must be an integer";; esac
  [ "$W" -ge 300 ] && [ "$W" -le "$MAX_WINDOW" ] || die "window_seconds must be 300..$MAX_WINDOW"
  local need=$(( STOP_BUDGET + GPU_FREE_BUDGET + MIN_RUN + FL_GRACE_STOP + RESTORE_BUDGET ))
  [ "$W" -ge "$need" ] || die "window ${W}s is shorter than its budgets (${need}s: stop $STOP_BUDGET, gpu $GPU_FREE_BUDGET, run >= $MIN_RUN, kill $FL_GRACE_STOP, restore $RESTORE_BUDGET); nothing was changed"
  [ -n "$FL_RW_PATHS" ] || die "FL_RW_PATHS must list the paths the run may write; nothing was changed"
  if [ "${#pre[@]}" -gt 0 ]; then
    "${pre[@]}" || die "precheck failed (${pre[*]}); nothing was changed"
    log "precheck passed: ${pre[*]}"
  fi
  lock
  # preflight: production healthy and idle, nothing else armed, the FOXFIRE unit name free, the lease actually held by production
  active "$UNIT_PROD" || die "production unit $UNIT_PROD is not active; refusing to touch an unhealthy base"
  healthy "$PORT_PROD" || die "production /health on $PORT_PROD does not answer"
  [ -e "$STATE_DIR/armed" ] && die "a window is already armed ($STATE_DIR/armed)"
  "$SYSTEMCTL" is-active -q "$FL_UNIT" 2>/dev/null && die "$FL_UNIT is already active"
  "$SYSTEMCTL" is-active -q "$DEADMAN.timer" 2>/dev/null && die "deadman timer already pending"
  local conns; conns=$(active_conns)
  [ "${conns:-0}" -le "$ACTIVE_CONN_MAX" ] || die "$conns established connection(s) to production on $PORT_PROD (ACTIVE_CONN_MAX=$ACTIVE_CONN_MAX); nothing was changed"
  if "$FLOCK" -n "$LOCK_FILE" true 2>/dev/null; then die "the 5090 lease $LOCK_FILE is free while production is active: the lease convention is not in force; nothing was changed"; fi
  log "lease $LOCK_FILE is held by production, as expected"
  local rr=${FOXFIRE_RUN_ROOT:-}
  [ -n "$rr" ] && [ -e "$rr" ] && die "run root $rr already exists: a run root is used once; nothing was changed"
  local rec; rec=$(record_prod); log "production recorded in $rec"
  # the one deadline, measured before anything is armed or stopped
  local T0 D FL_END DM; T0=$(now); D=$(( T0 + W )); DM=$(( D - RESTORE_BUDGET )); FL_END=$(( DM - FL_GRACE_STOP ))
  mkdir -p "$STATE_DIR" "$LOG_DIR"; : > "$STATE_DIR/timeline"
  { echo "opened=$("$DATE" -Is)"; echo "mode=run"; echo "t0=$T0"; echo "window_s=$W"; echo "deadline=$D"; echo "deadman_at=$DM"; echo "fl_end=$FL_END"
    echo "budgets=stop:$STOP_BUDGET gpu:$GPU_FREE_BUDGET kill:$FL_GRACE_STOP restore:$RESTORE_BUDGET min_run:$MIN_RUN"
    echo "prod_identity=$(prod_identity)"; echo "prod_main_pid=$("$SYSTEMCTL" show "$UNIT_PROD" -p MainPID --value)"; echo "record=$rec"
    echo "run_root=$rr"; echo "cmd=$*"; } > "$STATE_DIR/armed"
  tl t0
  UNIT_EXP=$FL_UNIT                                   # close and restore-prod now treat the FOXFIRE unit as the experiment
  local envs=(--setenv=UNIT_EXP="$FL_UNIT" --setenv=STATE_DIR="$STATE_DIR" --setenv=LOG_DIR="$LOG_DIR")
  "$SYSTEMD_RUN" --unit="$DEADMAN" --on-calendar="$("$DATE" -d "@$DM" '+%Y-%m-%d %H:%M:%S')" --timer-property=AccuracySec=1s --collect \
    --description="foxfire-fl deadman: restore production" "${envs[@]}" "$SELF" close --reason deadman >/dev/null \
    || { rm -f "$STATE_DIR/armed" "$STATE_DIR/timeline"; die "could not arm the deadman timer; nothing was stopped"; }
  log "armed: window ${W}s, deadline $("$DATE" -d "@$D" -Is), run ends by +$(( FL_END - T0 ))s, deadman at +$(( DM - T0 ))s"
  "$SYSTEMD_RUN" --unit="$FL_WATCH" --collect --description="foxfire-fl watcher: close the window when the run ends" "${envs[@]}" "$SELF" watch >/dev/null \
    || { "$SYSTEMCTL" stop "$DEADMAN.timer" >/dev/null 2>&1; rm -f "$STATE_DIR/armed" "$STATE_DIR/timeline"; die "could not start the watcher; nothing was stopped"; }
  if [ -n "$rr" ]; then   # created empty by root so the sandboxed unit's ReadWritePaths can name it; owned by the run's user
    install -d -o "$FL_USER" -g "$FL_GROUP" -m 0750 "$rr" \
      || { "$SYSTEMCTL" stop "$DEADMAN.timer" "$FL_WATCH" >/dev/null 2>&1; rm -f "$STATE_DIR/armed" "$STATE_DIR/timeline"; die "could not create $rr; nothing was stopped"; }
  fi
  tl stop_issued; log "stopping $UNIT_PROD (budget ${STOP_BUDGET}s)"
  "$SYSTEMCTL" stop --no-block "$UNIT_PROD" || { log "production stop could not be queued"; close_window --reason stop-not-queued; die "production stop failed"; }
  if ! wait_prod_down "$STOP_BUDGET"; then
    log "STOP OVERRAN: $UNIT_PROD is still $(prod_state) after ${STOP_BUDGET}s; the run is abandoned and production is restored when its stop completes"
    close_window --reason stop-overran; die "production stop overran its budget"
  fi
  tl prod_down
  wait_gpu_free || { log "GPU memory not released within ${GPU_FREE_BUDGET}s"; close_window --reason gpu-not-free; die "GPU memory not released"; }
  tl gpu_free
  local left=$(( FL_END - $(now) ))
  [ "$left" -ge "$MIN_RUN" ] || { log "only ${left}s left before the run must end (< ${MIN_RUN}s)"; close_window --reason no-time-left; die "no time left for the run"; }
  log "starting $FL_UNIT for at most ${left}s: $*"
  # a transient unit inherits nothing: the plan's variables (FOXFIRE_*) are passed explicitly, and nothing else of this shell
  local envargs=() v sandbox=()
  for v in ${!FOXFIRE_@}; do envargs+=("--setenv=$v=${!v}"); done   # parameter expansion: nixpkgs bash has no compgen
  envargs+=("--setenv=PYTHONDONTWRITEBYTECODE=1")
  if [ "$FL_SANDBOX" = 1 ]; then   # the unprivileged run writes only FL_RW_PATHS and the lease directory; ExecStopPost (+) is outside it
    sandbox=(--property=ProtectSystem=strict --property=ProtectHome=yes --property=PrivateTmp=yes --property=NoNewPrivileges=yes
             --property=ProtectKernelTunables=yes --property=ProtectKernelModules=yes --property=ProtectControlGroups=yes
             --property=RestrictSUIDSGID=yes --property=UMask=0027 "--property=ReadWritePaths=$FL_RW_PATHS $(dirname "$LOCK_FILE")")
  fi
  "$SYSTEMD_RUN" "${envargs[@]}" --unit="$FL_UNIT" --collect --description="FOXFIRE FIRST LIGHT run" --property=Type=exec --property=User="$FL_USER" \
    --property=RuntimeMaxSec="$left" --property=KillSignal=SIGINT --property=TimeoutStopSec="$FL_GRACE_STOP" --property=LimitMEMLOCK=infinity \
    "${sandbox[@]}" --property=ExecStopPost="+$SELF restore-prod" --property=Restart=no --property=StandardOutput=journal --property=StandardError=journal \
    -- "$FLOCK" -n "$LOCK_FILE" "$@" >/dev/null \
    || { log "could not start $FL_UNIT"; close_window --reason run-not-started; die "could not start $FL_UNIT"; }
  tl fl_started; touch "$STATE_DIR/fl-started"
  echo "LAUNCHED $FL_UNIT (at most ${left}s); production is restored by the watcher, by ExecStopPost, or by the deadman at $("$DATE" -d "@$DM" -Is); deadline $("$DATE" -d "@$D" -Is)"
}
watch_fl() { # internal: runs as a transient unit started by `run`, which holds the lock until the FOXFIRE unit is launched
  local i D DM
  UNIT_EXP=$FL_UNIT
  D=$(armed_get deadline); DM=$(armed_get deadman_at)
  [ -n "$D" ] || { log "watch: no armed run window"; return 0; }
  # 1. until the run is launched: if `run` released the lock without launching (it died), close at once; never past the deadman time
  for i in $(seq 1 $(( (DM - $(now)) / POLL + 2 ))); do
    [ -e "$STATE_DIR/fl-started" ] && break
    [ -e "$STATE_DIR/armed" ] || { log "watch: window closed before the run started"; return 0; }
    if lock_is_free && [ ! -e "$STATE_DIR/fl-started" ] && [ -e "$STATE_DIR/armed" ]; then
      log "watch: the run controller is gone and nothing was launched"; close_window --reason run-aborted; return $?
    fi
    [ "$(now)" -ge "$DM" ] && break
    sleep "$POLL"
  done
  [ -e "$STATE_DIR/fl-started" ] || { [ -e "$STATE_DIR/armed" ] || return 0; log "watch: the run never started"; close_window --reason fl-never-started; return $?; }
  # 2. until the unit ends (RuntimeMaxSec ends it before the deadman time); the deadman covers a watcher that dies
  for i in $(seq 1 $(( (DM - $(now)) / POLL + 2 ))); do
    active "$FL_UNIT" || break
    [ "$(now)" -ge "$DM" ] && break
    sleep "$POLL"
  done
  tl fl_ended
  close_window --reason fl-ended
}
status() {
  echo "armed:  $([ -e "$STATE_DIR/armed" ] && tr '\n' ' ' < "$STATE_DIR/armed" || echo no)"
  echo "prod:   $("$SYSTEMCTL" is-active "$UNIT_PROD" 2>&1) health=$(healthy "$PORT_PROD" && echo ok || echo no)"
  echo "exp:    $("$SYSTEMCTL" is-active "$UNIT_EXP" 2>&1) health=$(healthy "$PORT_EXP" && echo ok || echo no)"
  echo "gpu_used_mib: $(gpu_used_mib)"
}

cmd=${1:-}; shift || true
case $cmd in
  preflight) preflight;;
  open) open_window "$@";;
  close) close_window "$@";;
  restore-prod) try_lock || { log "restore-prod: a close is running and will restore production"; exit 0; }; restore_prod_nonblocking;;
  run) run_fl "$@";;
  watch) watch_fl "$@";;
  record-prod) record_prod;;
  status) status;;
  *) sed -n '2,12p' "$0"; exit 2;;
esac
