#!/usr/bin/env bash
# SUPERSEDED OPERATIONS (2026-12-09): this script implements production protection (windows, deadman, restoration, authorization or manual markers) that the owner removed on 2026-12-09. It is kept as historical evidence of how earlier results were produced. Do not treat it as a requirement and do not reuse it; see docs/OPERATING_POLICY.md and docs/SUPERSEDED_OPERATIONS.md.
# Offline tests for tools/deploy/qwen4-window.sh with stubbed systemctl, systemd-run, nvidia-smi, curl, sleep and flock.
# Touches nothing outside a temp directory. Run: bash tests/deploy/test_window.sh
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
SCRIPT=$HERE/../../tools/deploy/qwen4-window.sh
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
mkdir -p "$T/bin" "$T/st" "$T/run" "$T/log"

cat > "$T/bin/systemctl" <<'EOF'
#!/usr/bin/env bash
S=$T_ST; echo "systemctl $*" >> "$S/calls"
args=(); for a in "$@"; do case $a in --no-block|-q|--value) ;; *) args+=("$a");; esac; done
op=${args[0]}; u=${args[1]:-}
state() { cat "$S/$1.state" 2>/dev/null || echo inactive; }
case $op in
  is-active) [ "$(state "$u")" = active ];;
  is-failed) [ "$(state "$u")" = failed ];;
  cat) [ "$u" = inkling2-rtx.service ] && { echo "[Service]"; echo "ExecStart=$(cat "$S/prod_exec")"; exit 0; }; [ -e "$S/$u.installed" ];;
  stop) if [ -e "$S/prod_slow_stop" ] && [ "$u" = inkling2-rtx.service ]; then echo deactivating > "$S/$u.state"; exit 0; fi
        echo inactive > "$S/$u.state"; case $u in *inkling*) echo 100 > "$S/gpu"; rm -f "$S/lease_held";; *qwen4-rtx*|*foxfire-fl.service) echo 100 > "$S/gpu";; esac;;
  start) case $u in
           *inkling*) [ -e "$S/prod_fail" ] && echo failed > "$S/$u.state" || { echo active > "$S/$u.state"; echo 26000 > "$S/gpu"; touch "$S/lease_held"; };;
           *qwen4-rtx*) if [ -e "$S/exp_fail" ]; then echo failed > "$S/$u.state"; else echo active > "$S/$u.state"; echo 24000 > "$S/gpu"; fi;;
         esac;;
  reset-failed) echo inactive > "$S/$u.state";;
  show) prop=${args[3]:-}; case ${args[2]} in
          -p) case ${args[3]} in FragmentPath|DropInPaths|Environment|User) echo "stub-$prop";; esac;;
        esac; case ${args[2]} in
          -p) case ${args[3]} in ActiveState) state "$u";; ExecStart) echo "{ path=/bin/p ; argv[]=$(cat "$S/prod_exec") ; ignore_errors=no }";; MainPID) echo 4242;; esac;; esac;;
esac
EOF
cat > "$T/bin/nvidia-smi" <<'EOF'
#!/usr/bin/env bash
case "$*" in
  *query-compute-apps*) [ -e "$T_ST/gpu_pid" ] && cat "$T_ST/gpu_pid";;
  *query-gpu=name*) echo "NVIDIA GeForce RTX 5090, $(cat "$T_ST/gpu"), 32607";;
  *) cat "$T_ST/gpu";;
esac
EOF
cat > "$T/bin/ss" <<'EOF'
#!/usr/bin/env bash
cat "$T_ST/conns" 2>/dev/null; exit 0
EOF
cat > "$T/bin/flock-lease" <<'EOF'
#!/usr/bin/env bash
# flock -n FILE CMD...: fails at once while the lease is held (the stub of production holding it), else runs CMD
[ "$1" = -n ] && shift; shift
[ -e "$T_ST/lease_held" ] && exit 1
exec "$@"
EOF
cat > "$T/bin/curl" <<'EOF'
#!/usr/bin/env bash
url=${@: -1}
case $url in
  *:18081/health) [ "$(cat "$T_ST/inkling2-rtx.service.state" 2>/dev/null)" = active ] && [ ! -e "$T_ST/prod_unhealthy" ];;
  *:18081/v1/models) [ "$(cat "$T_ST/inkling2-rtx.service.state" 2>/dev/null)" = active ] && [ ! -e "$T_ST/prod_noendpoint" ];;
  *:18082/health) [ "$(cat "$T_ST/qwen4-rtx-exp.service.state" 2>/dev/null)" = active ] && [ ! -e "$T_ST/exp_nohealth" ];;
  *) exit 7;;
