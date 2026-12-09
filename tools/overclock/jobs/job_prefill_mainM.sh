. /var/lib/foxfire/nw01/scripts/env_nw01.sh
ENG=/nix/store/mk9xgac9r4sb2wj8fjx5if9mv6p4ayqk-basalt-qwen4-oc-main-m-0.7.2
[ "$(sha256sum $ENG/bin/basalt | cut -d" " -f1)" = c0f08401bc0fe463999e6f6e296d9bc7adab346f752ca6aa9729ffb5db00f362 ] || { echo hash >&2; exit 2; }
OUT=/var/lib/foxfire/overclock/prefill/mainM; rm -rf $OUT; mkdir -p $OUT
$SERVE_PY/bin/python3 /var/lib/foxfire/overclock/prefill_probe.py --engine $ENG --serve-py $SERVE_PY --pack /var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt --out $OUT
rc=$?
if [ $rc = 0 ] && [ -s $OUT/prefill.json ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
