# CROWN CR-07 item 9(b) growth run (gpuq job on esnixi): tools/crown/mem_growth.py against the crown-mem engine (crown.env, hash-gated). SPEC=native|dflash8.
# Mixed ceilings 8x262,144 + 2x1,048,576, host K/V pool on; phases grow (4x100K, then 2x600K), shrink (8 short conversations), regrow (6x200K + 2x900K).
# Verdict from result.json: the engine's own ledger lines vs the usage the serve layer reported, 10,240 experts, no crash/overflow/pool-wait lines.
HERE=/var/lib/foxfire/crown/mem/jobs
. $HERE/crown.env
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0
O=/var/lib/foxfire/crown/mem/growth/$SPEC/$(basename $GPUQ_JOB_DIR); mkdir -p $O
echo fail > $GPUQ_JOB_DIR/verdict
got=$(sha256sum $CROWN_ENGINE/bin/basalt | cut -d" " -f1)
[ "$got" = "$CROWN_ENGINE_SHA256" ] || { echo "engine hash mismatch: $got" | tee $O/hash.txt; exit 2; }
echo "engine $CROWN_ENGINE sha256 $got spec $SPEC" | tee $O/hash.txt
$SERVE_PY/bin/python3 $HERE/mem_growth.py --engine $CROWN_ENGINE --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $O --spec $SPEC \
  --slot-contexts 262144x8,1048576x2 --kv-ram-pool-mib 28672 \
  --phases grow-a:4:100000,grow-b:2:600000,shrink:8:4000,regrow-a:6:200000,regrow-b:2:900000 > $O/stdout.txt 2>&1
echo "growth rc $?: $(grep ^RESULT $O/stdout.txt)"
$SERVE_PY/bin/python3 -c "import json,sys; d=json.load(open('$O/result.json')); print('pass' if d['status']=='pass' else 'fail')" > $GPUQ_JOB_DIR/verdict 2>/dev/null || echo fail > $GPUQ_JOB_DIR/verdict
echo "job verdict: $(cat $GPUQ_JOB_DIR/verdict)"
exit 0
