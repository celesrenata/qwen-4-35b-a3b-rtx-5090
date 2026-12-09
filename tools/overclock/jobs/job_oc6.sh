. /var/lib/foxfire/nw01/scripts/env_nw01.sh
ENGINE=/nix/store/xn2ar3k00xdwj3ys2rwvc3jl144xmd4s-basalt-qwen4-oc-cwhn-0.7.2
[ "$(sha256sum $ENGINE/bin/basalt | cut -d" " -f1)" = 75e21f97eb7ac645d26b51e171c3973a2121174a94ecfaf1fb49a9b2ffcbefdd ] || { echo hash >&2; exit 2; }
export BASALT_QWEN4_PROMPT_WHOLE=1
bad=0
OUT=/var/lib/foxfire/overclock/oc6/nwr1; rm -rf $OUT; mkdir -p $OUT
BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 $SERVE_PY/bin/python3 /var/lib/foxfire/ascend/capacity_exact.py --engine $ENGINE --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $OUT --configs spec0-fp32-p16384-t262136,spec0-fp32-p16384-t250000 --gen 12000 --total 262136 --ctx 262144 || bad=1
OUT=/var/lib/foxfire/overclock/oc6/nwr0; rm -rf $OUT; mkdir -p $OUT
BASALT_QWEN4_NATIVE_WINDOW_ROWS=0 $SERVE_PY/bin/python3 /var/lib/foxfire/ascend/capacity_exact.py --engine $ENGINE --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $OUT --configs spec0-fp32-p16384-t262136,spec0-fp32-p16384-t250000 --gen 12000 --total 262136 --ctx 262144 || bad=1
if [ $bad = 0 ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
