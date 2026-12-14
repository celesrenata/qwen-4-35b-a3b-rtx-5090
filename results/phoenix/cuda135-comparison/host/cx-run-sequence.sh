#!/usr/bin/env bash
# Sequencer only: arm -> authorize -> cx-window.sh for the one CUDA 13.5 comparison window. Not a launcher; derived from bo2-run-sequence.sh.
set -u
S=/var/lib/foxfire/stage; C=/var/lib/foxfire/phoenix/cuda135-v1; R=$C/tree; M=$C/cx-host-frozen-plans.json
W=$1
export FOXFIRE_PY=/nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 WAIT_END_S=4500 EVIDENCE_PY=$R/tools/wildfire/window_evidence.py
P=$C/cx-w
LOG=$P-launch-w$W.log
bash $R/tools/deploy/foxfire-restoration-verify.sh arm $M $W $LOG $P-snapshot-w$W.json $S/cx-cx-arm-record-w$W.json $P-verdict-w$W.json > $P-arm-w$W.out 2>&1 || { echo "ARM_FAILED"; cat $P-arm-w$W.out; exit 10; }
cat $P-arm-w$W.out
bash $C/cx-authorize.sh cx $W "celes (owner)" "Authorized by directive.md (FOXFIRE CUDA toolchain consolidation, owner directive of 2026-12-08, sha256 291276718d8468e7aad1838bdb8f0fca0a31a8c13f17810bd37c2f0bd239b8ba), /Users/celes/sources/celesrenata/qwen-4-35b-a3b-rtx-5090/.agents/tasks/foxfire-cuda135/directive.md; one compact matched CUDA 13.3 vs 13.5 GPU comparison window $W, cap 2900 s" > $P-auth-w$W.out 2>&1 || { echo "AUTH_FAILED"; cat $P-auth-w$W.out; exit 11; }
cat $P-auth-w$W.out
date +%s > $P-start-w$W.epoch
nohup bash $C/cx-window.sh cx $W > $LOG 2>&1 < /dev/null &
echo "window pid $!"
