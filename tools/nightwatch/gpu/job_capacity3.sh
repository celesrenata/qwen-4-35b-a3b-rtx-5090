. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# Six-agent capacity, top step with a calibrated prompt size (22 tokens a line): 258,000 prompt tokens in each of six sessions, max context 262,144.
[ "$(sha256sum $ENGINE/bin/basalt | cut -d" " -f1)" = $ENGINE_BIN_SHA256 ] || { echo "engine hash differs" >&2; exit 2; }
OUT=/var/lib/foxfire/capacity/probe3; mkdir -p $OUT
$SERVE_PY/bin/python3 /var/lib/foxfire/nw01/scripts/capacity_probe.py --engine $ENGINE --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $OUT --tok-per-line 22 --sizes 204000,258000 --configs dflash4-fp32,dflash4-fp8
rc=$?
if [ $rc = 0 ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