esac
EOF
cat > "$T/bin/systemd-run" <<'EOF'
#!/usr/bin/env bash
echo "systemd-run $*" >> "$T_ST/calls"
[ -e "$T_ST/deadman_fail" ] && exit 1
# keep the command that the timer would run: everything after the last option
cmd=(); for a in "$@"; do case $a in --*) ;; *) cmd+=("$a");; esac; done
unit=; for a in "$@"; do case $a in --unit=*) unit=${a#--unit=};; esac; done
case $unit in
  foxfire-fl.service) [ -e "$T_ST/fl_nostart" ] && exit 1; echo active > "$T_ST/foxfire-fl.service.state"; echo 24000 > "$T_ST/gpu"; echo "$*" > "$T_ST/fl.args";;
  foxfire-fl-watch) echo "$*" > "$T_ST/watch.args";;
  *) printf '%s\n' "${cmd[*]}" > "$T_ST/deadman.cmd";;
esac
EOF
cat > "$T/bin/sleep" <<'EOF'
#!/usr/bin/env bash
exit 0
EOF
cat > "$T/bin/flock" <<'EOF'
#!/usr/bin/env python3
import fcntl, sys, time
a = sys.argv[1:]; nb = "-n" in a; wait = None
if "-w" in a: wait = float(a[a.index("-w") + 1])
fd = int([x for x in a if x.isdigit()][-1])
end = time.time() + (wait or 0)
while True:
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB); sys.exit(0)
    except OSError:
        if nb or time.time() >= end: sys.exit(1)
        time.sleep(0.05)
EOF
REAL_DATE=$(command -v date)
cat > "$T/bin/fakedate" <<EOF
#!/usr/bin/env bash
# the real clock, shifted by \$T_ST/time_offset seconds for +%s (lets a test move past the deadline)
if [ "\${1:-}" = "+%s" ]; then echo \$(( \$($REAL_DATE +%s) + \$(cat "\$T_ST/time_offset" 2>/dev/null || echo 0) )); else exec $REAL_DATE "\$@"; fi
EOF
chmod +x "$T/bin/"*
export DATE=$T/bin/fakedate FL_RW_PATHS="$T/rw/run $T/rw/ledger.md" FL_USER=$(id -un) FL_GROUP=$(id -gn)
export T_ST=$T/st PATH="$T/bin:$PATH"
export STATE_DIR=$T/run LOG_DIR=$T/log POLL=1 READY_TIMEOUT=5 PROD_READY_TIMEOUT=5 GRACE=60 MEMINFO=$T/meminfo SELF=$SCRIPT
export SYSTEMCTL=systemctl SYSTEMD_RUN=systemd-run NVIDIA_SMI=nvidia-smi CURL=curl SS=ss FLOCK=$T/bin/flock-lease PROC_ROOT=$T/proc LOCK_FILE=$T/lease
mkdir -p "$T/proc/4242"; echo "0::/system.slice/inkling2-rtx.service" > "$T/proc/4242/cgroup"
echo "MemAvailable: 83886080 kB" > "$T/meminfo"

