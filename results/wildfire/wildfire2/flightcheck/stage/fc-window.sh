#!/usr/bin/env bash
# FOXFIRE FLIGHTCHECK (successor of the WILDFIRE II stage script): ONE maintenance window per call, `fc-window.sh <group> <window>` (groups a3, c, ea, b1, d1a; each window holds exactly one frozen plan). Successor of ch-window-v2.sh:
# the same identity checks and verifier arm gate, then the v2 launcher with an EXPLICIT --max-window equal to the window's cap_s in the hash-verified host manifest, validated
# 300 <= cap_s <= 7200 (MAX_WINDOW) here, before anything is stopped. No MAX_WINDOW environment value is used or accepted. tools/deploy/qwen4-window.sh, qwen4-campaign.sh and
# tools/wildfire/campaign.py are not edited. Records no authorization; never edits the ledger.
set -euo pipefail
ON_FAIL="nothing was changed"
fail() { echo "fc: $*; $ON_FAIL"; exit 1; }
G=${1:?usage: fc-window.sh <group a3|c|ea|b1|d1a> <window>}; W=${2:?window}
case "$G" in
  a3) MANIFEST_SHA=@MANIFEST_SHA_A3@; NW=1;;
  c) MANIFEST_SHA=@MANIFEST_SHA_C@; NW=1;;
  ea) MANIFEST_SHA=@MANIFEST_SHA_EA@; NW=1;;
  b1) MANIFEST_SHA=@MANIFEST_SHA_B1@; NW=1;;
  d1a) MANIFEST_SHA=@MANIFEST_SHA_D1A@; NW=1;;
  *) fail "unknown group '$G'";;
