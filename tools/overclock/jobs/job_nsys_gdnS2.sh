. /var/lib/foxfire/nw01/scripts/env_nw01.sh
ENGINE=/nix/store/1q9drr1v9scx9lca7xyl3gi2nyzmskwc-basalt-qwen4-oc-gdn-s2-0.7.2
ENGINE_BIN_SHA256=26ded37238ce2ea934768def05ddff35ee39ba90a761507f37ef615bd833a097
[ "$(sha256sum $ENGINE/bin/basalt | cut -d" " -f1)" = $ENGINE_BIN_SHA256 ] || { echo hash >&2; exit 2; }
OUT=/var/lib/foxfire/ascend/overclock-nsys/gdnS2; mkdir -p $OUT
$SERVE_PY/bin/python3 /var/lib/foxfire/ascend/nsys_decode.py --engine $ENGINE --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $OUT --tag KV --nsys /nix/store/sas94gbhj8nwgl3a6k8f8fgibaqm1jiq-cuda13.4-nsight_systems-2026.3.2.476/bin/nsys
rc=$?
if [ $rc = 0 ] && [ -s $OUT/KV/kernels.csv ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
