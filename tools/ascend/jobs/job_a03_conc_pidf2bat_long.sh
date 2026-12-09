. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# ASCEND-03: committed tokens per wall ms and latency distributions at concurrency 1/2/4/6, R0M-KV pack, spec 0 and DFlash2 depth 4/8.
ENG=/nix/store/108yyhb7vh9qhvhnk7rkwzi41ksc73zw-basalt-qwen4-pi-df2-batched-0.7.0
nix path-info --json $ENG | grep -q "sha256-m6piJw+NpXBJt6Rt9dH3FZWT+O8S7YagrxFALOe5bqA=" || { echo narHash >&2; exit 2; }
OUT=/var/lib/foxfire/ascend/a03/conc-pidf2bat-long; rm -rf $OUT; mkdir -p $OUT
$SERVE_PY/bin/python3 /var/lib/foxfire/ascend/spec_conc_probe.py --engine $ENG --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $OUT --modes dflash8 --lines 160 --outs 64 --nreq 120 --conc 2,4
rc=$?
if [ $rc = 0 ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