pass=0; fail=0
ok() { if [ "$1" = 0 ]; then pass=$((pass+1)); echo "ok   $2"; else fail=$((fail+1)); echo "FAIL $2"; fi; }
reset() {
  rm -f "$T/st/"* "$T/run/"*; : > "$T/st/calls"
  echo active > "$T/st/inkling2-rtx.service.state"; echo inactive > "$T/st/qwen4-rtx-exp.service.state"; echo inactive > "$T/st/foxfire-fl.service.state"
  touch "$T/st/lease_held"; echo 4242 > "$T/st/gpu_pid"
  touch "$T/st/qwen4-rtx-exp.service.installed"; echo 26000 > "$T/st/gpu"; echo "/bin/inkling2-api --port 18081" > "$T/st/prod_exec"
}
run() { bash "$SCRIPT" "$@" >"$T/out" 2>&1; echo $? > "$T/rc"; }
rc() { cat "$T/rc"; }
st() { cat "$T/st/$1.state"; }

reset; run preflight; ok "$(rc)" "preflight passes on a healthy production"
reset; touch "$T/st/prod_unhealthy"; run preflight; [ "$(rc)" != 0 ]; ok $? "preflight refuses an unhealthy production"
reset; rm "$T/st/qwen4-rtx-exp.service.installed"; run preflight; [ "$(rc)" != 0 ]; ok $? "preflight refuses when the experimental unit is not installed"
reset; run open 200; [ "$(rc)" != 0 ] && ! grep -qE "stop( --no-block)? inkling" "$T/st/calls"; ok $? "open refuses a window shorter than 300 s and stops nothing"

reset; run open 3600; [ "$(rc)" = 0 ] && [ "$(st inkling2-rtx.service)" = inactive ] && [ "$(st qwen4-rtx-exp.service)" = active ] && [ -e "$T/run/armed" ]
ok $? "open: production stopped, experiment active, window armed"
first_dm=$(grep -n systemd-run "$T/st/calls" | head -1 | cut -d: -f1); first_stop=$(grep -nE "stop( --no-block)? inkling" "$T/st/calls" | head -1 | cut -d: -f1)
[ -n "$first_dm" ] && [ -n "$first_stop" ] && [ "$first_dm" -lt "$first_stop" ]; ok $? "deadman timer is armed BEFORE production is stopped"
grep -q -- "--on-active=3660s" "$T/st/calls"; ok $? "deadman fires at max_seconds + grace"
run close; [ "$(rc)" = 0 ] && [ "$(st inkling2-rtx.service)" = active ] && [ "$(st qwen4-rtx-exp.service)" = inactive ] && [ ! -e "$T/run/armed" ]
ok $? "close: experiment stopped, production restored, window disarmed"
grep -q "stop qwen4-window-deadman.timer" "$T/st/calls"; ok $? "close cancels the deadman timer"

reset; run open 3600; run close --reason deadman; run close
[ "$(rc)" = 0 ] && grep -q "no armed window" "$T/out"; ok $? "close is idempotent"

reset; run open 3600; bash -c "$(cat "$T/st/deadman.cmd")" >/dev/null 2>&1
[ "$(st inkling2-rtx.service)" = active ] && [ ! -e "$T/run/armed" ]; ok $? "the deadman command alone restores production (no SSH, no operator)"

reset; run open 3600; echo inactive > "$T/st/qwen4-rtx-exp.service.state"; echo 100 > "$T/st/gpu"
run restore-prod; [ "$(st inkling2-rtx.service)" = active ]; ok $? "ExecStopPost path: restore-prod starts production after the experiment dies"
reset; echo inactive > "$T/st/inkling2-rtx.service.state"; run restore-prod
[ "$(st inkling2-rtx.service)" = inactive ]; ok $? "restore-prod does nothing when no window is armed"
reset; echo inactive > "$T/st/inkling2-rtx.service.state"; run close
[ "$(st inkling2-rtx.service)" = inactive ]; ok $? "close does not start a production the operator stopped on purpose"