esac
case "$W" in ''|*[!0-9]*) fail "window must be an integer";; esac
[ "$W" -ge 1 ] && [ "$W" -le "$NW" ] || fail "group $G has windows 1..$NW"
M=/var/lib/foxfire/stage/fc-$G-host-frozen-plans.json
R=/var/lib/foxfire/repo
ARCHIVE_SHA=@ARCHIVE_SHA@
TREE_SHA=@TREE_SHA@
VERIFIER_SHA=@VERIFIER_SHA@      # tools/deploy/foxfire-restoration-verify.sh
EVIDENCE_SHA=@EVIDENCE_SHA@      # tools/wildfire/window_evidence.py
WRAPPER_V2_SHA=@WRAPPER_V2_SHA@  # tools/deploy/qwen4-campaign-v2.sh
GATES_SHA=@GATES_SHA@          # tools/wildfire/wildfire2_gates.py (D1-A conditional gate)
PROCS_SHA=@PROCS_SHA@            # tools/deploy/foxfire_experimental_procs.py (used by the verifier)
ARM_RECORD=/var/lib/foxfire/stage/fc-$G-arm-record-w${W}.json   # written by `foxfire-restoration-verify.sh arm`, never by this script
CONTROLLER_SHA=d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5
WRAPPER_SHA=df6313e7f012c224ab421518cdb28b528bdefd38a64ab8d5e1f073a2a89cb791   # the frozen wrapper, executed by the v2 launcher
WINDOW_SH_SHA=9fc19509043d3d7580607b664e5d799ee157971573800395f0d0b3626cba970d
HARD_MAX_WINDOW=7200             # tools/wildfire/partition.py MAX_WINDOW_S: every WILDFIRE II window fits under it
SMI=/nix/store/iwdk4445cxvbvdjpdj8chlvqf7pb7r5q-nvidia-x11-620.85.02-bin/bin/nvidia-smi
SMI_SHA=256b75084376da03b7b215cb945a034d70cbe614659ad3b9d36c795de80ab227
PACK_R0=/var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt; PACK_R0_SHA_PREFIX=6dd4272a; PACK_R0_BYTES=44442523556
PACK_R0D=/var/lib/foxfire/packs/qwen4-radixark-nvfp4-text-dflash2.basalt; PACK_R0D_SHA_PREFIX=7782d445; PACK_R0D_BYTES=45241546237
ENG_A=/nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2; ENG_A_SHA=2a4a5a79920ab250a1896b358d7673bc927714f86364044af5f1db070e2a8c7a
ENG_UP=/nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2; ENG_UP_SHA=91d60ed11deef05c25f1241d3b792dcdbb13ec00155fab7f1769d5dda8e4f90b
ENG_UP135=/nix/store/75np072xir82yxc096nkr86yiqi6wpa4-basalt-qwen4-upstream-assimilation-cuda135-0.6.2; ENG_UP135_SHA=e631ccfc2bc4c582756eba25134b059956dcdbfc5cf1c6838f3dd4159c470e79
ENG_UPGL=/nix/store/zaykqkfp31vh6q4hk0mi6fgpqh9clfhq-basalt-qwen4-upstream-gridlock-0.6.2; ENG_UPGL_SHA=19c488ac6c256df2ba7d90928ef08af8b99bda0ca2493bc46aec4965f56d43ca
ENG_UPW2=/nix/store/6b5g6im8xwdcahpg874rd6kf04dgd11a-basalt-qwen4-upstream-wildfire2-0.6.2; ENG_UPW2_SHA=910e21da34e47a53aff17fce8e937176b95bbb1cb430596bbae41c147fd7955b   # NEW: UPGL + patch 0019 (log-only proposal identities)
h() { sha256sum "$1" | cut -c1-64; }
case "$MANIFEST_SHA$ARCHIVE_SHA$TREE_SHA$VERIFIER_SHA$EVIDENCE_SHA$WRAPPER_V2_SHA$PROCS_SHA$GATES_SHA" in *@*) fail "stage script identities are not bound (replace the @...@ placeholders after the host freeze)";; esac
[ "$(h $M)" = $MANIFEST_SHA ] || fail "host manifest $M changed"
[ "$(cat $R/.foxfire-archive-sha256)" = $ARCHIVE_SHA ] || fail "repository is not archive $ARCHIVE_SHA"
[ "$(cd $R && find . -type f ! -path ./docs/QUANTIZATION_EXECUTION_LEDGER.md ! -name .foxfire-archive-sha256 -print0 | LC_ALL=C sort -z | xargs -0 sha256sum | sha256sum | cut -c1-64)" = $TREE_SHA ] || fail "repository tree differs from archive $ARCHIVE_SHA"
[ "$(h $R/tools/wildfire/campaign.py)" = $CONTROLLER_SHA ] || fail "controller changed"
[ "$(h $R/tools/deploy/qwen4-campaign.sh)" = $WRAPPER_SHA ] || fail "campaign wrapper changed"
[ "$(h $R/tools/deploy/qwen4-campaign-v2.sh)" = $WRAPPER_V2_SHA ] || fail "campaign v2 launcher changed"
[ "$(h $R/tools/deploy/foxfire_experimental_procs.py)" = $PROCS_SHA ] || fail "experimental-process scanner changed"
[ "$(h $R/tools/deploy/qwen4-window.sh)" = $WINDOW_SH_SHA ] || fail "window script source changed"
for e in A UP UP135 UPGL UPW2; do eval "p=\$ENG_$e; s=\$ENG_${e}_SHA"; [ "$(h $p/bin/basalt)" = "$s" ] || fail "engine $e binary is not $s"; done
[ "$(stat -c %s $PACK_R0)" = $PACK_R0_BYTES ] || fail "R0 pack size changed"
[ "$(stat -c %s $PACK_R0D)" = $PACK_R0D_BYTES ] || fail "R0D pack size changed"
for g in current booted; do [ "$(readlink -f /run/$g-system/sw/bin/nvidia-smi)" = $SMI ] || fail "$g-system nvidia-smi is not $SMI"; done
[ "$(h $SMI)" = $SMI_SHA ] || fail "nvidia-smi binary changed"
grep -q " 620.85.02 " /proc/driver/nvidia/version || fail "loaded driver is not 620.85.02"
for v in FOXFIRE_ENGINE_BIN_UP FOXFIRE_ENGINE_BIN_UP135 FOXFIRE_ENGINE_BIN_UPGL FOXFIRE_ENGINE_BIN_UPW2 FOXFIRE_ENGINE_ROOT_UPW2 FOXFIRE_CLOSURE_MANIFEST_UPW2 FOXFIRE_PACK_DFLASH2; do grep -q "^$v=" /var/lib/foxfire/stage/campaign.env || fail "campaign.env lacks $v"; done
export WINDOW_SH=/nix/store/wgjhrs59vrmba78mp0xd56j7m64qq2v2-qwen4-window/bin/qwen4-window
export CAMPAIGN_ENV_FILE=/var/lib/foxfire/stage/campaign.env REPO_ROOT=$R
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
