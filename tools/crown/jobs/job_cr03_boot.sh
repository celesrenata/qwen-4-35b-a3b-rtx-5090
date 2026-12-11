# CROWN CR-03 boot and lifecycle smoke (gpuq job on esnixi): the crown-idx engine with every indexer representation in the resident, tiered (--kv-resident) and
# elastic (six sessions at 262,144 context, interleaved pooled rows) layouts, one retrieval question each (cr03_boot.py). Reads $HERE/cr03.env (CR03_ENGINE and its sha256).
# Verdict pass only when every planned run booted, shows its arm's own startup-line tokens and the engine's own `indexer-repr NAME: pooled key row N B` line with the
# formula's N, and the short prompts' slots are all answered right (the tiered 30K-token answers are recorded, not required).
HERE=${CR03_HERE:-/var/lib/foxfire/crown/idx/jobs}
. $HERE/cr03.env
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0
KVP=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt
O=/var/lib/foxfire/crown/idx/run-$(basename $GPUQ_JOB_DIR); mkdir -p $O
echo fail > $GPUQ_JOB_DIR/verdict
got=$(sha256sum $CR03_ENGINE/bin/basalt | cut -d" " -f1)
if [ "$got" != "$CR03_ENGINE_SHA256" ]; then echo "engine hash mismatch: $got != $CR03_ENGINE_SHA256" | tee $O/hash.txt; exit 2; fi
echo "engine $CR03_ENGINE sha256 $got" | tee $O/hash.txt
$SERVE_PY/bin/python3 /var/lib/foxfire/crown/idx/tools/cr03_boot.py --engine $CR03_ENGINE --serve-py $SERVE_PY --pack $KVP --out $O/boot > $O/boot.out 2> $O/boot.err
V=$(tail -1 $O/boot.out)
tail -5 $O/boot.err
cp $O/boot/boot.json $GPUQ_JOB_DIR/ 2>/dev/null
if [ "$V" = pass ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
echo "boot verdict: $V"
exit 0
