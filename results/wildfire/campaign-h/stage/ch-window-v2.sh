#!/usr/bin/env bash
# SUCCESSOR of ch-window.sh (docs/WILDFIRE2_RESTORATION_VERIFIER_AND_WINDOW.md): the authorized MAX_WINDOW (11,200 s) is an explicit argument of qwen4-campaign-v2.sh, validated before anything is stopped; no MAX_WINDOW environment override is used or accepted. Everything else is ch-window.sh.
# FOXFIRE Campaign H: ONE maintenance window per run, `ch-window.sh <N>`, the one window of Campaign H, with the absolute deadline T0 + 11,200 s (owner decision: one continuous window; the cap is derived in the manifest). Stops inkling2-rtx once, runs that window's frozen plans
# in manifest order through the controller (full-budget admission, 210 s restoration reserve), restores and verifies production on any end. Refuses before anything is stopped unless
# every identity below matches. No plan profiles with Nsight Compute, so the unit keeps its normal user. tools/deploy/qwen4-window.sh, qwen4-campaign.sh and tools/wildfire/campaign.py are not edited.
# Added over cg-window.sh (and nothing else but names and identity placeholders): the independent verifier must have ARMED before this script stops anything (refuse-if-not-armed).
set -euo pipefail
ON_FAIL="nothing was changed"
W=${1:?usage: ch-window.sh <window 1>}
case "$W" in 1) ;; *) echo "ch: window must be 1 (Campaign H has one window)"; exit 1;; esac
M=/var/lib/foxfire/stage/ch-host-frozen-plans.json
R=/var/lib/foxfire/repo
MANIFEST_SHA=@HOST_MANIFEST_SHA@
ARCHIVE_SHA=@ARCHIVE_SHA@
TREE_SHA=@TREE_SHA@
VERIFIER_SHA=@VERIFIER_SHA@      # tools/deploy/foxfire-restoration-verify.sh (arming lifecycle v2), bound like the controller
EVIDENCE_SHA=@EVIDENCE_SHA@      # tools/wildfire/window_evidence.py
ARM_RECORD=/var/lib/foxfire/stage/ch-arm-record-w${W}.json   # written by `foxfire-restoration-verify.sh arm`, never by this script
CONTROLLER_SHA=d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5
WRAPPER_SHA=df6313e7f012c224ab421518cdb28b528bdefd38a64ab8d5e1f073a2a89cb791   # the frozen wrapper, still executed by the v2 launcher
WRAPPER_V2_SHA=@WRAPPER_V2_SHA@   # tools/deploy/qwen4-campaign-v2.sh
PROCS_SHA=@PROCS_SHA@   # tools/deploy/foxfire_experimental_procs.py (used by the verifier)
WINDOW_SH_SHA=9fc19509043d3d7580607b664e5d799ee157971573800395f0d0b3626cba970d
SMI=/nix/store/iwdk4445cxvbvdjpdj8chlvqf7pb7r5q-nvidia-x11-620.85.02-bin/bin/nvidia-smi
SMI_SHA=256b75084376da03b7b215cb945a034d70cbe614659ad3b9d36c795de80ab227
PACK_R0=/var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt; PACK_R0_SHA_PREFIX=6dd4272a; PACK_R0_BYTES=44442523556
PACK_R0D=/var/lib/foxfire/packs/qwen4-radixark-nvfp4-text-dflash2.basalt; PACK_R0D_SHA_PREFIX=7782d445; PACK_R0D_BYTES=45241546237
ENG_A=/nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2; ENG_A_SHA=2a4a5a79920ab250a1896b358d7673bc927714f86364044af5f1db070e2a8c7a        # control, CUDA 13.3
ENG_UP=/nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2; ENG_UP_SHA=91d60ed11deef05c25f1241d3b792dcdbb13ec00155fab7f1769d5dda8e4f90b        # upstream assimilation (bd262913 + 0004), CUDA 13.3
ENG_UPDF=/nix/store/n16jakycdq8khp5x42zw68j25r4cql7c-basalt-qwen4-upstream-dflash2-0.6.2; ENG_UPDF_SHA=1aa0d213d6e15c1901b73439494f069c26e66f3939c513f4fd08a52c0a6c4aa5        # UP + patches 0012-0014 (DFlash2 loaded-representation line and self-check, proposal log, feature dump; log-only or env-gated)
ENG_UPDIAG=/nix/store/ysbdnjbczs17ym7d8ndfp4hv73dcn07f-basalt-qwen4-upstream-diag-0.6.2; ENG_UPDIAG_SHA=3c730a72e780b01ea154b8f99180c57fee0c3dfedb6b7b1cc68a83abb3c59230        # UP + patch 0011 (opt-in fused-hc / mid-chain disable switch)
ENG_UPGL=/nix/store/zaykqkfp31vh6q4hk0mi6fgpqh9clfhq-basalt-qwen4-upstream-gridlock-0.6.2; ENG_UPGL_SHA=19c488ac6c256df2ba7d90928ef08af8b99bda0ca2493bc46aec4965f56d43ca        # UPDF + patches 0015-0018 (scheduler events, DFlash 2 reasons and batch-round proposal log, expert counters, dump status; env-gated, unset = UPDF)
fail() { echo "ch: $*; $ON_FAIL"; exit 1; }
h() { sha256sum "$1" | cut -c1-64; }
case "$MANIFEST_SHA$ARCHIVE_SHA$TREE_SHA$VERIFIER_SHA$EVIDENCE_SHA$WRAPPER_V2_SHA$PROCS_SHA" in *@*) fail "stage script identities are not bound (replace the @...@ placeholders after the host freeze; docs/FOXFIRE_OWNER_AUTHORIZATION_REQUEST.md)";; esac
[ "$(h $M)" = $MANIFEST_SHA ] || fail "host manifest changed"
[ "$(cat $R/.foxfire-archive-sha256)" = $ARCHIVE_SHA ] || fail "repository is not archive $ARCHIVE_SHA"
[ "$(cd $R && find . -type f ! -path ./docs/QUANTIZATION_EXECUTION_LEDGER.md ! -name .foxfire-archive-sha256 -print0 | LC_ALL=C sort -z | xargs -0 sha256sum | sha256sum | cut -c1-64)" = $TREE_SHA ] || fail "repository tree differs from archive $ARCHIVE_SHA"
[ "$(h $R/tools/wildfire/campaign.py)" = $CONTROLLER_SHA ] || fail "controller changed"
[ "$(h $R/tools/deploy/qwen4-campaign.sh)" = $WRAPPER_SHA ] || fail "campaign wrapper changed"
[ "$(h $R/tools/deploy/qwen4-campaign-v2.sh)" = $WRAPPER_V2_SHA ] || fail "campaign v2 launcher changed"
[ "$(h $R/tools/deploy/foxfire_experimental_procs.py)" = $PROCS_SHA ] || fail "experimental-process scanner changed"
[ "$(h $R/tools/deploy/qwen4-window.sh)" = $WINDOW_SH_SHA ] || fail "window script source changed"
for e in A UP UPDF UPDIAG UPGL; do eval "p=\$ENG_$e; s=\$ENG_${e}_SHA"; [ "$(h $p/bin/basalt)" = "$s" ] || fail "engine $e binary is not $s"; done
[ "$(stat -c %s $PACK_R0)" = $PACK_R0_BYTES ] || fail "R0 pack size changed"
[ "$(stat -c %s $PACK_R0D)" = $PACK_R0D_BYTES ] || fail "R0D pack size changed (copy it to the host and hash-verify it first: sha256sum must start with $PACK_R0D_SHA_PREFIX)"
for g in current booted; do [ "$(readlink -f /run/$g-system/sw/bin/nvidia-smi)" = $SMI ] || fail "$g-system nvidia-smi is not $SMI"; done
[ "$(h $SMI)" = $SMI_SHA ] || fail "nvidia-smi binary changed"
grep -q " 620.85.02 " /proc/driver/nvidia/version || fail "loaded driver is not 620.85.02"
ID="manifest=$MANIFEST_SHA archive=$ARCHIVE_SHA controller=$CONTROLLER_SHA packs=$PACK_R0_SHA_PREFIX/$PACK_R0D_SHA_PREFIX engines=2a4a5a79/91d60ed1/1aa0d213/3c730a72/19c488ac"
for v in FOXFIRE_ENGINE_BIN_UP FOXFIRE_ENGINE_BIN_UPDF FOXFIRE_ENGINE_BIN_UPDIAG FOXFIRE_ENGINE_BIN_UPGL FOXFIRE_ENGINE_ROOT_UPGL FOXFIRE_CLOSURE_MANIFEST_UPGL FOXFIRE_PACK_DFLASH2; do grep -q "^$v=" /var/lib/foxfire/stage/campaign.env || fail "campaign.env lacks $v"; done
export WINDOW_SH=/nix/store/wgjhrs59vrmba78mp0xd56j7m64qq2v2-qwen4-window/bin/qwen4-window
export CAMPAIGN_ENV_FILE=/var/lib/foxfire/stage/campaign.env REPO_ROOT=$R
export FOXFIRE_PY=/nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 PYTHONDONTWRITEBYTECODE=1
export FL_SANDBOX=1
# --- verifier arm gate begin: the window refuses to start unless its independent restoration verifier armed first (before anything is stopped)
[ "$(h $R/tools/deploy/foxfire-restoration-verify.sh)" = $VERIFIER_SHA ] || fail "restoration verifier helper changed"
[ "$(h $R/tools/wildfire/window_evidence.py)" = $EVIDENCE_SHA ] || fail "window evidence module changed"
EVIDENCE_PY=$R/tools/wildfire/window_evidence.py bash $R/tools/deploy/foxfire-restoration-verify.sh check-armed "$ARM_RECORD" "$M" "$W" || fail "independent verifier has not armed"
# --- verifier arm gate end
cd $R
unset MAX_WINDOW   # never inherited: the v2 launcher takes the authorized ceiling only from its explicit argument
exec bash tools/deploy/qwen4-campaign-v2.sh run "$M" "$W" 11200 --max-window 11200
