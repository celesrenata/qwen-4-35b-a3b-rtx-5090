. /var/lib/foxfire/nw01/scripts/env_nw01.sh
ENGINE=/nix/store/mk9xgac9r4sb2wj8fjx5if9mv6p4ayqk-basalt-qwen4-oc-main-m-0.7.2
ENGINE_BIN_SHA256=c0f08401bc0fe463999e6f6e296d9bc7adab346f752ca6aa9729ffb5db00f362
# ASCEND-02: Nsight Systems kernel attribution of native decode, KV, spec 0, one session, INTEGRATED engine.
[ "$(sha256sum $ENGINE/bin/basalt | cut -d" " -f1)" = $ENGINE_BIN_SHA256 ] || { echo hash >&2; exit 2; }
OUT=/var/lib/foxfire/ascend/overclock-nsys/mainM; mkdir -p $OUT
$SERVE_PY/bin/python3 /var/lib/foxfire/ascend/nsys_decode.py --engine $ENGINE --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $OUT --tag KV --nsys /nix/store/sas94gbhj8nwgl3a6k8f8fgibaqm1jiq-cuda13.4-nsight_systems-2026.3.2.476/bin/nsys
rc=$?
if [ $rc = 0 ] && [ -s $OUT/KV/kernels.csv ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
