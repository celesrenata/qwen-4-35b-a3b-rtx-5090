. /var/lib/foxfire/nw01/scripts/env_nw01.sh
bad=0
[ "$(sha256sum /nix/store/gwhkwybh9kp07q4585b5fz79j5vg5lkg-basalt-qwen4-oc-c072w-0.7.2/bin/basalt | cut -d" " -f1)" = 9450ff8aceb5086230654e7d0724700e9d8cabdb9072bc9ac616744f052cd7e5 ] || { echo hash >&2; exit 2; }
OUT=/var/lib/foxfire/overclock/oc6/c072w-df; rm -rf $OUT; mkdir -p $OUT
env BASALT_QWEN4_PROMPT_WHOLE=1 $SERVE_PY/bin/python3 /var/lib/foxfire/ascend/capacity_exact.py --engine /nix/store/gwhkwybh9kp07q4585b5fz79j5vg5lkg-basalt-qwen4-oc-c072w-0.7.2 --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $OUT --configs dflash8-fp32-p16384-t262136,dflash8-fp32-p16384-t240000 --gen 12000 --total 262136 --ctx 262144 || bad=1
[ "$(sha256sum /nix/store/6inkjaawc0b8m87fh6s1w7ck49wjq5il-basalt-qwen4-integrated-0.7.0/bin/basalt | cut -d" " -f1)" = 430c86247ef03fe404245e8d183da8b896ad50b2216ab85f296717ed0ae1df9c ] || { echo hash >&2; exit 2; }
OUT=/var/lib/foxfire/overclock/oc6/int-fp8; rm -rf $OUT; mkdir -p $OUT
 $SERVE_PY/bin/python3 /var/lib/foxfire/ascend/capacity_exact.py --engine /nix/store/6inkjaawc0b8m87fh6s1w7ck49wjq5il-basalt-qwen4-integrated-0.7.0 --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $OUT --configs spec0-fp8-p16384-t262136,dflash4-fp8-p16384-t262136 --gen 12000 --total 262136 --ctx 262144 || bad=1
if [ $bad = 0 ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
