#!/usr/bin/env bash
# COMBUSTION Campaign R (re-staged 2026-12-04, controller fix 84dd84b): records one single-use authorization per frozen plan (10), each scoped to
# (gpu:<id>, <id>, host plan_sha256) from the host manifest. Refuses unless the manifest, repository archive and tree, controller, wrapper and nvidia-smi
# are the identities below; the note of every record carries manifest, archive and controller. Touches nothing but the ledger.
set -euo pipefail
name=${1:?usage: cr-authorize.sh "<owner name>" "<note>"}; note=${2:?note}
ON_FAIL="nothing recorded"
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
cd $R
exec runuser -u vllm -- env -i PATH=/run/current-system/sw/bin PYTHONDONTWRITEBYTECODE=1 /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 -c '
import json, sys; sys.path.insert(0, "tools"); import foxfire_env; from foxfire_quantize import ledger
m = json.load(open(sys.argv[3]))
for p in m["plans"]:
    e = ledger.record_authorization(p["authorization_step"], sys.argv[1], note=sys.argv[2], experiment_id=p["experiment_id"], plan_sha256=p["plan_sha256"])
    print("recorded", e["auth_id"], p["experiment_id"], e["plan_sha256"])' "$name" "$note; $ID" "$M"
