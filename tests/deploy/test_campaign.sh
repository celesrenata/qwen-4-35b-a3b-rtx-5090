#!/usr/bin/env bash
# SUPERSEDED OPERATIONS (2026-12-09): this script implements production protection (windows, deadman, restoration, authorization or manual markers) that the owner removed on 2026-12-09. It is kept as historical evidence of how earlier results were produced. Do not treat it as a requirement and do not reuse it; see docs/OPERATING_POLICY.md and docs/SUPERSEDED_OPERATIONS.md.
# Offline tests for tools/deploy/qwen4-campaign.sh on top of the REAL tools/deploy/qwen4-window.sh, with systemctl, systemd-run, nvidia-smi, curl, ss, flock stubbed
# (the stub set of tests/deploy/test_window.sh is reused, not copied). The controller is a stub that records its argv. Touches nothing outside a temp directory.
# Run: bash tests/deploy/test_campaign.sh
HERE=$(cd "$(dirname "$0")" && pwd)
eval "$(sed -n '1,/^st() /p' "$HERE/test_window.sh")"
set -u
unset FL_RW_PATHS            # the wrapper derives it (run root + ledger); the window test header exports its own
WINDOW_SH=$SCRIPT
CAMP=$HERE/../../tools/deploy/qwen4-campaign.sh
export WINDOW_SH FOXFIRE_PY=python3 REPO_ROOT=$T/repo LEDGER=$T/rw/ledger.md CAMPAIGN_PY=$T/campaign_stub.py
mkdir -p "$T/repo" "$T/rw"
cat > "$CAMPAIGN_PY" <<'EOF'
import os, sys
open(os.environ["T_ST"] + "/campaign.calls", "a").write(" ".join(sys.argv[1:]) + "\n")
sys.exit(1 if sys.argv[1] == "validate" and os.path.exists(os.environ["T_ST"] + "/validate_fail") else 0)
EOF
cat > "$T/write_manifest.py" <<'EOF'
import json, sys
f, hf, total, rr = sys.argv[1:5]
json.dump({"host_frozen": hf == "true", "plans": [{"experiment_id": "wf-06", "plan_sha256": "ab" * 32 if hf == "true" else None, "window": 1}],
           "windows": [{"index": 1, "plans": ["wf-06"], "total_s": int(total), "run_root": rr}]}, open(f, "w"))