reset; touch "$T/st/exp_nohealth"; run open 3600; [ "$(rc)" = 3 ] && [ "$(st inkling2-rtx.service)" = active ] && [ "$(st qwen4-rtx-exp.service)" = inactive ]
ok $? "experiment never healthy: production restored, exit 3"
reset; touch "$T/st/exp_fail"; run open 3600; [ "$(rc)" = 3 ] && [ "$(st inkling2-rtx.service)" = active ]; ok $? "experiment fails to start: production restored"
reset; touch "$T/st/deadman_fail"; run open 3600; [ "$(rc)" != 0 ] && [ "$(st inkling2-rtx.service)" = active ] && [ ! -e "$T/run/armed" ]
ok $? "cannot arm the deadman: production is never stopped"
reset; run open 3600; echo "/bin/other --changed" > "$T/st/prod_exec"; run close; [ "$(rc)" != 0 ] && grep -q "RESTORE MISMATCH" "$T/out"
ok $? "close reports a production identity mismatch instead of claiming success"
reset; run open 3600; touch "$T/st/prod_fail"; run close; [ "$(rc)" != 0 ] && grep -q "RESTORE FAILED" "$T/out"; ok $? "failed production restore is reported loudly"

reset; run open 3600; echo inactive > "$T/st/qwen4-rtx-exp.service.state"
python3 - "$T/run/lock" <<'PY' &
import fcntl, sys, time
f = open(sys.argv[1], "w"); fcntl.flock(f, fcntl.LOCK_EX); time.sleep(4)
PY
holder=$!; sleep 0.5 2>/dev/null; /bin/sleep 0.5
run restore-prod; [ "$(rc)" = 0 ] && grep -q "a close is running" "$T/out" && [ "$(st inkling2-rtx.service)" = inactive ]
ok $? "restore-prod while a close holds the lock returns at once (no deadlock) and leaves the restore to the close"
kill "$holder" 2>/dev/null; wait "$holder" 2>/dev/null

reset; grep -qE "pkill|killall" "$SCRIPT"; [ $? -ne 0 ]; ok $? "no pkill or killall in the script"
grep -qi omniroute "$SCRIPT"; [ $? -ne 0 ]; ok $? "the script never mentions OmniRoute"

# ------------------------------------------------------------------ FIRST LIGHT run mode
reset; run record-prod; [ "$(rc)" = 0 ] && ! grep -qE "^systemctl (stop|start)" "$T/st/calls" && grep -q "ExecStart=" "$(ls "$T"/log/prod-record-*.txt | head -1)" \
  && grep -q "gpu_pids: 4242" "$(ls "$T"/log/prod-record-*.txt | head -1)"
