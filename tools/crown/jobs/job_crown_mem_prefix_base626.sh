# CROWN CR-08 control: prefix_bench reuse off vs on (pool off) on the FEAT-002 engine (626c2b1a, no CR-08 patches): does a checkpoint
# resume change greedy text without CR-08? Measurement only: the bench's own bench.json is the evidence.
HERE=/var/lib/foxfire/crown/mem/jobs
. $HERE/crown.env
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0
E=/nix/store/66dgk7lbwcyszh5isk26c80rj5yvm50d-basalt-qwen4-crown-mem-0.7.2
O=/var/lib/foxfire/crown/mem/prefix/base626/$(basename $GPUQ_JOB_DIR); mkdir -p $O
echo fail > $GPUQ_JOB_DIR/verdict
got=$(sha256sum $E/bin/basalt | cut -d" " -f1); echo "engine $E sha256 $got" | tee $O/hash.txt
[ "$got" = 626c2b1aad4a2ab7d8e27df7af5f3eb52d852a1891ab16d076a9edb3abd59191 ] || exit 2
$SERVE_PY/bin/python3 $HERE/prefix_bench.py --engine $E --serve-py $SERVE_PY --pack $KVP --prof "$PROF" --tree $HERE/basalt-tree --modes off,on_pool_off --out $O/run > $O/bench.out 2>&1
grep -E "^MODE|^VERDICT|^\{" $O/bench.out
echo measured > $GPUQ_JOB_DIR/verdict
exit 0
