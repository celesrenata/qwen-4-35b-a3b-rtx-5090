. /var/lib/foxfire/nw01/scripts/env_nw01.sh
ENGINE=/nix/store/pirf2nks25ry55ds7w86a9cy98kh24g0-basalt-qwen4-oc-hcq8-0.7.2
[ "$(sha256sum $ENGINE/bin/basalt | cut -d" " -f1)" = 8123952334feb099bcf465fbba12a29411f0d5d1316abbcd2a48e304d8b5856d ] || { echo hash >&2; exit 2; }
OUT=/var/lib/foxfire/overclock/hcq8; rm -rf $OUT; mkdir -p $OUT
bad=0
BASALT_HC_UP_Q8=1 $SERVE_PY/bin/python3 /var/lib/foxfire/overclock/spec_probe2.py --engine $ENGINE --serve-py $SERVE_PY --pack /var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt --prof $PROF --out $OUT/eq1 --modes spec0,dflash8 --kinds text,code,reasoning,json,tool --conc 1,6 --nreq 8 || bad=1
BASALT_HC_UP_Q8=1 $SERVE_PY/bin/python3 /var/lib/foxfire/ascend/nsys_decode.py --engine $ENGINE --serve-py $SERVE_PY --pack /var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt --prof $PROF --out $OUT/nsys1 --tag KV --nsys /nix/store/sas94gbhj8nwgl3a6k8f8fgibaqm1jiq-cuda13.4-nsight_systems-2026.3.2.476/bin/nsys || bad=1
BASALT_HC_UP_Q8=0 $SERVE_PY/bin/python3 /var/lib/foxfire/overclock/spec_probe2.py --engine $ENGINE --serve-py $SERVE_PY --pack /var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt --prof $PROF --out $OUT/eq0 --modes spec0,dflash8 --kinds text,code,reasoning,json,tool --conc 1,6 --nreq 8 || bad=1
BASALT_HC_UP_Q8=0 $SERVE_PY/bin/python3 /var/lib/foxfire/ascend/nsys_decode.py --engine $ENGINE --serve-py $SERVE_PY --pack /var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt --prof $PROF --out $OUT/nsys0 --tag KV --nsys /nix/store/sas94gbhj8nwgl3a6k8f8fgibaqm1jiq-cuda13.4-nsight_systems-2026.3.2.476/bin/nsys || bad=1
if [ $bad = 0 ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
