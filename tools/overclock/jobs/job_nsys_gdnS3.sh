. /var/lib/foxfire/nw01/scripts/env_nw01.sh
ENGINE=/nix/store/dl6bf8v5yyls0wgpb4xdgrw1fr90dc0m-basalt-qwen4-oc-gdn-s3-0.7.2
ENGINE_BIN_SHA256=2bc8deac442c59ac4ae59402a57ea84eff13f22d8d88eb7a337a9a9e53a37247
[ "$(sha256sum $ENGINE/bin/basalt | cut -d" " -f1)" = $ENGINE_BIN_SHA256 ] || { echo hash >&2; exit 2; }
OUT=/var/lib/foxfire/ascend/overclock-nsys/gdnS3; mkdir -p $OUT
$SERVE_PY/bin/python3 /var/lib/foxfire/ascend/nsys_decode.py --engine $ENGINE --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $OUT --tag KV --nsys /nix/store/sas94gbhj8nwgl3a6k8f8fgibaqm1jiq-cuda13.4-nsight_systems-2026.3.2.476/bin/nsys
rc=$?
if [ $rc = 0 ] && [ -s $OUT/KV/kernels.csv ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
