. /var/lib/foxfire/nw01/scripts/env_nw01.sh
ENGINE=/nix/store/b6dc82a3jj955p60gih95qdfhranj8xl-basalt-qwen4-oc-gdn-t1-0.7.2
ENGINE_BIN_SHA256=6665214a01b63e533ebb912619d7cc9b90eae573d9e95afb500024d12a22c963
[ "$(sha256sum $ENGINE/bin/basalt | cut -d" " -f1)" = $ENGINE_BIN_SHA256 ] || { echo hash >&2; exit 2; }
OUT=/var/lib/foxfire/ascend/overclock-nsys/gdnT1; mkdir -p $OUT
$SERVE_PY/bin/python3 /var/lib/foxfire/ascend/nsys_decode.py --engine $ENGINE --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $OUT --tag KV --nsys /nix/store/sas94gbhj8nwgl3a6k8f8fgibaqm1jiq-cuda13.4-nsight_systems-2026.3.2.476/bin/nsys
rc=$?
if [ $rc = 0 ] && [ -s $OUT/KV/kernels.csv ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
