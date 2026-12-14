#!/usr/bin/env bash
# FOXFIRE FLIGHTCHECK (successor of the WILDFIRE II stage script): ONE maintenance window per call, `fc-window.sh <group> <window>` (groups a3, c, ea, b1, d1a; each window holds exactly one frozen plan). Successor of ch-window-v2.sh:
# the same identity checks and verifier arm gate, then the v2 launcher with an EXPLICIT --max-window equal to the window's cap_s in the hash-verified host manifest, validated
# 300 <= cap_s <= 7200 (MAX_WINDOW) here, before anything is stopped. No MAX_WINDOW environment value is used or accepted. tools/deploy/qwen4-window.sh, qwen4-campaign.sh and
# tools/wildfire/campaign.py are not edited. Records no authorization; never edits the ledger.
set -euo pipefail
ON_FAIL="nothing was changed"
fail() { echo "cx: $*; $ON_FAIL"; exit 1; }
G=${1:?usage: bo-window.sh <group bo> <window>}; W=${2:?window}
case "$G" in
  cx) MANIFEST_SHA=f8f7bb01c43a04fe50323cf01da109145704d8759851b8b2a4a470bab8c25666; NW=1;;
  *) fail "unknown group '$G'";;
esac
case "$W" in ''|*[!0-9]*) fail "window must be an integer";; esac
[ "$W" -ge 1 ] && [ "$W" -le "$NW" ] || fail "group $G has windows 1..$NW"
M=/var/lib/foxfire/phoenix/cuda135-v1/cx-host-frozen-plans.json
R=/var/lib/foxfire/phoenix/cuda135-v1/tree
LEDGER=/var/lib/foxfire/repo/docs/QUANTIZATION_EXECUTION_LEDGER.md   # authoritative ledger (vllm:vllm 0640); the PHOENIX tree's own copy is never used
ARCHIVE_SHA=3d5d86cefb03a9071bf258f47cdb745ec22e8848091e2c6c4ddf05f9d9756d30
TREE_SHA=32eb671a559b7217b4c923661d4c59829cdb77c8761e48cd5623f26232d307e5
VERIFIER_SHA=c9f9531b123a4b5f3c26396fd88f113e1212f2d9f16ac679e2029d972a22e1d9      # tools/deploy/foxfire-restoration-verify.sh
EVIDENCE_SHA=374c02272aed9e6eb0add75c519b99534574ad157f23c6e3436b495c095602a9      # tools/wildfire/window_evidence.py
WRAPPER_V2_SHA=9c364779e9edf7257b9cb24aeaf3c5d757001f261d68436aaf6e22d6161622fa  # tools/deploy/qwen4-campaign-v2.sh
GATES_SHA=660134ec125469e6b4f17c1e1493f2d213409169630adeeee22be802b0f2c37b          # tools/wildfire/wildfire2_gates.py (D1-A conditional gate)
PROCS_SHA=ec8197085fec4abc9cb689e4af90f7c7cdc59a292c0381ff0fec89fea97476e2            # tools/deploy/foxfire_experimental_procs.py (used by the verifier)
ARM_RECORD=/var/lib/foxfire/stage/cx-$G-arm-record-w${W}.json   # written by `foxfire-restoration-verify.sh arm`, never by this script
CONTROLLER_SHA=d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5
WRAPPER_SHA=df6313e7f012c224ab421518cdb28b528bdefd38a64ab8d5e1f073a2a89cb791   # the frozen wrapper, executed by the v2 launcher
WINDOW_SH_SHA=9fc19509043d3d7580607b664e5d799ee157971573800395f0d0b3626cba970d
HARD_MAX_WINDOW=7200             # tools/wildfire/partition.py MAX_WINDOW_S: every WILDFIRE II window fits under it
SMI=/nix/store/iwdk4445cxvbvdjpdj8chlvqf7pb7r5q-nvidia-x11-620.85.02-bin/bin/nvidia-smi
SMI_SHA=256b75084376da03b7b215cb945a034d70cbe614659ad3b9d36c795de80ab227
PACK_R0=/var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt; PACK_R0_SHA_PREFIX=6dd4272a; PACK_R0_BYTES=44442523556
PACK_R0D=/var/lib/foxfire/packs/qwen4-radixark-nvfp4-text-dflash2.basalt; PACK_R0D_SHA_PREFIX=7782d445; PACK_R0D_BYTES=45241546237
ENG_U7=/nix/store/fhkrmwkxf1kj0zshy147xvfixynvvmg5-basalt-qwen4-up07-r0d-0.7.0; ENG_U7_SHA=8ca943963fa98714222b98fc0c8e514b99b30cb58d94ea4b788dc21846991297   # UP07-R0D (upstream a8c99e07 + series.up07-r0d), B6 rebuild
ENG_C5=/nix/store/srg316fy5xkj8ydvpnqjmya4hhjmi14y-basalt-qwen4-up07-r0d-cuda135-0.7.0; ENG_C5_SHA=efc2e9a2461cf67a6178f825f1c892fdff8bdb7b665aa52c706eda27851bccd0
h() { sha256sum "$1" | cut -c1-64; }
case "$MANIFEST_SHA$ARCHIVE_SHA$TREE_SHA$VERIFIER_SHA$EVIDENCE_SHA$WRAPPER_V2_SHA$PROCS_SHA$GATES_SHA" in *@*) fail "stage script identities are not bound (replace the @...@ placeholders after the host freeze)";; esac
[ "$(h $M)" = $MANIFEST_SHA ] || fail "host manifest $M changed"
[ "$(cat $R/.foxfire-archive-sha256)" = $ARCHIVE_SHA ] || fail "repository is not archive $ARCHIVE_SHA"
[ "$(cd $R && find . -type f ! -path "*/__pycache__/*" ! -path ./docs/QUANTIZATION_EXECUTION_LEDGER.md ! -name .foxfire-archive-sha256 -print0 | LC_ALL=C sort -z | xargs -0 sha256sum | sha256sum | cut -c1-64)" = $TREE_SHA ] || fail "repository tree differs from archive $ARCHIVE_SHA"
[ "$(h $R/tools/wildfire/campaign.py)" = $CONTROLLER_SHA ] || fail "controller changed"
[ "$(h $R/tools/deploy/qwen4-campaign.sh)" = $WRAPPER_SHA ] || fail "campaign wrapper changed"
[ "$(h $R/tools/deploy/qwen4-campaign-v2.sh)" = $WRAPPER_V2_SHA ] || fail "campaign v2 launcher changed"
[ "$(h $R/tools/deploy/foxfire_experimental_procs.py)" = $PROCS_SHA ] || fail "experimental-process scanner changed"
[ "$(h $R/tools/deploy/qwen4-window.sh)" = $WINDOW_SH_SHA ] || fail "window script source changed"
for e in U7 C5; do eval "p=\$ENG_$e; s=\$ENG_${e}_SHA"; [ "$(h $p/bin/basalt)" = "$s" ] || fail "engine $e binary is not $s"; done
[ "$(stat -c %s $PACK_R0)" = $PACK_R0_BYTES ] || fail "R0 pack size changed"
[ "$(stat -c %s $PACK_R0D)" = $PACK_R0D_BYTES ] || fail "R0D pack size changed"
for g in current booted; do [ "$(readlink -f /run/$g-system/sw/bin/nvidia-smi)" = $SMI ] || fail "$g-system nvidia-smi is not $SMI"; done
[ "$(h $SMI)" = $SMI_SHA ] || fail "nvidia-smi binary changed"
grep -q " 620.85.02 " /proc/driver/nvidia/version || fail "loaded driver is not 620.85.02"
for v in FOXFIRE_ENGINE_BIN_C5 FOXFIRE_BREAKOUT_W1_ROOT FOXFIRE_ENGINE_BIN_U7 FOXFIRE_ENGINE_ROOT_U7 FOXFIRE_CLOSURE_MANIFEST_U7 FOXFIRE_PACK FOXFIRE_PACK_DFLASH2 FOXFIRE_REPO_ROOT; do grep -q "^$v=" /var/lib/foxfire/phoenix/cuda135-v1/cx-campaign.env || fail "cx-campaign.env lacks $v"; done
export WINDOW_SH=/nix/store/wgjhrs59vrmba78mp0xd56j7m64qq2v2-qwen4-window/bin/qwen4-window
export CAMPAIGN_ENV_FILE=/var/lib/foxfire/phoenix/cuda135-v1/cx-campaign.env REPO_ROOT=$R LEDGER
export FOXFIRE_PY=/nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 PYTHONDONTWRITEBYTECODE=1
export FL_SANDBOX=1
CAP=$("$FOXFIRE_PY" - "$M" "$W" <<'PY'
import json, sys
m = json.load(open(sys.argv[1])); w = next((x for x in m["windows"] if x["index"] == int(sys.argv[2])), None)
print("" if w is None or len(w["plans"]) != 1 else w["cap_s"])
PY
) || fail "cannot read the window of $M"
case "$CAP" in ''|*[!0-9]*) fail "window $W of $M has no single-plan integer cap_s";; esac
[ "$CAP" -ge 300 ] && [ "$CAP" -le "$HARD_MAX_WINDOW" ] || fail "cap_s $CAP is outside 300..$HARD_MAX_WINDOW (MAX_WINDOW)"
FOXFIRE_PY_GATE=/nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3
# --- D1-A conditional gate begin: held plan. Nothing is recorded and nothing is stopped unless the actual Plan C v2 PROCEED verdict and the BF16 numerical qualification exist
if [ "$G" = d1a ]; then
  [ "$(h $R/tools/wildfire/wildfire2_gates.py)" = $GATES_SHA ] || fail "wildfire2_gates.py changed"
  env PYTHONDONTWRITEBYTECODE=1 "$FOXFIRE_PY_GATE" $R/tools/wildfire/wildfire2_gates.py precondition --c-verdict /var/lib/foxfire/stage/wf2c-v2-verdict.json --numerical $R/results/wildfire/wildfire2/numerical-bf16.json --weights bf16 --c-plan wf2-c-proposal-reconcile-v2 || fail "D1-A is held: it needs the actual Plan C v2 PROCEED verdict (/var/lib/foxfire/stage/wf2c-v2-verdict.json) and the BF16 numerical qualification"
fi
# --- D1-A conditional gate end
# --- verifier arm gate begin: the window refuses to start unless its independent restoration verifier armed first (before anything is stopped)
[ "$(h $R/tools/deploy/foxfire-restoration-verify.sh)" = $VERIFIER_SHA ] || fail "restoration verifier helper changed"
[ "$(h $R/tools/wildfire/window_evidence.py)" = $EVIDENCE_SHA ] || fail "window evidence module changed"
EVIDENCE_PY=$R/tools/wildfire/window_evidence.py bash $R/tools/deploy/foxfire-restoration-verify.sh check-armed "$ARM_RECORD" "$M" "$W" || fail "independent verifier has not armed"
# --- verifier arm gate end
cd $R
unset MAX_WINDOW   # never inherited: the v2 launcher takes the authorized ceiling only from its explicit argument
exec bash tools/deploy/qwen4-campaign-v2.sh run "$M" "$W" "$CAP" --max-window "$CAP"
