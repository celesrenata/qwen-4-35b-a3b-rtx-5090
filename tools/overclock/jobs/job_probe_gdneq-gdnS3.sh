. /var/lib/foxfire/nw01/scripts/env_nw01.sh
ENG=/nix/store/dl6bf8v5yyls0wgpb4xdgrw1fr90dc0m-basalt-qwen4-oc-gdn-s3-0.7.2
[ "$(sha256sum $ENG/bin/basalt | cut -d" " -f1)" = 2bc8deac442c59ac4ae59402a57ea84eff13f22d8d88eb7a337a9a9e53a37247 ] || { echo "engine hash differs" >&2; exit 2; }
OUT=/var/lib/foxfire/overclock/probe/gdneq-gdnS3; rm -rf $OUT; mkdir -p $OUT
sha256sum /var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt > $OUT/pack.sha256; echo $ENG > $OUT/engine.path
$SERVE_PY/bin/python3 /var/lib/foxfire/overclock/spec_probe2.py --engine $ENG --serve-py $SERVE_PY --pack /var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt --prof $PROF --out $OUT --modes spec0 --kinds text,code,json --conc 1,6 --nreq 8 
rc=$?
if [ $rc = 0 ] && [ -s $OUT/probe.json ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
