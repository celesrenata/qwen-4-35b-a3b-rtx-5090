. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# ASCEND-02: Nsight Systems kernel attribution of native decode, R0, spec 0, one session, INTEGRATED engine.
[ "$(sha256sum $ENGINE/bin/basalt | cut -d" " -f1)" = $ENGINE_BIN_SHA256 ] || { echo hash >&2; exit 2; }
OUT=/var/lib/foxfire/ascend/a02/nsys1; mkdir -p $OUT
$SERVE_PY/bin/python3 /var/lib/foxfire/ascend/nsys_decode.py --engine $ENGINE --serve-py $SERVE_PY --pack /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --prof $PROF --out $OUT --tag R0 --nsys /nix/store/sas94gbhj8nwgl3a6k8f8fgibaqm1jiq-cuda13.4-nsight_systems-2026.3.2.476/bin/nsys
rc=$?
if [ $rc = 0 ] && [ -s $OUT/R0/kernels.csv ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
