#!/usr/bin/env bash
# FOXFIRE FLIGHTCHECK (successor of the WILDFIRE II stage script): records ONE single-use authorization for the one frozen plan of ONE window (`fc-authorize.sh <group> <window> "<owner name>" "<note>"`), scoped to
# (gpu:<id>, <id>, host plan_sha256) from the hash-verified host manifest. Every plan is independently authorizable. Refuses unless the manifest, repository archive and tree, controller,
# wrappers, engine binaries, pack sizes and nvidia-smi are the identities below and the independent restoration verifier has armed for that window. Touches nothing but the ledger,
# through the append-only ledger API, and only when the owner runs it.
# D1-A is authorized here like any plan so it can ride in the same batch; its conditional gate (actual Plan C v2 PROCEED + BF16 numerical qualification) is enforced by fc-window.sh before anything is stopped, and again by the plan's first step.
set -euo pipefail
ON_FAIL="nothing recorded"
fail() { echo "fc: $*; $ON_FAIL"; exit 1; }
G=${1:?usage: fc-authorize.sh <group> <window> "<owner name>" "<note>"}; W=${2:?window}; name=${3:?owner name}; note=${4:?note}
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
VERIFIER_SHA=@VERIFIER_SHA@
EVIDENCE_SHA=@EVIDENCE_SHA@
ARM_RECORD=/var/lib/foxfire/stage/fc-$G-arm-record-w${W}.json
CONTROLLER_SHA=d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5
WRAPPER_SHA=df6313e7f012c224ab421518cdb28b528bdefd38a64ab8d5e1f073a2a89cb791
SMI=/nix/store/iwdk4445cxvbvdjpdj8chlvqf7pb7r5q-nvidia-x11-620.85.02-bin/bin/nvidia-smi
SMI_SHA=256b75084376da03b7b215cb945a034d70cbe614659ad3b9d36c795de80ab227
PACK_R0=/var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt; PACK_R0_BYTES=44442523556
PACK_R0D=/var/lib/foxfire/packs/qwen4-radixark-nvfp4-text-dflash2.basalt; PACK_R0D_BYTES=45241546237
ENG_A=/nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2; ENG_A_SHA=2a4a5a79920ab250a1896b358d7673bc927714f86364044af5f1db070e2a8c7a
ENG_UP=/nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2; ENG_UP_SHA=91d60ed11deef05c25f1241d3b792dcdbb13ec00155fab7f1769d5dda8e4f90b
ENG_UP135=/nix/store/75np072xir82yxc096nkr86yiqi6wpa4-basalt-qwen4-upstream-assimilation-cuda135-0.6.2; ENG_UP135_SHA=e631ccfc2bc4c582756eba25134b059956dcdbfc5cf1c6838f3dd4159c470e79
ENG_UPGL=/nix/store/zaykqkfp31vh6q4hk0mi6fgpqh9clfhq-basalt-qwen4-upstream-gridlock-0.6.2; ENG_UPGL_SHA=19c488ac6c256df2ba7d90928ef08af8b99bda0ca2493bc46aec4965f56d43ca
ENG_UPW2=/nix/store/6b5g6im8xwdcahpg874rd6kf04dgd11a-basalt-qwen4-upstream-wildfire2-0.6.2; ENG_UPW2_SHA=910e21da34e47a53aff17fce8e937176b95bbb1cb430596bbae41c147fd7955b
h() { sha256sum "$1" | cut -c1-64; }
case "$MANIFEST_SHA$ARCHIVE_SHA$TREE_SHA$VERIFIER_SHA$EVIDENCE_SHA" in *@*) fail "stage script identities are not bound (replace the @...@ placeholders after the host freeze)";; esac
[ "$(h $M)" = $MANIFEST_SHA ] || fail "host manifest $M changed"
[ "$(cat $R/.foxfire-archive-sha256)" = $ARCHIVE_SHA ] || fail "repository is not archive $ARCHIVE_SHA"
[ "$(cd $R && find . -type f ! -path ./docs/QUANTIZATION_EXECUTION_LEDGER.md ! -name .foxfire-archive-sha256 -print0 | LC_ALL=C sort -z | xargs -0 sha256sum | sha256sum | cut -c1-64)" = $TREE_SHA ] || fail "repository tree differs from archive $ARCHIVE_SHA"
[ "$(h $R/tools/wildfire/campaign.py)" = $CONTROLLER_SHA ] || fail "controller changed"
[ "$(h $R/tools/deploy/qwen4-campaign.sh)" = $WRAPPER_SHA ] || fail "campaign wrapper changed"
for e in A UP UP135 UPGL UPW2; do eval "p=\$ENG_$e; s=\$ENG_${e}_SHA"; [ "$(h $p/bin/basalt)" = "$s" ] || fail "engine $e binary is not $s"; done
[ "$(stat -c %s $PACK_R0)" = $PACK_R0_BYTES ] || fail "R0 pack size changed"
[ "$(stat -c %s $PACK_R0D)" = $PACK_R0D_BYTES ] || fail "R0D pack size changed"
for g in current booted; do [ "$(readlink -f /run/$g-system/sw/bin/nvidia-smi)" = $SMI ] || fail "$g-system nvidia-smi is not $SMI"; done
[ "$(h $SMI)" = $SMI_SHA ] || fail "nvidia-smi binary changed"
ID="group=$G window=$W manifest=$MANIFEST_SHA archive=$ARCHIVE_SHA controller=$CONTROLLER_SHA packs=6dd4272a/7782d445 engines=2a4a5a79/91d60ed1/e631ccfc/19c488ac/910e21da"
# --- verifier arm gate begin: no authorization is recorded unless its independent restoration verifier armed first (before anything is stopped)
[ "$(h $R/tools/deploy/foxfire-restoration-verify.sh)" = $VERIFIER_SHA ] || fail "restoration verifier helper changed"
[ "$(h $R/tools/wildfire/window_evidence.py)" = $EVIDENCE_SHA ] || fail "window evidence module changed"
EVIDENCE_PY=$R/tools/wildfire/window_evidence.py bash $R/tools/deploy/foxfire-restoration-verify.sh check-armed "$ARM_RECORD" "$M" "$W" || fail "independent verifier has not armed"
# --- verifier arm gate end
cd $R
exec runuser -u vllm -- env -i PATH=/run/current-system/sw/bin PYTHONDONTWRITEBYTECODE=1 /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 -c '
import json, sys; sys.path.insert(0, "tools"); import foxfire_env; from foxfire_quantize import ledger
m = json.load(open(sys.argv[4]))
ps = [p for p in m["plans"] if p["window"] == int(sys.argv[3])]
assert len(ps) == 1, "one plan per WILDFIRE II window"
for p in ps:
    e = ledger.record_authorization(p["authorization_step"], sys.argv[1], note=sys.argv[2], experiment_id=p["experiment_id"], plan_sha256=p["plan_sha256"])
    print("recorded", e["auth_id"], p["experiment_id"], e["plan_sha256"])' "$name" "$note; $ID" "$W" "$M"
