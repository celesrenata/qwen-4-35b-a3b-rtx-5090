. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# ASCEND-02: native decode us/token (plain and --profile) of R0, spec 0, one session, INTEGRATED engine.
[ "$(sha256sum $ENGINE/bin/basalt | cut -d" " -f1)" = $ENGINE_BIN_SHA256 ] || { echo hash >&2; exit 2; }
OUT=/var/lib/foxfire/ascend/a02/prof1; mkdir -p $OUT
$SERVE_PY/bin/python3 /var/lib/foxfire/ascend/decode_profile.py --engine $ENGINE --serve-py $SERVE_PY --pack /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --prof $PROF --out $OUT --tag R0
rc=$?
if [ $rc = 0 ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