ok $? "record-prod writes the production unit and GPU ownership and changes nothing"
reset; echo "x" > "$T/st/conns"; run run 3600 -- /bin/true; [ "$(rc)" != 0 ] && ! grep -qE "stop( --no-block)? inkling" "$T/st/calls" && [ "$(st inkling2-rtx.service)" = active ]
ok $? "run refuses while production has active connections, stops nothing"
reset; rm "$T/st/lease_held"; run run 3600 -- /bin/true; [ "$(rc)" != 0 ] && grep -q "lease convention is not in force" "$T/out" && ! grep -qE "stop( --no-block)? inkling" "$T/st/calls"
ok $? "run refuses when the 5090 lease is not held by production (convention not in force)"
reset; run run 3600 --precheck false -- -- /bin/true; [ "$(rc)" != 0 ] && grep -q "precheck failed" "$T/out" && ! grep -qE "stop( --no-block)? inkling" "$T/st/calls" && [ ! -e "$T/run/armed" ]
ok $? "run: a failing precheck (e.g. a missing authorization) changes nothing"
reset; run run 3600 --precheck true -- -- /bin/echo go; [ "$(rc)" = 0 ] && grep -q "precheck passed" "$T/out" && [ "$(st foxfire-fl.service)" = active ]
ok $? "run: a passing precheck lets the window proceed"
reset; run run 200 -- /bin/true; [ "$(rc)" != 0 ] && ! grep -qE "stop( --no-block)? inkling" "$T/st/calls"; ok $? "run refuses a window shorter than 300 s"
reset; FOXFIRE_RUN_ROOT=$T/rw/runs/x FOXFIRE_PACK=/var/lib/foxfire/packs/p run run 3600 -- /bin/echo first-light
[ "$(rc)" = 0 ] && [ "$(st inkling2-rtx.service)" = inactive ] && [ "$(st foxfire-fl.service)" = active ] && [ -e "$T/run/armed" ] && [ -e "$T/run/fl-started" ]
ok $? "run: production stopped, FOXFIRE unit launched, window armed"
first_dm=$(grep -n "unit=qwen4-window-deadman" "$T/st/calls" | head -1 | cut -d: -f1); first_w=$(grep -n "unit=foxfire-fl-watch" "$T/st/calls" | head -1 | cut -d: -f1)
first_stop=$(grep -nE "stop( --no-block)? inkling" "$T/st/calls" | head -1 | cut -d: -f1); first_fl=$(grep -n "unit=foxfire-fl.service" "$T/st/calls" | head -1 | cut -d: -f1)
[ "$first_dm" -lt "$first_stop" ] && [ "$first_w" -lt "$first_stop" ] && [ "$first_stop" -lt "$first_fl" ]
ok $? "deadman and watcher are armed BEFORE production is stopped; FOXFIRE starts only after"
grep -qE -- "--property=RuntimeMaxSec=33[0-9][0-9] " "$T/st/fl.args" && grep -q -- "--property=KillSignal=SIGINT" "$T/st/fl.args" && grep -q -- "--property=ExecStopPost=+$SCRIPT restore-prod" "$T/st/fl.args"
ok $? "FOXFIRE unit: runtime limit = deadline - restore - kill budgets (<= 3390 s of a 3600 s window), SIGINT first, ExecStopPost restores production"
grep -q -- "--setenv=FOXFIRE_RUN_ROOT=$T/rw/runs/x" "$T/st/fl.args" && grep -q -- "--setenv=FOXFIRE_PACK=/var/lib/foxfire/packs/p" "$T/st/fl.args" && ! grep -q -- "--setenv=T_ST" "$T/st/fl.args"
ok $? "the unit receives the plan's FOXFIRE_* variables and nothing else of the caller's environment"
grep -q -- "-- $T/bin/flock-lease -n $T/lease /bin/echo first-light" "$T/st/fl.args"; ok $? "FOXFIRE takes the 5090 lease without waiting (flock -n) around the command"
t0=$(grep "^t0=" "$T/run/armed" | cut -d= -f2); grep -q "^deadline=$((t0+3600))$" "$T/run/armed" && grep -q "^deadman_at=$((t0+3420))$" "$T/run/armed" && grep -q -- "--on-calendar=" "$T/st/calls" && grep -q -- "--timer-property=AccuracySec=1s" "$T/st/calls" && grep -q "mode=run" "$T/run/armed" && grep -q "record=$T/log/prod-record-" "$T/run/armed"
ok $? "one absolute deadline (T0 + window); deadman at deadline - restore budget, 1 s accuracy; production record in the armed state"
# the run ends by itself: the watcher closes the window and verifies
echo inactive > "$T/st/foxfire-fl.service.state"; echo 100 > "$T/st/gpu"
UNIT_EXP=foxfire-fl.service run watch 3600
[ "$(rc)" = 0 ] && [ "$(st inkling2-rtx.service)" = active ] && [ ! -e "$T/run/armed" ] && [ ! -e "$T/run/fl-started" ] && grep -q "verify: GET /v1/models answers" "$T/out" \
  && grep -q "verify: 1 GPU process(es) belong to inkling2-rtx.service" "$T/out" && grep -q "reason=fl-ended" "$T/out"
