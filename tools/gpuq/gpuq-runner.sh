#!/run/current-system/sw/bin/bash
# FOXFIRE GPU queue runner (homelab operating policy of 2026-12-09, docs/OPERATING_POLICY.md). Runs on esnixi as root, one instance.
# One job at a time, in submission order. Per job: take /run/foxfire-gpu.lock (mutual exclusion with any other GPU user, so overlapping
# experiments cannot invalidate measurements; a holder is simply waited for), stop the conflicting inference service if it is running,
# run the job immediately, kill whatever the job left behind, record the outcome, start the next one. No deadman, no quiet period, no
# duration cap unless the job names one, no restore between jobs, no manual marker: the state files are the markers.
# Job states: queued, running, succeeded, unsuccessful (ran to completion, the job wrote a verdict file that does not say "pass"), failed (non-zero exit), retry (re-queued automatically after exit 75, at most MAX_ATTEMPTS), blocked (a job it
# is `after` failed, was unsuccessful or was blocked: its prerequisite failed technically, so it cannot run; resubmit after fixing the prerequisite).
# A job outlives this runner (KillMode=process). On start the runner waits for a job that is still running, then records its exit code; a job whose
# exit code was lost (power cut, kill -9) is failed, so nothing waits on it forever.
# While a restore supervisor holds the screening lockout, no job and no engine is started. It must be given the same file: --lockout-file $GPUQ_LOCKOUT.
export PATH=/run/current-system/sw/bin:/run/wrappers/bin:$PATH
Q=${GPUQ_DIR:-/var/lib/foxfire/gpuq}; MAX_ATTEMPTS=${GPUQ_MAX_ATTEMPTS:-3}
GPU_LOCK=${GPUQ_GPU_LOCK:-/run/foxfire-gpu.lock}; LOCKOUT=${GPUQ_LOCKOUT:-/var/lib/foxfire/screening-lockout.json}
PRIMARY_DISABLED=${GPUQ_PRIMARY_DISABLED:-/var/lib/foxfire/primary.disabled}; POLL=${GPUQ_POLL:-5}; SETTLE=${GPUQ_SETTLE:-8}
mkdir -p $Q/jobs
log() { echo "$(date -Is) $*" >> $Q/runner.log; }
setstate() { printf '%s\n' "$2" > "$1/state.tmp" && mv -f "$1/state.tmp" "$1/state"; }
result() { printf '%s\n' "$2" > "$1/result.json.tmp" && mv -f "$1/result.json.tmp" "$1/result.json"; }
state_of() { cat "$Q/jobs/$1/state" 2>/dev/null || echo missing; }
jobs_list() { ls -1 $Q/jobs | grep -v '\.tmp$' | sort; }   # a .tmp folder is a submission still being written
locked_out() {   # the lockout exists and has not expired; one that cannot be read counts as held
  [ -e "$LOCKOUT" ] || return 1
  local exp; exp=$(grep -oE '"expires_epoch": *[0-9]+' "$LOCKOUT" 2>/dev/null | grep -oE '[0-9]+$')
  [ -e "$LOCKOUT" ] || return 1
  [ -z "$exp" ] || [ "$exp" -gt "$(date +%s)" ]
}
job_procs() {   # every process that carries GPUQ_JOB=$1 in its environment
  local e q
  for e in /proc/[0-9]*/environ; do
    grep -qzxF "GPUQ_JOB=$1" "$e" 2>/dev/null || continue
    q=${e#/proc/}; echo ${q%/environ}
  done
}
job_alive() {   # the job's main process; the environment check rules out a reused pid
  local pid; pid=$(cat $Q/jobs/$1/pid 2>/dev/null)
  if [ -n "$pid" ]; then grep -qzxF "GPUQ_JOB=$1" /proc/$pid/environ 2>/dev/null
  else [ -n "$(job_procs $1)" ]; fi   # started by an older runner, which wrote no pid
}
next_job() {   # the oldest queued job whose prerequisites are not failed; marks blocked ones
  for d in $(jobs_list); do
    J=$Q/jobs/$d; [ "$(cat $J/state 2>/dev/null)" = queued ] || continue
    ok=1
    if [ -f $J/after ]; then
      for dep in $(cat $J/after); do
        case "$(state_of $dep)" in
          succeeded) ;;
          failed|unsuccessful|blocked|missing) setstate $J blocked; result $J "{\"state\":\"blocked\",\"reason\":\"prerequisite $dep is $(state_of $dep)\"}"; log "blocked $d: prerequisite $dep is $(state_of $dep)"; ok=0; break ;;
          *) ok=0; break ;;   # still queued or running: wait
        esac
      done
    fi
    [ $ok = 1 ] && { echo $d; return; }
  done
}
# AFTERSHOCK AS-05: the primary endpoint resumes as soon as the queue has nothing left to run (no delay, no quiet period). It is not started when
# the queue still holds a runnable job, when Inkling holds the GPU, or when /var/lib/foxfire/primary.disabled exists. A lockout or a held GPU lock
# (an orphaned job, another GPU user) only postpones it: NEED_RESUME stays set and the idle loop tries again.
NEED_RESUME="runner start"
resume_primary() {
  [ -n "$NEED_RESUME" ] || return 0
  [ -n "$(next_job_peek)" ] && return 0
  locked_out && return 0
  local why=$NEED_RESUME
  if [ -e "$PRIMARY_DISABLED" ] || systemctl is-active --quiet inkling2-rtx || systemctl is-active --quiet foxfire-qwen4; then NEED_RESUME=; return 0; fi
  exec 8>"$GPU_LOCK"
  if flock -n 8; then
    NEED_RESUME=; log "queue empty ($why): starting foxfire-qwen4"; systemctl start --no-block foxfire-qwen4 8>&- || log "start foxfire-qwen4 failed"
  fi
  exec 8>&-
}
next_job_peek() {   # a queued job exists (prerequisites aside): the queue is not idle
  for d in $(jobs_list); do [ "$(cat $Q/jobs/$d/state 2>/dev/null)" = queued ] && { echo $d; return; }; done
}
sweep() {   # abandoned processes of job $1, main pid $2; the next job starts clean
  [ -n "$2" ] && pkill -9 -g $2 2>/dev/null   # its own process group
  # processes that left the job's process group (setsid / start_new_session servers) still carry GPUQ_JOB in their
  # environment: find and kill them too, so an orphaned server cannot hold the GPU into the next job
  local q; for q in $(job_procs $1); do log "killing $q left behind by $1"; kill -9 "$q" 2>/dev/null; done
}
finish() {   # record the outcome of job $1 from its exit code $2 ("" = lost)
  local d=$1 rc=$2 J=$Q/jobs/$1 st attempt; attempt=$(cat $J/attempt 2>/dev/null || echo 1)
  if [ -z "$rc" ]; then st=failed
  elif [ $rc = 0 ]; then st=succeeded; [ -f $J/verdict ] && ! grep -qix "pass" $J/verdict && st=unsuccessful   # ran to the end; a verdict file that does not say exactly "pass" (fail, empty, garbled: a grader that crashed) is a failure
  elif [ $rc = 75 ] && [ $attempt -lt $MAX_ATTEMPTS ]; then st=retry
  else st=failed; fi
  result $J "{\"state\":\"$st\",\"rc\":${rc:-null},\"attempt\":$attempt,\"started\":\"$(cat $J/started 2>/dev/null)\",\"finished\":\"$(date -Is)\"${3:+,\"reason\":\"$3\"}}"
  if [ $st = retry ]; then setstate $J queued; else setstate $J $st; fi
  log "end $d rc ${rc:-lost} -> $st"
}
recover() {   # jobs a previous runner left in state running
  local d J rc
  for d in $(jobs_list); do
    J=$Q/jobs/$d; [ "$(cat $J/state 2>/dev/null)" = running ] || continue
    job_alive $d && log "$d is still running from an earlier runner: waiting for it"
    while job_alive $d; do sleep $POLL; done
    sweep $d ""; rc=$(cat $J/rc 2>/dev/null)
    if [ -n "$rc" ]; then finish $d $rc "runner restarted during the job"; else finish $d "" "the runner and the job both stopped; exit code lost"; fi
  done
}
log "runner start pid $$"
recover
while :; do
  d=$(next_job); [ -z "$d" ] && { resume_primary; sleep $POLL; continue; }
  locked_out && { [ -n "$told" ] || log "screening lockout $LOCKOUT is held: waiting"; told=1; sleep $POLL; continue; }; told=
  J=$Q/jobs/$d
  exec 9>"$GPU_LOCK"; flock 9
  locked_out && { exec 9>&-; continue; }   # taken while this waited for the lock
  attempt=$(( $(cat $J/attempt 2>/dev/null || echo 0) + 1 )); echo $attempt > $J/attempt
  rm -f $J/pid $J/rc; setstate $J running; date -Is > $J/started; log "start $d attempt $attempt"; NEED_RESUME="after $d"
  for svc in inkling2-rtx foxfire-qwen4; do if systemctl is-active --quiet $svc; then log "stopping $svc for $d"; systemctl stop $svc; sleep $SETTLE; fi; done
  cap=$(cat $J/cap 2>/dev/null || echo 0)
  # the wrapper leaves the exit code on disk for a later runner; its trap keeps it waiting while the job handles a TERM from timeout
  wrap='trap : TERM INT HUP; bash "$1/cmd"; rc=$?; echo $rc > "$1/rc.tmp"; mv -f "$1/rc.tmp" "$1/rc"; exit $rc'
  ( cd $J; export GPUQ_JOB=$d; echo $BASHPID > pid; [ "$cap" -gt 0 ] && exec setsid timeout -k 30 $cap bash -c "$wrap" _ $J > $J/stdout 2> $J/stderr; exec setsid bash -c "$wrap" _ $J > $J/stdout 2> $J/stderr ) &
  pid=$!; wait $pid; rc=$?
  sweep $d $pid
  finish $d $rc
  flock -u 9; exec 9>&-
done
