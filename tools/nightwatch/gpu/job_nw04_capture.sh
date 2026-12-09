. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# NW-04 indexer capture, engine pi-nw04 (hash checked), R0M-KV pack, FP32 indexer, NVFP4 KV.
E4=/nix/store/7xmly56vs11gmxk5z0h88jqz7ffbylf8-basalt-qwen4-pi-nw04-0.7.0
[ "$(sha256sum $E4/bin/basalt | cut -d' ' -f1)" = 7a9955df99a0ff7a1ebbad80187b3a1a27da2d5eaf59839d16247a6477306e33 ] || { echo "engine hash differs" >&2; exit 2; }
OUT=/var/lib/foxfire/nw04/cap1; mkdir -p $OUT
$SERVE_PY/bin/python3 /var/lib/foxfire/nw01/scripts/nw04_capture_run.py --engine $E4 --pack $KVP --prof $PROF --data $DATA --out $OUT
n=$(ls $OUT/*/cap/idxcap-*.bin 2>/dev/null | wc -l)
echo "captures: $n"
if [ "$n" -gt 0 ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
