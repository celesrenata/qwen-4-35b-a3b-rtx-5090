. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# Serving-layer latency probe on the INTEGRATED engine, R0M-KV pack (policy 2026-12-09: queued, no restore, no quiet).
[ "$(sha256sum $ENGINE/bin/basalt | cut -d' ' -f1)" = $ENGINE_BIN_SHA256 ] || { echo "engine hash differs" >&2; exit 2; }
OUT=/var/lib/foxfire/serve-latency/probe1; mkdir -p $OUT
$SERVE_PY/bin/python3 /var/lib/foxfire/nw01/scripts/serve_latency_probe.py --engine $ENGINE --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $OUT
rc=$?
if [ $rc = 0 ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
