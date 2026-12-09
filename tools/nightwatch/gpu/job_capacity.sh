. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# Six-agent capacity: INTEGRATED engine, R0M-KV pack (the strongest throughput candidate), native only and MTP, FP32 indexer and --indexer-fp8.
[ "$(sha256sum $ENGINE/bin/basalt | cut -d' ' -f1)" = $ENGINE_BIN_SHA256 ] || { echo "engine hash differs" >&2; exit 2; }
OUT=/var/lib/foxfire/capacity/probe1; mkdir -p $OUT
$SERVE_PY/bin/python3 /var/lib/foxfire/nw01/scripts/capacity_probe.py --engine $ENGINE --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $OUT
rc=$?
if [ $rc = 0 ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
