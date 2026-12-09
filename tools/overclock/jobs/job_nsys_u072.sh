. /var/lib/foxfire/nw01/scripts/env_nw01.sh
ENGINE=/nix/store/ic62v6njcj4gfm3xmqf23zrm2vdaqny7-basalt-qwen4-oc-u072-0.7.2
ENGINE_BIN_SHA256=7df4999dcdfa78864f7ec91a1e0597e0910ccde148e54357596c4983867fc252
# ASCEND-02: Nsight Systems kernel attribution of native decode, KV, spec 0, one session, INTEGRATED engine.
[ "$(sha256sum $ENGINE/bin/basalt | cut -d" " -f1)" = $ENGINE_BIN_SHA256 ] || { echo hash >&2; exit 2; }
OUT=/var/lib/foxfire/ascend/overclock-nsys/u072; mkdir -p $OUT
$SERVE_PY/bin/python3 /var/lib/foxfire/ascend/nsys_decode.py --engine $ENGINE --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $OUT --tag KV --nsys /nix/store/sas94gbhj8nwgl3a6k8f8fgibaqm1jiq-cuda13.4-nsight_systems-2026.3.2.476/bin/nsys
rc=$?
if [ $rc = 0 ] && [ -s $OUT/KV/kernels.csv ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
