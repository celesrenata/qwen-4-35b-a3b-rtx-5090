. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# Adaptive-speculation cost model probe: INTEGRATED engine, the MTP1207 pack (the drafter under study), spec 0 against spec 4.
[ "$(sha256sum $ENGINE/bin/basalt | cut -d' ' -f1)" = $ENGINE_BIN_SHA256 ] || { echo "engine hash differs" >&2; exit 2; }
OUT=/var/lib/foxfire/adaptive-spec/probe1; mkdir -p $OUT
$SERVE_PY/bin/python3 /var/lib/foxfire/nw01/scripts/adaptive_spec_probe.py --engine $ENGINE --serve-py $SERVE_PY --pack $MTP --prof $PROF --out $OUT
rc=$?
if [ $rc = 0 ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