ok $? "run ended: watcher restores production, verifies GPU ownership and the endpoint, disarms"
# failure and interruption paths
reset; run run 3600 -- /bin/false; echo inactive > "$T/st/foxfire-fl.service.state"; echo 100 > "$T/st/gpu"; run restore-prod
[ "$(st inkling2-rtx.service)" = active ]; ok $? "FOXFIRE command fails: ExecStopPost restore-prod brings production back"
reset; run run 3600 -- /bin/sleep 9999; UNIT_EXP=foxfire-fl.service bash -c "$(cat "$T/st/deadman.cmd")" >/dev/null 2>&1
[ "$(st inkling2-rtx.service)" = active ] && [ "$(st foxfire-fl.service)" = inactive ] && [ ! -e "$T/run/armed" ]
ok $? "timeout/interruption with no operator: the deadman alone stops FOXFIRE and restores production"
reset; touch "$T/st/fl_nostart"; run run 3600 -- /bin/true; [ "$(rc)" != 0 ] && [ "$(st inkling2-rtx.service)" = active ] && [ ! -e "$T/run/armed" ]
ok $? "FOXFIRE unit cannot be started: production restored at once"
reset; touch "$T/st/deadman_fail"; run run 3600 -- /bin/true; [ "$(rc)" != 0 ] && [ "$(st inkling2-rtx.service)" = active ] && ! grep -qE "stop( --no-block)? inkling" "$T/st/calls"
ok $? "run: cannot arm the deadman, production is never stopped"
reset; run run 3600 -- /bin/true; echo inactive > "$T/st/foxfire-fl.service.state"; echo 100 > "$T/st/gpu"; echo 9999 > "$T/st/gpu_pid"
UNIT_EXP=foxfire-fl.service run watch 3600; [ "$(rc)" != 0 ] && grep -q "RESTORED BUT NOT VERIFIED" "$T/out" && grep -q "is not in inkling2-rtx.service" "$T/out"
ok $? "restored but a GPU process outside production: reported as not verified"
reset; run run 3600 -- /bin/true; echo inactive > "$T/st/foxfire-fl.service.state"; echo 100 > "$T/st/gpu"; touch "$T/st/prod_noendpoint"
UNIT_EXP=foxfire-fl.service run watch 3600; [ "$(rc)" != 0 ] && grep -q "GET /v1/models failed" "$T/out"
ok $? "restored but the production endpoint does not answer: reported as not verified"
# ------------------------------------------------------------------ one absolute deadline, budgets, sandbox, outage record
reset; run run 600 -- /bin/true; [ "$(rc)" != 0 ] && grep -q "shorter than its budgets" "$T/out" && ! grep -qE "stop( --no-block)? inkling" "$T/st/calls"
ok $? "run refuses a window that cannot hold stop + gpu + minimum run + kill + restore budgets"
reset; FL_RW_PATHS= run run 3600 -- /bin/true; [ "$(rc)" != 0 ] && grep -q "FL_RW_PATHS" "$T/out" && ! grep -qE "stop( --no-block)? inkling" "$T/st/calls"
ok $? "run refuses without a declared write boundary"
reset; mkdir -p "$T/rw/used"; FOXFIRE_RUN_ROOT=$T/rw/used run run 3600 -- /bin/true; [ "$(rc)" != 0 ] && grep -q "already exists" "$T/out" && ! grep -qE "stop( --no-block)? inkling" "$T/st/calls"
ok $? "run refuses a run root that already exists (used once), stops nothing"
reset; rm -rf "$T/rw/r1"; touch "$T/st/prod_slow_stop"; STOP_BUDGET=3 FOXFIRE_RUN_ROOT=$T/rw/r1 run run 3600 -- /bin/echo x
[ "$(rc)" != 0 ] && grep -q "STOP OVERRAN" "$T/out" && [ ! -e "$T/st/fl.args" ] && [ "$(st inkling2-rtx.service)" = active ] && [ ! -e "$T/rw/r1" ] && [ ! -e "$T/run/armed" ]
ok $? "production stop overruns its budget: the run is abandoned, production restored, the empty run root removed"
grep -q "reason=stop-overran" "$T/log/window.log" && ls "$T"/log/outage-*.txt >/dev/null 2>&1; ok $? "the abandoned window still writes an outage record"
reset; rm -rf "$T/rw/r2" "$T"/log/outage-*.txt; FOXFIRE_RUN_ROOT=$T/rw/r2 run run 3600 -- /bin/echo x
[ "$(rc)" = 0 ] && [ -d "$T/rw/r2" ] && [ "$(stat -c %a "$T/rw/r2" 2>/dev/null || stat -f %Lp "$T/rw/r2")" = 750 ]
ok $? "the controller creates the run root (0750, the run's user) before production is stopped"
grep -q -- "--property=ProtectSystem=strict" "$T/st/fl.args" && grep -q -- "--property=NoNewPrivileges=yes" "$T/st/fl.args" && grep -q -- "--property=ProtectHome=yes" "$T/st/fl.args" \
  && grep -q -- "--property=ReadWritePaths=$T/rw/run $T/rw/ledger.md $T" "$T/st/fl.args" && grep -q -- "--property=ExecStopPost=+" "$T/st/fl.args" && grep -q -- "--property=User=$(id -un)" "$T/st/fl.args"
