. /var/lib/foxfire/nw01/scripts/env_nw01.sh
ENG=/nix/store/6inkjaawc0b8m87fh6s1w7ck49wjq5il-basalt-qwen4-integrated-0.7.0
[ "$(sha256sum $ENG/bin/basalt | cut -d" " -f1)" = 430c86247ef03fe404245e8d183da8b896ad50b2216ab85f296717ed0ae1df9c ] || { echo hash >&2; exit 2; }
OUT=/var/lib/foxfire/overclock/prefill/int; rm -rf $OUT; mkdir -p $OUT
$SERVE_PY/bin/python3 /var/lib/foxfire/overclock/prefill_probe.py --engine $ENG --serve-py $SERVE_PY --pack /var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt --out $OUT
rc=$?
if [ $rc = 0 ] && [ -s $OUT/prefill.json ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