EOF
write_manifest() { python3 "$T/write_manifest.py" "$@"; }
crun() { bash "$CAMP" "$@" >"$T/out" 2>&1; echo $? > "$T/rc"; }
nostop() { ! grep -qE "stop( --no-block)? inkling" "$T/st/calls"; }
M=$T/manifest.json
reset; write_manifest "$M" false 3000 "$T/rw/r1"; crun run "$M" 1; [ "$(rc)" != 0 ] && grep -q "not a host manifest" "$T/out" && nostop
ok $? "run refuses a manifest without host plan hashes and stops nothing"
reset; write_manifest "$M" true 3000 "$T/rw/r1"; crun run "$M" 7; [ "$(rc)" != 0 ] && grep -q "not in" "$T/out" && nostop
ok $? "run refuses an unknown window"
reset; crun run "$M" 1 2000; [ "$(rc)" != 0 ] && grep -q "shorter than the plans and budgets" "$T/out" && nostop
ok $? "run refuses a window shorter than its plans and budgets"
reset; touch "$T/st/validate_fail"; crun run "$M" 1; [ "$(rc)" != 0 ] && grep -q "precheck failed" "$T/out" && nostop && [ ! -e "$T/run/armed" ]
ok $? "a failing validation (drift, missing or consumed authorization) runs before T0 and changes nothing"
rm -rf "$T/rw/r1"; reset; rm -f "$T/st/campaign.calls"; crun run "$M" 1
[ "$(rc)" = 0 ] && [ "$(st inkling2-rtx.service)" = inactive ] && [ "$(st foxfire-fl.service)" = active ] && grep -q "^window_s=3000$" "$T/run/armed"
ok $? "run: validated, window opened for the window's own total, production stopped, controller unit launched"
grep -q "^validate --manifest $M --window 1 --root $T/repo --ledger $T/rw/ledger.md" "$T/st/campaign.calls"; ok $? "validate ran as the window precheck with the host manifest, repo root and ledger"
grep -q -- "-- $T/bin/flock-lease -n $T/lease python3 $T/campaign_stub.py run --manifest $M --window 1 --root $T/repo --ledger $T/rw/ledger.md" "$T/st/fl.args"
ok $? "the controller runs under the 5090 lease (flock -n) with the manifest and window"
grep -q -- "--setenv=FOXFIRE_RUN_ROOT=$T/rw/r1" "$T/st/fl.args" && grep -q -- "ReadWritePaths=$T/rw/r1 $T/rw/ledger.md" "$T/st/fl.args"; ok $? "run root from the manifest; the unit may write the run root and the ledger only"
[ -d "$T/rw/r1" ]; ok $? "the window created the run root before production was stopped"
first_stop=$(grep -nE "stop( --no-block)? inkling" "$T/st/calls" | head -1 | cut -d: -f1); first_dm=$(grep -n "unit=qwen4-window-deadman" "$T/st/calls" | head -1 | cut -d: -f1)
[ "$first_dm" -lt "$first_stop" ]; ok $? "one absolute deadline and the deadman are armed before production is stopped (the window script's own order)"
# the controller ends (any exit code): the watcher restores and verifies production
echo inactive > "$T/st/foxfire-fl.service.state"; echo 100 > "$T/st/gpu"; UNIT_EXP=foxfire-fl.service run watch 3000
[ "$(rc)" = 0 ] && [ "$(st inkling2-rtx.service)" = active ] && grep -q "verify: GET /v1/models answers" "$T/out" && grep -q "verify: 1 GPU process(es) belong to inkling2-rtx.service" "$T/out" && grep -q "reason=fl-ended" "$T/out"
ok $? "controller finished or failed fatally: production restored, GPU ownership and endpoint verified"
reset; rm -rf "$T/rw/r1"; crun run "$M" 1; echo inactive > "$T/st/foxfire-fl.service.state"; echo 100 > "$T/st/gpu"; touch "$T/st/prod_noendpoint"; UNIT_EXP=foxfire-fl.service run watch 3000
[ "$(rc)" != 0 ] && grep -q "GET /v1/models failed" "$T/out"; ok $? "restored but /v1/models silent: reported as not verified"
reset; rm -rf "$T/rw/r1"; crun run "$M" 1; UNIT_EXP=foxfire-fl.service bash -c "$(cat "$T/st/deadman.cmd")" >/dev/null 2>&1
[ "$(st inkling2-rtx.service)" = active ] && [ ! -e "$T/run/armed" ]; ok $? "a controller that hangs or is killed: the deadman alone restores production"
# environment file: only FOXFIRE_* names, nothing evaluated
printf 'FOXFIRE_ENGINE_BIN=/e/bin/basalt\n# comment\n\nFOXFIRE_PACK=/p\n' > "$T/env1"
reset; rm -rf "$T/rw/r1"; CAMPAIGN_ENV_FILE=$T/env1 crun run "$M" 1
[ "$(rc)" = 0 ] && grep -q -- "--setenv=FOXFIRE_ENGINE_BIN=/e/bin/basalt" "$T/st/fl.args" && grep -q -- "--setenv=FOXFIRE_PACK=/p" "$T/st/fl.args"; ok $? "FOXFIRE_* from the environment file reach the unit"
printf 'PATH=/evil\n' > "$T/env2"; reset; rm -rf "$T/rw/r1"; CAMPAIGN_ENV_FILE=$T/env2 crun run "$M" 1
[ "$(rc)" != 0 ] && grep -q "only FOXFIRE_" "$T/out" && nostop; ok $? "an environment file with a non-FOXFIRE name is refused before anything is stopped"
printf 'FOXFIRE_X=$(touch %s/pwned)\n' "$T" > "$T/env3"; reset; rm -rf "$T/rw/r1"; CAMPAIGN_ENV_FILE=$T/env3 crun run "$M" 1; [ ! -e "$T/pwned" ]; ok $? "values in the environment file are never evaluated"
grep -qE "pkill|killall|record_authorization|Authorized_Action" "$CAMP"; [ $? -ne 0 ]; ok $? "the wrapper has no pkill and no authorization recording"
grep -qi omniroute "$CAMP"; [ $? -ne 0 ]; ok $? "the wrapper never mentions OmniRoute"
# ---- refuse-if-not-armed: the Campaign H window template runs `check-armed` before it execs the (stubbed) wrapper, with the REAL verifier helper and evidence module
REPO_REAL=$(cd "$HERE/../.." && pwd)
GT=$T/gate; mkdir -p "$GT/R/tools/deploy" "$GT/R/tools/wildfire"
cp "$REPO_REAL/tools/deploy/foxfire-restoration-verify.sh" "$GT/R/tools/deploy/"; cp "$REPO_REAL/tools/wildfire/window_evidence.py" "$GT/R/tools/wildfire/"
printf '#!/usr/bin/env bash\ntouch "%s/reached-wrapper"; echo "wrapper $*"\n' "$GT" > "$GT/R/tools/deploy/qwen4-campaign.sh"
sha() { python3 -c 'import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],"rb").read()).hexdigest())' "$1"; }
echo '{"windows":[{"index":1,"plans":["p"],"run_root":"/x"}],"plans":[{"experiment_id":"p","window":1,"plan_sha256":"ab"}]}' > "$GT/m.json"
printf 'taken_epoch=%s\nmain_pid=1\nexec_identity=d1d79869788401f4\n' "$(( $(date +%s) - 5 ))" > "$GT/snap"
gate_script() {   # the added block and the final exec of ch-window.sh, with its variables bound to the temp tree
  { printf 'set -euo pipefail\nON_FAIL="nothing was changed"\nW=1\nM=%s\nR=%s\nVERIFIER_SHA=%s\nEVIDENCE_SHA=%s\nARM_RECORD=%s\nexport FOXFIRE_PY=python3 POLL=1\n' \
      "$GT/m.json" "$GT/R" "$(sha "$GT/R/tools/deploy/foxfire-restoration-verify.sh")" "$(sha "$GT/R/tools/wildfire/window_evidence.py")" "$GT/arm.json"
    echo 'fail() { echo "ch: $*; $ON_FAIL"; exit 1; }'; echo 'h() { sha256sum "$1" | cut -c1-64; }'
    sed -n '/^# --- verifier arm gate begin/,/^exec bash tools\/deploy\/qwen4-campaign.sh/p' "$REPO_REAL/results/wildfire/campaign-h/stage/ch-window.sh"; } > "$GT/gate.sh"
}
mkdir -p "$GT/bin"; printf '#!/usr/bin/env bash\nexec shasum -a 256 "$@"\n' > "$GT/bin/sha256sum"; chmod +x "$GT/bin/sha256sum"; command -v sha256sum >/dev/null 2>&1 || PATH=$GT/bin:$PATH   # hosts without coreutils
gate_script; grep -q "check-armed" "$GT/gate.sh" && grep -q "^exec bash tools/deploy/qwen4-campaign.sh" "$GT/gate.sh"; ok $? "the window template carries the arm gate directly before its exec"
(cd "$GT" && bash gate.sh >"$GT/out" 2>&1); rc=$?
[ "$rc" = 1 ] && grep -q "independent verifier has not armed; nothing was changed" "$GT/out" && [ ! -e "$GT/reached-wrapper" ]; ok $? "no arm record: the window refuses (exit 1) before reaching qwen4-campaign.sh"
: > "$GT/launch.log"
(cd "$GT"; POLL=1 nohup bash "$GT/R/tools/deploy/foxfire-restoration-verify.sh" arm-loop "$GT/m.json" 1 "$GT/launch.log" "$GT/snap" "$(date +%s)" "$GT/arm.json" "$GT/verdict.json" >"$GT/loop.log" 2>&1 </dev/null & echo $! > "$GT/loop.pid")
for _ in $(seq 1 50); do [ -e "$GT/arm.json.ready" ] && break; sleep 0.1; done
LP=$(cat "$GT/loop.pid")
python3 "$GT/R/tools/wildfire/window_evidence.py" arm-record --out "$GT/arm.json" --pid "$LP" --pid-starttime "$(ps -o lstart= -p "$LP" | tr -s ' ' | sed 's/^ //;s/ $//')" --since "$(( $(date +%s) - 3 ))" --window 1 \
  --manifest "$GT/m.json" --snapshot "$GT/snap" --launch-log "$GT/launch.log" --verdict-out "$GT/verdict.json" >/dev/null