ok $? "the unprivileged unit is sandboxed: read-only system, writes only FL_RW_PATHS and the lease directory; recovery (ExecStopPost +) runs as root outside it"
grep -q -- "--property=TimeoutStopSec=30" "$T/st/fl.args"; ok $? "SIGKILL 30 s after SIGINT (the kill budget)"
echo inactive > "$T/st/foxfire-fl.service.state"; echo 100 > "$T/st/gpu"; run watch
o=$(ls "$T"/log/outage-*.txt | head -1); [ "$(rc)" = 0 ] && grep -q "^outage_s=" "$o" && grep -q "deadline: MET" "$o" && grep -q "^stop_issued=" "$o" && grep -q "^verified=" "$o"
ok $? "normal end: outage record with the timeline, outage seconds and deadline MET"
reset; rm -rf "$T/rw/r3" "$T"/log/outage-*.txt; FOXFIRE_RUN_ROOT=$T/rw/r3 run run 3600 -- /bin/echo x; echo inactive > "$T/st/foxfire-fl.service.state"; echo 100 > "$T/st/gpu"
echo 4000 > "$T/st/time_offset"; run watch; o=$(ls "$T"/log/outage-*.txt | head -1); grep -q "deadline: MISSED by" "$o"
ok $? "a restore after the deadline is reported as DEADLINE MISSED, not as success"
reset; rm -f "$T"/log/outage-*.txt; now=$(date +%s); echo inactive > "$T/st/inkling2-rtx.service.state"; echo 100 > "$T/st/gpu"
printf '%s\n' "mode=run" "t0=$now" "deadline=$((now+1800))" "deadman_at=$((now+1620))" "prod_identity=" "run_root=" > "$T/run/armed"; echo "stop_issued=$now" > "$T/run/timeline"
run watch; [ "$(st inkling2-rtx.service)" = active ] && grep -q "run controller is gone" "$T/out" && [ ! -e "$T/run/armed" ]
ok $? "watcher: the controller died after stopping production and before launching: production restored at once"
reset; run run 3600 -- /bin/echo x; t0=$(grep "^t0=" "$T/run/armed" | cut -d= -f2); dm=$(grep "^deadman_at=" "$T/run/armed" | cut -d= -f2); fe=$(grep "^fl_end=" "$T/run/armed" | cut -d= -f2)
[ $((fe + 30)) = "$dm" ] && [ $((dm + 180)) = $((t0 + 3600)) ]; ok $? "budget arithmetic: run end + kill = deadman time; deadman + restore = deadline"
# nixpkgs' non-interactive bash has no `compgen` (no programmable completion): the plan variables must still reach the unit
echo 'enable -n compgen 2>/dev/null || true' > "$T/nocompgen"
reset; rm -rf "$T/rw/r4"; BASH_ENV=$T/nocompgen FOXFIRE_RUN_ROOT=$T/rw/r4 FOXFIRE_PACK=/p run run 3600 -- /bin/echo x
[ "$(rc)" = 0 ] && grep -q -- "--setenv=FOXFIRE_RUN_ROOT=$T/rw/r4" "$T/st/fl.args" && grep -q -- "--setenv=FOXFIRE_PACK=/p" "$T/st/fl.args" && ! grep -q "command not found" "$T/out"
ok $? "FOXFIRE_* reach the unit on a bash without compgen (the FIRST LIGHT attempt-1 defect)"
echo "passed $pass, failed $fail"; [ "$fail" = 0 ]
