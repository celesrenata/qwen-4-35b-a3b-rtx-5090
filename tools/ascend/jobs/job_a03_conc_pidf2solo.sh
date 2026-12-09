. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# ASCEND-03: committed tokens per wall ms and latency distributions at concurrency 1/2/4/6, R0M-KV pack, spec 0 and DFlash2 depth 4/8.
ENG=/nix/store/d6vav58s7m7v19z32g27lshkmijgmibi-basalt-qwen4-pi-df2-solo-0.7.0
nix path-info --json $ENG | grep -q "sha256-mGb/E/uXQkYCi9o9mMN7f+Ez1MayT5zIV0l9B3hnTzs=" || { echo narHash >&2; exit 2; }
OUT=/var/lib/foxfire/ascend/a03/conc-pidf2solo; rm -rf $OUT; mkdir -p $OUT
$SERVE_PY/bin/python3 /var/lib/foxfire/ascend/spec_conc_probe.py --engine $ENG --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $OUT --modes spec0,dflash4,dflash8 --lines 160 --outs 64 --nreq 24
rc=$?
if [ $rc = 0 ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