(cd "$GT" && bash gate.sh >"$GT/out" 2>&1); rc=$?
[ "$rc" = 0 ] && [ -e "$GT/reached-wrapper" ] && grep -q "wrapper run $GT/m.json 1 11200" "$GT/out"; ok $? "a valid arm record with a live verifier loop: the window reaches the (stubbed) wrapper exec unchanged"
rm -f "$GT/reached-wrapper"; kill "$LP" 2>/dev/null; sleep 2.2
(cd "$GT" && bash gate.sh >"$GT/out" 2>&1); rc=$?
[ "$rc" = 1 ] && grep -q "has not armed" "$GT/out" && [ ! -e "$GT/reached-wrapper" ]; ok $? "the verifier loop died after arming: the window refuses"
echo "# tampered" >> "$GT/R/tools/deploy/foxfire-restoration-verify.sh"
(cd "$GT" && bash gate.sh >"$GT/out" 2>&1); [ "$?" = 1 ] && grep -q "restoration verifier helper changed" "$GT/out" && [ ! -e "$GT/reached-wrapper" ]; ok $? "a verifier helper that differs from its bound hash is refused"
# --- MAX_WINDOW validation (qwen4-campaign-v2.sh, the successor launcher): the authorized ceiling is an explicit, validated argument; no environment override
CAMP2=$HERE/../../tools/deploy/qwen4-campaign-v2.sh
export FROZEN_WRAPPER=$CAMP
crun2() { env -u MAX_WINDOW bash "$CAMP2" "$@" >"$T/out" 2>&1; echo $? > "$T/rc"; }
cat > "$T/write_cap_manifest.py" <<'EOF'
import json, sys
f, total, cap = sys.argv[1:4]
json.dump({"host_frozen": True, "plans": [{"experiment_id": "wf-06", "plan_sha256": "ab" * 32, "window": 1}],
           "windows": [{"index": 1, "plans": ["wf-06"], "total_s": int(total), "cap_s": int(cap), "run_root": f + ".run"}]}, open(f, "w"))
