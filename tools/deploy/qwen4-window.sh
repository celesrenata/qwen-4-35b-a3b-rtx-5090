#!/usr/bin/env bash
# qwen4-window: a bounded, self-restoring GPU window for the experimental Qwen4 service on the production host.
# Runs ON the host (as root). Nothing in it depends on the SSH session that started it.
#
#   preflight            read-only checks; changes nothing                       (safe any time)
#   open <max_seconds>   stop production, start qwen4-rtx-exp, wait until healthy   (PRODUCTION-IMPACTING: needs owner approval)
#   close [--reason R]   stop qwen4-rtx-exp, start production, verify identity       (idempotent, also called by the safety nets)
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
POLL=${POLL:-3}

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
  mkdir -p "$STATE_DIR"; exec 9>"$STATE_DIR/lock"; flock -w 120 9 || die "another qwen4-window command holds the lock"; LOCKED=1
}
try_lock() { # for ExecStopPost: if a close is running it restores production itself, and waiting here would deadlock its `systemctl stop`
  [ "$LOCKED" = 1 ] && return 0
  mkdir -p "$STATE_DIR"; exec 9>"$STATE_DIR/lock"; flock -n 9 || return 1; LOCKED=1
}

wait_gpu_free() { # production's process has exited; wait for the driver to release its memory
  local i used
  for i in $(seq 1 60); do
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
  local reason=unspecified want got i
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
  want=$(grep '^prod_identity=' "$STATE_DIR/armed" 2>/dev/null | cut -d= -f2-)
  restore_prod_nonblocking
  for i in $(seq 1 $(( PROD_READY_TIMEOUT / POLL ))); do
    if "$SYSTEMCTL" is-failed -q "$UNIT_PROD"; then log "RESTORE FAILED: $UNIT_PROD is failed; inspect: journalctl -u $UNIT_PROD -n 50"; return 1; fi
    if active "$UNIT_PROD" && healthy "$PORT_PROD"; then
      got=$(prod_identity)
      if [ -n "$want" ] && [ "$want" != "$got" ]; then log "RESTORE MISMATCH: identity $got, recorded $want"; return 1; fi
      rm -f "$STATE_DIR/armed"
      "$SYSTEMCTL" stop "$DEADMAN.timer" >/dev/null 2>&1 || true
      log "restored: production healthy, identity ${got}, reason=$reason"
      return 0
    fi
    sleep "$POLL"
  done
  log "RESTORE NOT READY after ${PROD_READY_TIMEOUT}s"
  return 1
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
  status) status;;
  *) sed -n '2,12p' "$0"; exit 2;;
esac
