. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# Drafters under concurrency and with prompt priming: MTP1207 pack (its dflash2 section is the official one), spec 0, MTP depth 4 and 8, DFlash 2 depth 4 and 8.
[ "$(sha256sum $ENGINE/bin/basalt | cut -d" " -f1)" = $ENGINE_BIN_SHA256 ] || { echo "engine hash differs" >&2; exit 2; }
OUT=/var/lib/foxfire/adaptive-spec/probe2; mkdir -p $OUT
$SERVE_PY/bin/python3 /var/lib/foxfire/nw01/scripts/adaptive_spec_probe.py --engine $ENGINE --serve-py $SERVE_PY --pack $MTP --prof $PROF --out $OUT --modes spec0,mtp4,mtp8,dflash4,dflash8 --lines 40,640,1280 --outs 64,256,1024
rc=$?
if [ $rc = 0 ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