EOF
write_cap_manifest() { python3 "$T/write_cap_manifest.py" "$@"; }
refused() { [ "$(rc)" != 0 ] && grep -q "$1" "$T/out" && nostop && [ ! -e "$T/run/armed" ] && [ ! -e "$T/st/campaign.calls" ]; }
MC=$T/manifest-cap.json
reset; rm -f "$T/st/campaign.calls"; write_cap_manifest "$MC" 10000 11200
crun2 run "$MC" 1 11200; refused "max-window N is required"; ok $? "v2: a launch without an explicit --max-window is refused before anything is stopped"
reset; rm -f "$T/st/campaign.calls"; crun2 run "$MC" 1 11200 --max-window 11k; refused "must be an integer"; ok $? "v2: a non-integer --max-window is refused before anything is stopped"
reset; rm -f "$T/st/campaign.calls"; crun2 run "$MC" 1 11200 --max-window 20000; refused "hard ceiling"; ok $? "v2: a --max-window above the hard ceiling is refused"
reset; rm -f "$T/st/campaign.calls"; crun2 run "$MC" 1 11200 --max-window 9000; refused "outside 300..9000"; ok $? "v2: a window longer than --max-window is refused"
reset; rm -f "$T/st/campaign.calls"; crun2 run "$MC" 1 11200 --max-window 14400; refused "not the manifest's authorized cap_s 11200"; ok $? "v2: --max-window differing from the manifest's authorized cap_s is refused"
reset; rm -f "$T/st/campaign.calls"; env MAX_WINDOW=14400 bash "$CAMP2" run "$MC" 1 11200 --max-window 11200 >"$T/out" 2>&1; echo $? > "$T/rc"
refused "ambient MAX_WINDOW=14400 disagrees"; ok $? "v2: an ambient MAX_WINDOW that disagrees is refused (the environment is not an override)"
reset; rm -f "$T/st/campaign.calls"; crun2 run "$MC" 1 11200 --max-window 11200 --bogus; refused "unknown argument"; ok $? "v2: unknown arguments are refused"
# the Campaign H defect, reproduced against the frozen wrapper: an 11,200 s window without MAX_WINDOW is refused by qwen4-window.sh (after the precheck, before the stop)
reset; rm -rf "$T/rw/r1" "$MC.run"; rm -f "$T/st/campaign.calls"; env -u MAX_WINDOW bash "$CAMP" run "$MC" 1 11200 >"$T/out" 2>&1; echo $? > "$T/rc"
[ "$(rc)" != 0 ] && grep -q "window_seconds must be 300..7200" "$T/out" && nostop; ok $? "frozen wrapper without MAX_WINDOW: an 11,200 s window is refused at 300..7200 and nothing is stopped (the Campaign H defect)"
# the successor: explicit and validated, then the frozen wrapper and window script run unchanged
reset; rm -rf "$T/rw/r1" "$MC.run"; rm -f "$T/st/campaign.calls"; crun2 run "$MC" 1 11200 --max-window 11200
[ "$(rc)" = 0 ] && [ "$(st inkling2-rtx.service)" = inactive ] && [ "$(st foxfire-fl.service)" = active ] && grep -q "^window_s=11200$" "$T/run/armed"
ok $? "v2: explicit --max-window 11200 matching cap_s: the 11,200 s window opens, production stops, the controller launches, with no environment override"
grep -q "^validate --manifest $MC --window 1" "$T/st/campaign.calls"; ok $? "v2: the frozen wrapper's precheck still runs (watcher, deadman and verifier path untouched)"
echo "passed $pass, failed $fail"; [ "$fail" = 0 ]
