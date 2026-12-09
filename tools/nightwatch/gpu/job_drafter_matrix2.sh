. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# Drafter matrix: old embedded MTP, MTP1207 and DFlash 2 at depths 2, 4, 8 on matched prompts, INTEGRATED engine.
[ "$(sha256sum $ENGINE/bin/basalt | cut -d" " -f1)" = $ENGINE_BIN_SHA256 ] || { echo "engine hash differs" >&2; exit 2; }
OUT=/var/lib/foxfire/drafter-matrix/m2; mkdir -p $OUT
$SERVE_PY/bin/python3 /var/lib/foxfire/nw01/scripts/drafter_matrix.py --engine $ENGINE --serve-py $SERVE_PY --kv-pack $KVP --mt-pack $MTP --prof $PROF --out $OUT
rc=$?
if [ $rc = 0 ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
