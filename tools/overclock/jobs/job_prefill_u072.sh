. /var/lib/foxfire/nw01/scripts/env_nw01.sh
ENG=/nix/store/ic62v6njcj4gfm3xmqf23zrm2vdaqny7-basalt-qwen4-oc-u072-0.7.2
[ "$(sha256sum $ENG/bin/basalt | cut -d" " -f1)" = 7df4999dcdfa78864f7ec91a1e0597e0910ccde148e54357596c4983867fc252 ] || { echo hash >&2; exit 2; }
OUT=/var/lib/foxfire/overclock/prefill/u072; rm -rf $OUT; mkdir -p $OUT
$SERVE_PY/bin/python3 /var/lib/foxfire/overclock/prefill_probe.py --engine $ENG --serve-py $SERVE_PY --pack /var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt --out $OUT
rc=$?
if [ $rc = 0 ] && [ -s $OUT/prefill.json ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
