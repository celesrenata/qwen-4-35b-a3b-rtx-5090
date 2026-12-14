# sourced by every HAWKEYE3 session command line (esnixi, root)
export PATH=/run/current-system/sw/bin:/run/wrappers/bin:$PATH
export LD_LIBRARY_PATH=/run/opengl-driver/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}
export CUDA_MODULE_LOADING=LAZY CUDA_VISIBLE_DEVICES=0 PYTHONDONTWRITEBYTECODE=1
export HOME=/root/hawkeye3/home XDG_CACHE_HOME=/root/hawkeye3/home/.cache TMPDIR=/root/hawkeye3/tmp; mkdir -p "$HOME" "$TMPDIR"
export ENG=/nix/store/gf3xv41lv97kymnzcyswp33hcac0q947-basalt-qwen4-up07-hawkeye3-0.7.0
export PY=/nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env/bin/python3
export PACK=/var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt
export P=/root/hawkeye3/tools/wildfire/neutral_needle_probe.py O=/root/hawkeye3/nn1 U=http://127.0.0.1:18190
# server command (CTX placeholder is replaced by the probe: target + 2048); arm B/C append --indexer-fp8
export SRV_A="$ENG/bin/basalt serve $PACK --python $PY --port 18190 --max-context {CTX} --max-running 1 --spec 0 --kv nvfp4 --greedy --gpu 0"
export SRV_B="$SRV_A --indexer-fp8"
export SRV_A6="${SRV_A//--max-running 1/--max-running 6}" SRV_B6="${SRV_B//--max-running 1/--max-running 6}"
