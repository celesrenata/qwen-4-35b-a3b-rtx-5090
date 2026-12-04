#!/usr/bin/env bash
# COMBUSTION Campaign R (re-staged 2026-12-04, controller fix 84dd84b), part C: ONE maintenance window, absolute deadline T0 + 1,800 s. Stops inkling2-rtx
# once, runs the frozen plans in manifest order through the corrected controller, restores and verifies production on any end (qwen4-window: health,
# ExecStart identity, GPU ownership, /v1/models). Refuses before anything is stopped unless every identity below matches.
set -euo pipefail
ON_FAIL="nothing was changed"
M=/var/lib/foxfire/stage/cr-host-frozen-plans.json
R=/var/lib/foxfire/repo
MANIFEST_SHA=d66f34d674115eeb1d6e6d6dce95b475a5d4410bd27f6826c630cbfb15186e6a
ARCHIVE_SHA=ebc4368f428192f4508257383e55d16faf8a84ba11316dfd76d17364a3ed8252
TREE_SHA=e23a903665b3cb5c1cea05d9a7ec84f45be971974b1f6e051d0a508e670b370e
CONTROLLER_SHA=d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5
WRAPPER_SHA=df6313e7f012c224ab421518cdb28b528bdefd38a64ab8d5e1f073a2a89cb791
SMI=/nix/store/iwdk4445cxvbvdjpdj8chlvqf7pb7r5q-nvidia-x11-620.85.02-bin/bin/nvidia-smi
SMI_SHA=256b75084376da03b7b215cb945a034d70cbe614659ad3b9d36c795de80ab227
fail() { echo "cr: $*; $ON_FAIL"; exit 1; }
h() { sha256sum "$1" | cut -c1-64; }
[ "$(h $M)" = $MANIFEST_SHA ] || fail "host manifest changed"
[ "$(cat $R/.foxfire-archive-sha256)" = $ARCHIVE_SHA ] || fail "repository is not archive $ARCHIVE_SHA"
[ "$(cd $R && find . -type f ! -path ./docs/QUANTIZATION_EXECUTION_LEDGER.md ! -name .foxfire-archive-sha256 -print0 | LC_ALL=C sort -z | xargs -0 sha256sum | sha256sum | cut -c1-64)" = $TREE_SHA ] || fail "repository tree differs from archive $ARCHIVE_SHA"
[ "$(h $R/tools/wildfire/campaign.py)" = $CONTROLLER_SHA ] || fail "controller changed"
[ "$(h $R/tools/deploy/qwen4-campaign.sh)" = $WRAPPER_SHA ] || fail "campaign wrapper changed"
for g in current booted; do [ "$(readlink -f /run/$g-system/sw/bin/nvidia-smi)" = $SMI ] || fail "$g-system nvidia-smi is not $SMI"; done
[ "$(h $SMI)" = $SMI_SHA ] || fail "nvidia-smi binary changed"
grep -q " 620.85.02 " /proc/driver/nvidia/version || fail "loaded driver is not 620.85.02"
ID="manifest=$MANIFEST_SHA archive=$ARCHIVE_SHA controller=$CONTROLLER_SHA"
export WINDOW_SH=/nix/store/wgjhrs59vrmba78mp0xd56j7m64qq2v2-qwen4-window/bin/qwen4-window
export CAMPAIGN_ENV_FILE=/var/lib/foxfire/stage/campaign.env REPO_ROOT=$R
export FOXFIRE_PY=/nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 PYTHONDONTWRITEBYTECODE=1
cd $R
exec bash tools/deploy/qwen4-campaign.sh run "$M" 1 1800
