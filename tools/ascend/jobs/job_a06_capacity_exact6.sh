. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# ASCEND-06: exact 262,144-token occupancy (prompt + generated) with six sessions decoding together, native / DFlash2 / MTP.
[ "$(sha256sum $ENGINE/bin/basalt | cut -d" " -f1)" = $ENGINE_BIN_SHA256 ] || { echo "engine hash differs" >&2; exit 2; }
OUT=/var/lib/foxfire/ascend/a06/exact6; rm -rf $OUT; mkdir -p $OUT
$SERVE_PY/bin/python3 /var/lib/foxfire/ascend/capacity_exact.py --engine $ENGINE --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $OUT --configs spec0-fp32-p16384-t262136,spec0-fp32-p16384-t240000,spec0-fp32-p16384-t230000,spec0-fp32-p16384-t220000,spec0-fp32-p8192-t262136,dflash4-fp32-p16384-t262136,dflash4-fp32-p16384-t220000 --gen 12000 --total 262136 --ctx 262144
rc=$?
if [ $rc = 0 ] && [ -s $OUT/capacity_exact.json ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
