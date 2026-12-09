. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# ASCEND-07: live-model replay of the 181 tool-call tasks through the V2 agent loop with the execution-boundary guard, pack R0.
[ "$(sha256sum $ENGINE/bin/basalt | cut -d" " -f1)" = $ENGINE_BIN_SHA256 ] || { echo "engine hash differs" >&2; exit 2; }
OUT=/var/lib/foxfire/ascend/a07; mkdir -p $OUT
$SERVE_PY/bin/python3 /var/lib/foxfire/ascend/run_guarded_agent.py --tag R0 --out $OUT
rc=$?
if [ $rc = 0 ] && [ $(wc -l < $OUT/guarded-R0.jsonl) -ge 181 ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
