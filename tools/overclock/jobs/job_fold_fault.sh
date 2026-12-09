. /var/lib/foxfire/nw01/scripts/env_nw01.sh
ENG=/nix/store/1271b9z8r2bdw1ryalq8i8p45f9bixry-basalt-qwen4-oc-stack2098-0.7.2
[ "$(sha256sum $ENG/bin/basalt | cut -d" " -f1)" = a9f41c6562587440d038aa45c92daf2721580128626a6782817e88df6a848de2 ] || { echo hash >&2; exit 2; }
OUT=/var/lib/foxfire/overclock/probe/fold-fault; rm -rf $OUT; mkdir -p $OUT
bad=0
$SERVE_PY/bin/python3 /var/lib/foxfire/overclock/spec_probe2.py --engine $ENG --serve-py $SERVE_PY --pack /var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt --prof $PROF --out $OUT/f1 --modes dflash8,mtp8 --kinds text --conc 2 --nreq 6 --extra "--exp gdn_fold=2 --exp gdn_fold_fault=1" || bad=1
$SERVE_PY/bin/python3 /var/lib/foxfire/overclock/spec_probe2.py --engine $ENG --serve-py $SERVE_PY --pack /var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt --prof $PROF --out $OUT/f2 --modes dflash8,mtp8 --kinds text --conc 2 --nreq 6 --extra "--exp gdn_fold=2 --exp gdn_fold_fault=2" || bad=1
$SERVE_PY/bin/python3 /var/lib/foxfire/overclock/spec_probe2.py --engine $ENG --serve-py $SERVE_PY --pack /var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt --prof $PROF --out $OUT/f3 --modes dflash8,mtp8 --kinds text --conc 2 --nreq 6 --extra "--exp gdn_fold=2 --exp gdn_fold_fault=3" || bad=1
$SERVE_PY/bin/python3 /var/lib/foxfire/overclock/spec_probe2.py --engine $ENG --serve-py $SERVE_PY --pack /var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt --prof $PROF --out $OUT/f4 --modes dflash8,mtp8 --kinds text --conc 2 --nreq 6 --extra "--exp gdn_fold=2 --exp gdn_fold_fault=4" || bad=1
$SERVE_PY/bin/python3 /var/lib/foxfire/overclock/spec_probe2.py --engine $ENG --serve-py $SERVE_PY --pack /var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt --prof $PROF --out $OUT/f5 --modes dflash8,mtp8 --kinds text --conc 2 --nreq 6 --extra "--exp gdn_fold=2 --exp gdn_fold_fault=5" || bad=1
if [ $bad = 0 ] && [ -s $OUT/f1/probe.json ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
