. /var/lib/foxfire/nw01/scripts/env_nw01.sh
ENG=/nix/store/1271b9z8r2bdw1ryalq8i8p45f9bixry-basalt-qwen4-oc-stack2098-0.7.2
[ "$(sha256sum $ENG/bin/basalt | cut -d" " -f1)" = a9f41c6562587440d038aa45c92daf2721580128626a6782817e88df6a848de2 ] || { echo "engine hash differs" >&2; exit 2; }
OUT=/var/lib/foxfire/overclock/probe/fold-on; rm -rf $OUT; mkdir -p $OUT
sha256sum /var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt > $OUT/pack.sha256; echo $ENG > $OUT/engine.path
$SERVE_PY/bin/python3 /var/lib/foxfire/overclock/spec_probe2.py --engine $ENG --serve-py $SERVE_PY --pack /var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt --prof $PROF --out $OUT --modes spec0,dflash8,mtp8 --kinds text,code,reasoning,json,tool --conc 1,2,4,6 --nreq 12 --extra "--exp gdn_fold=1"
rc=$?
if [ $rc = 0 ] && [ -s $OUT/probe.json ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
