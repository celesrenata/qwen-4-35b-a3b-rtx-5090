. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1
bad=0
[ "$(sha256sum /nix/store/axk3slkrb2bvh2pxaxbbbj04g67lmirb-basalt-qwen4-as-hk-0.7.2/bin/basalt | cut -d" " -f1)" = 3e3040f9a345fa469a0260ed82845e61fa6b62ce945cf9bc8b260fe68833c702 ] || { echo hash >&2; exit 2; }
OUT=/var/lib/foxfire/aftershock/cap/hk-fp8-nwr; rm -rf $OUT; mkdir -p $OUT
BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 $SERVE_PY/bin/python3 /var/lib/foxfire/ascend/capacity_exact.py --engine /nix/store/axk3slkrb2bvh2pxaxbbbj04g67lmirb-basalt-qwen4-as-hk-0.7.2 --serve-py $SERVE_PY --pack /var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt --prof $PROF --out $OUT --configs spec0-fp8-p16384-t262136,dflash8-fp8-p16384-t262136,dflash4-fp8-p16384-t262136 --gen 12000 --total 262136 --ctx 262144 || bad=1
OUT=/var/lib/foxfire/aftershock/cap/hk-fp8; rm -rf $OUT; mkdir -p $OUT
BASALT_QWEN4_NATIVE_WINDOW_ROWS=0 $SERVE_PY/bin/python3 /var/lib/foxfire/ascend/capacity_exact.py --engine /nix/store/axk3slkrb2bvh2pxaxbbbj04g67lmirb-basalt-qwen4-as-hk-0.7.2 --serve-py $SERVE_PY --pack /var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt --prof $PROF --out $OUT --configs spec0-fp8-p16384-t262136 --gen 12000 --total 262136 --ctx 262144 || bad=1
if [ $bad = 0 ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
