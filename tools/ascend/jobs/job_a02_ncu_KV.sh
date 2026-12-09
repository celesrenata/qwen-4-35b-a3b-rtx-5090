. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# ASCEND-02: Nsight Compute on the decode critical-path kernels, R0M-KV, spec 0.
[ "$(sha256sum $ENGINE/bin/basalt | cut -d" " -f1)" = $ENGINE_BIN_SHA256 ] || { echo hash >&2; exit 2; }
OUT=/var/lib/foxfire/ascend/a02/ncu1; mkdir -p $OUT
$SERVE_PY/bin/python3 /var/lib/foxfire/ascend/ncu_decode.py --engine $ENGINE --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $OUT --tag KV --ncu /nix/store/06y381q4rmrzsabv41h1f1ryx79z7g6x-cuda13.4-nsight_compute-2026.3.1.2/bin/ncu
rc=$?
if [ $rc = 0 ] && [ -s $OUT/KV/details.csv ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
