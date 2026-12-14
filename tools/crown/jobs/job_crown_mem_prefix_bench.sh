# CROWN CR-08 workload (gpuq job on esnixi): tools/crown/prefix_bench.py, reuse off / on pool off / on pool on, against the crown-mem engine
# (crown.env, hash-gated). TREE: the public Basalt source the repository context is cut from (staged in jobs/basalt-tree). SCALE, SPEC, MODES, TAG.
# The verdict is the bench's own (bench.json): pool on == pool off, reuse on == the pre-CR-08 engine's reuse on (REF_BENCH), every reuse-on vs
# reuse-off divergence a near-tie under the cold logits or a pre-CR-08 match, reuse and share counters from the engine's lines.
HERE=/var/lib/foxfire/crown/mem/jobs
. ${CROWN_ENV:-$HERE/crown.env}
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0
O=/var/lib/foxfire/crown/mem/prefix/${TAG:-bench}/$(basename $GPUQ_JOB_DIR); mkdir -p $O
echo fail > $GPUQ_JOB_DIR/verdict
got=$(sha256sum $CROWN_ENGINE/bin/basalt | cut -d" " -f1)
[ "$got" = "$CROWN_ENGINE_SHA256" ] || { echo "engine hash mismatch: $got" | tee $O/hash.txt; exit 2; }
echo "engine $CROWN_ENGINE sha256 $got spec ${SPEC:-native} scale ${SCALE:-1.0} modes ${MODES:-off,on_pool_off,on_pool_on}" | tee $O/hash.txt
$SERVE_PY/bin/python3 $HERE/prefix_bench.py --engine $CROWN_ENGINE --serve-py $SERVE_PY --pack $KVP --prof $PROF --spec ${SPEC:-native} \
  --tree ${TREE:-$HERE/basalt-tree} --scale ${SCALE:-1.0} --modes ${MODES:-off,on_pool_off,on_pool_on} \
  --ref-bench ${REF_BENCH:-/var/lib/foxfire/crown/mem/prefix/base626/20261211-190549-crown-mem-r7c-prefix-base626/run/bench.json} --out $O/run > $O/bench.out 2>&1
echo "bench exit $?"; grep -E "^MODE|^VERDICT|^\{" $O/bench.out
$SERVE_PY/bin/python3 - $O/run/bench.json > $GPUQ_JOB_DIR/verdict <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
print("pass" if d.get("verdict") == "pass" and set(d["modes"]) >= {"off", "on_pool_off", "on_pool_on"} else "fail")
PY
echo "job verdict: $(cat $GPUQ_JOB_DIR/verdict)"
exit 0
