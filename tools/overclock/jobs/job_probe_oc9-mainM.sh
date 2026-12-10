. /var/lib/foxfire/nw01/scripts/env_nw01.sh
ENG=/nix/store/mk9xgac9r4sb2wj8fjx5if9mv6p4ayqk-basalt-qwen4-oc-main-m-0.7.2
[ "$(sha256sum $ENG/bin/basalt | cut -d" " -f1)" = c0f08401bc0fe463999e6f6e296d9bc7adab346f752ca6aa9729ffb5db00f362 ] || { echo "engine hash differs" >&2; exit 2; }
OUT=/var/lib/foxfire/overclock/probe/oc9-mainM; rm -rf $OUT; mkdir -p $OUT
sha256sum /var/lib/foxfire/packs-candidates/r0mkv-mtp1207/Qwen4-35B-A3B-NVFP4.r0mkv-mtp1207.basalt > $OUT/pack.sha256; echo $ENG > $OUT/engine.path
$SERVE_PY/bin/python3 /var/lib/foxfire/overclock/spec_probe2.py --engine $ENG --serve-py $SERVE_PY --pack /var/lib/foxfire/packs-candidates/r0mkv-mtp1207/Qwen4-35B-A3B-NVFP4.r0mkv-mtp1207.basalt --prof $PROF --out $OUT --modes mtp8,dflash8 --kinds text,code,tool --conc 1,2,4,6 --nreq 12 
rc=$?
if [ $rc = 0 ] && [ -s $OUT/probe.json ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
