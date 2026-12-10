. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1
bad=0
[ "$(sha256sum /nix/store/axk3slkrb2bvh2pxaxbbbj04g67lmirb-basalt-qwen4-as-hk-0.7.2/bin/basalt | cut -d" " -f1)" = 3e3040f9a345fa469a0260ed82845e61fa6b62ce945cf9bc8b260fe68833c702 ] || { echo hash >&2; exit 2; }
[ "$(sha256sum /nix/store/6inkjaawc0b8m87fh6s1w7ck49wjq5il-basalt-qwen4-integrated-0.7.0/bin/basalt | cut -d" " -f1)" = 430c86247ef03fe404245e8d183da8b896ad50b2216ab85f296717ed0ae1df9c ] || { echo hash >&2; exit 2; }
$SERVE_PY/bin/python3 /var/lib/foxfire/aftershock/state_probe.py --engine /nix/store/axk3slkrb2bvh2pxaxbbbj04g67lmirb-basalt-qwen4-as-hk-0.7.2 --serve-py $SERVE_PY --pack /var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt --out /var/lib/foxfire/aftershock/state/hk-fp32 --spec 0   || bad=1
$SERVE_PY/bin/python3 /var/lib/foxfire/aftershock/state_probe.py --engine /nix/store/axk3slkrb2bvh2pxaxbbbj04g67lmirb-basalt-qwen4-as-hk-0.7.2 --serve-py $SERVE_PY --pack /var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt --out /var/lib/foxfire/aftershock/state/hk-fp8 --spec 0  --extra "--indexer-fp8" || bad=1
$SERVE_PY/bin/python3 /var/lib/foxfire/aftershock/state_probe.py --engine /nix/store/6inkjaawc0b8m87fh6s1w7ck49wjq5il-basalt-qwen4-integrated-0.7.0 --serve-py $SERVE_PY --pack /var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt --out /var/lib/foxfire/aftershock/state/int-fp8 --spec 0  --extra "--indexer-fp8" || bad=1
$SERVE_PY/bin/python3 /var/lib/foxfire/aftershock/state_probe.py --engine /nix/store/axk3slkrb2bvh2pxaxbbbj04g67lmirb-basalt-qwen4-as-hk-0.7.2 --serve-py $SERVE_PY --pack /var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt --out /var/lib/foxfire/aftershock/state/hk-fp8-df8 --spec 8 --drafter dflash2 --extra "--indexer-fp8" || bad=1
$SERVE_PY/bin/python3 /var/lib/foxfire/aftershock/state_probe.py --engine /nix/store/axk3slkrb2bvh2pxaxbbbj04g67lmirb-basalt-qwen4-as-hk-0.7.2 --serve-py $SERVE_PY --pack /var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt --out /var/lib/foxfire/aftershock/state/hk-fp32-df8 --spec 8 --drafter dflash2  || bad=1
if [ $bad = 0 ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
