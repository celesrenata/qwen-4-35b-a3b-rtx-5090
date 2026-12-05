#!/usr/bin/env bash
# OVERDRIVE Campaign O, part C: ONE maintenance window, absolute deadline T0 + 2,700 s. Stops inkling2-rtx once, runs the frozen plans in manifest order
# through the controller (full-budget admission, 210 s restoration reserve), restores and verifies production on any end. Refuses before anything is stopped unless
# every identity below matches. FL_USER=root is requested of the owner (not yet approved) for Nsight Compute (RmProfilingAdminOnly=1): it changes the execution identity of the transient
# unit only (FL_SANDBOX stays 1); no profiling permission, driver or NixOS setting changes. tools/deploy/qwen4-window.sh is not edited.
set -euo pipefail
ON_FAIL="nothing was changed"
M=/var/lib/foxfire/stage/co-host-frozen-plans.json
R=/var/lib/foxfire/repo
MANIFEST_SHA=@HOST_MANIFEST_SHA@
ARCHIVE_SHA=@ARCHIVE_SHA@
TREE_SHA=@TREE_SHA@
CONTROLLER_SHA=d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5
WRAPPER_SHA=df6313e7f012c224ab421518cdb28b528bdefd38a64ab8d5e1f073a2a89cb791
SMI=/nix/store/iwdk4445cxvbvdjpdj8chlvqf7pb7r5q-nvidia-x11-620.85.02-bin/bin/nvidia-smi
SMI_SHA=256b75084376da03b7b215cb945a034d70cbe614659ad3b9d36c795de80ab227
PACK_SHA_PREFIX=6dd4272a
ENG_A=/nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2; ENG_A_SHA=2a4a5a79920ab250a1896b358d7673bc927714f86364044af5f1db070e2a8c7a        # control, CUDA 13.3 (2a4a5a79)
ENG_B=/nix/store/5c5m225dhrflyzigmwx4l4if8kmm7m33-basalt-qwen4-0.6.2; ENG_B_SHA=86a4db349a6b9a650c88dc98c7e1a240e949fc3688cb8b2ecd44eafdb9b74c75        # CUDA 13.5 (86a4db34)
ENG_GW=/nix/store/z25giglsyc3ylz4v1rdc5f7akk3p6hmk-basalt-qwen4-ghostwire-candidate-0.6.2; ENG_GW_SHA=717facadc6a7767c6b264b65fc11ef4a396aac0183e5500854e334255c92bf29    # ghostwire candidate
ENG_UP=/nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2; ENG_UP_SHA=91d60ed11deef05c25f1241d3b792dcdbb13ec00155fab7f1769d5dda8e4f90b    # upstream assimilation candidate
fail() { echo "co: $*; $ON_FAIL"; exit 1; }
h() { sha256sum "$1" | cut -c1-64; }
case "$MANIFEST_SHA$ARCHIVE_SHA$TREE_SHA" in *@*) fail "stage script identities are not bound (replace the three @...@ placeholders after the host freeze; docs/OVERDRIVE_CAMPAIGN_O_REQUEST.md)";; esac
[ "$(h $M)" = $MANIFEST_SHA ] || fail "host manifest changed"
[ "$(cat $R/.foxfire-archive-sha256)" = $ARCHIVE_SHA ] || fail "repository is not archive $ARCHIVE_SHA"
[ "$(cd $R && find . -type f ! -path ./docs/QUANTIZATION_EXECUTION_LEDGER.md ! -name .foxfire-archive-sha256 -print0 | LC_ALL=C sort -z | xargs -0 sha256sum | sha256sum | cut -c1-64)" = $TREE_SHA ] || fail "repository tree differs from archive $ARCHIVE_SHA"
[ "$(h $R/tools/wildfire/campaign.py)" = $CONTROLLER_SHA ] || fail "controller changed"
[ "$(h $R/tools/deploy/qwen4-campaign.sh)" = $WRAPPER_SHA ] || fail "campaign wrapper changed"
for e in A B GW UP; do eval "p=\$ENG_$e; s=\$ENG_${e}_SHA"; [ "$(h $p/bin/basalt)" = "$s" ] || fail "engine $e binary is not $s"; done
for g in current booted; do [ "$(readlink -f /run/$g-system/sw/bin/nvidia-smi)" = $SMI ] || fail "$g-system nvidia-smi is not $SMI"; done
[ "$(h $SMI)" = $SMI_SHA ] || fail "nvidia-smi binary changed"
grep -q " 620.85.02 " /proc/driver/nvidia/version || fail "loaded driver is not 620.85.02"
ID="manifest=$MANIFEST_SHA archive=$ARCHIVE_SHA controller=$CONTROLLER_SHA pack=$PACK_SHA_PREFIX engines=2a4a5a79/86a4db34/717facad/91d60ed1"
for v in FOXFIRE_ENGINE_BIN_135 FOXFIRE_ENGINE_BIN_GW FOXFIRE_ENGINE_BIN_UP FOXFIRE_NCU_BIN; do grep -q "^$v=" /var/lib/foxfire/stage/campaign.env || fail "campaign.env lacks $v"; done
export WINDOW_SH=/nix/store/wgjhrs59vrmba78mp0xd56j7m64qq2v2-qwen4-window/bin/qwen4-window
export CAMPAIGN_ENV_FILE=/var/lib/foxfire/stage/campaign.env REPO_ROOT=$R
export FOXFIRE_PY=/nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 PYTHONDONTWRITEBYTECODE=1
export FL_USER=root FL_SANDBOX=1
cd $R
exec bash tools/deploy/qwen4-campaign.sh run "$M" 1 2700
