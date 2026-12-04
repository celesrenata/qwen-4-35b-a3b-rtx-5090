#!/usr/bin/env bash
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
  cat) [ -e "$S/$u.installed" ];;
  stop) echo inactive > "$S/$u.state"; case $u in *inkling*) echo 100 > "$S/gpu";; *qwen4-rtx*) echo 100 > "$S/gpu";; esac;;
  start) case $u in
           *inkling*) [ -e "$S/prod_fail" ] && echo failed > "$S/$u.state" || { echo active > "$S/$u.state"; echo 26000 > "$S/gpu"; };;
           *qwen4-rtx*) if [ -e "$S/exp_fail" ]; then echo failed > "$S/$u.state"; else echo active > "$S/$u.state"; echo 24000 > "$S/gpu"; fi;;
         esac;;
  reset-failed) echo inactive > "$S/$u.state";;
  show) prop=${args[3]:-}; case ${args[2]} in
          -p) case ${args[3]} in ExecStart) echo "{ path=/bin/p ; argv[]=$(cat "$S/prod_exec") ; ignore_errors=no }";; MainPID) echo 4242;; esac;; esac;;
esac
EOF
cat > "$T/bin/nvidia-smi" <<'EOF'
#!/usr/bin/env bash
cat "$T_ST/gpu"
EOF
cat > "$T/bin/curl" <<'EOF'
#!/usr/bin/env bash
url=${@: -1}
case $url in
  *:18081/health) [ "$(cat "$T_ST/inkling2-rtx.service.state" 2>/dev/null)" = active ] && [ ! -e "$T_ST/prod_unhealthy" ];;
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
printf '%s\n' "${cmd[*]}" > "$T_ST/deadman.cmd"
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
chmod +x "$T/bin/"*
export T_ST=$T/st PATH="$T/bin:$PATH"
export STATE_DIR=$T/run LOG_DIR=$T/log POLL=1 READY_TIMEOUT=5 PROD_READY_TIMEOUT=5 GRACE=60 MEMINFO=$T/meminfo SELF=$SCRIPT
export SYSTEMCTL=systemctl SYSTEMD_RUN=systemd-run NVIDIA_SMI=nvidia-smi CURL=curl
echo "MemAvailable: 83886080 kB" > "$T/meminfo"

pass=0; fail=0
ok() { if [ "$1" = 0 ]; then pass=$((pass+1)); echo "ok   $2"; else fail=$((fail+1)); echo "FAIL $2"; fi; }
reset() {
  rm -f "$T/st/"* "$T/run/"*; : > "$T/st/calls"
  echo active > "$T/st/inkling2-rtx.service.state"; echo inactive > "$T/st/qwen4-rtx-exp.service.state"
  touch "$T/st/qwen4-rtx-exp.service.installed"; echo 26000 > "$T/st/gpu"; echo "/bin/inkling2-api --port 18081" > "$T/st/prod_exec"
}
run() { bash "$SCRIPT" "$@" >"$T/out" 2>&1; echo $? > "$T/rc"; }
rc() { cat "$T/rc"; }
st() { cat "$T/st/$1.state"; }

reset; run preflight; ok "$(rc)" "preflight passes on a healthy production"
reset; touch "$T/st/prod_unhealthy"; run preflight; [ "$(rc)" != 0 ]; ok $? "preflight refuses an unhealthy production"
reset; rm "$T/st/qwen4-rtx-exp.service.installed"; run preflight; [ "$(rc)" != 0 ]; ok $? "preflight refuses when the experimental unit is not installed"
reset; run open 200; [ "$(rc)" != 0 ] && ! grep -q "stop inkling" "$T/st/calls"; ok $? "open refuses a window shorter than 300 s and stops nothing"

reset; run open 3600; [ "$(rc)" = 0 ] && [ "$(st inkling2-rtx.service)" = inactive ] && [ "$(st qwen4-rtx-exp.service)" = active ] && [ -e "$T/run/armed" ]
ok $? "open: production stopped, experiment active, window armed"
first_dm=$(grep -n systemd-run "$T/st/calls" | head -1 | cut -d: -f1); first_stop=$(grep -n "stop inkling" "$T/st/calls" | head -1 | cut -d: -f1)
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
echo "passed $pass, failed $fail"; [ "$fail" = 0 ]
