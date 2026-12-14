# PHOENIX III attention capture: the main+W+dump engine (patch phoenix/main-attn-dump) with the production line, one
# long greedy request (qsa_ab_client's long-b prompt, about 29K tokens) and BASALT_PHX_ATTN_DUMP: every NVFP4 solo decode
# attention call site (graph-captured or not, up to 48) keeps its last execution's inputs and both kernels' outputs in a
# device arena, written out when the job touches DIR/trigger after the request. Wrapper sets ENG, ESHA. Verdict pass when the server loads and at least one capture holds every file.
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_QSA_FP8_BUDGET_MULT=1 BASALT_PYTHON_VERSIONS=any
SP=/nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env
P=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt; PS=713ac2fbcf8e6a97d252fa55feba7a2c21fd347e4c315ddcbc547cddcd8f646c
O=/var/lib/foxfire/phoenix/attn/cap-$(basename $GPUQ_JOB_DIR); mkdir -p $O/home $O/dump; echo fail > $GPUQ_JOB_DIR/verdict
[ "$(sha256sum $ENG/bin/basalt | cut -d" " -f1)" = "$ESHA" ] && [ "$(sha256sum $P | cut -d" " -f1)" = $PS ] || { echo hash; exit 2; }
export BASALT_PHX_ATTN_FIX=${FIX:-0} BASALT_PHX_ATTN_DUMP=$O/dump BASALT_PHX_ATTN_DUMP_N=${N:-40} BASALT_PHX_ATTN_DUMP_MINW=${MINW:-8000}
HOME=$O/home $ENG/bin/basalt serve $P --python $SP/bin/python3 --port 18594 --max-context 149504 --max-running 6 --spec 8 --kv nvfp4 --greedy --gpu 0 \
  --vram-reserve-mib ${RESERVE:-1024} --drafter dflash2 --prefill 8192 > $O/server.out 2>&1 & PID=$!
ok=0; for i in $(seq 1 300); do curl -s -m 2 http://127.0.0.1:18594/v1/models | grep -q '"loaded"' && { ok=1; break; }; kill -0 $PID 2>/dev/null || break; sleep 1; done
if [ $ok = 1 ]; then
  $SP/bin/python3 - <<'PY'
import json, urllib.request
src = open("/var/lib/foxfire/crown/basalt-tools-acc/tools/convert/convert.py").read().splitlines()
doc = "\n".join(src[:1900])
body = {"messages": [{"role": "user", "content": "Here is a program.\n\n```python\n" + doc + "\n```\n\nWhich function writes the int8 dense copy as the only copy of the projections, and which sections does it copy byte for byte? Quote its name exactly."}],
        "max_tokens": 64, "temperature": 0, "reasoning_effort": "none"}
req = urllib.request.Request("http://127.0.0.1:18594/v1/chat/completions", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
print(json.loads(urllib.request.urlopen(req, timeout=900).read()).get("usage"))
PY
  sleep 2; touch $O/dump/trigger; for i in $(seq 1 120); do [ -f $O/dump/done ] && break; sleep 1; done; cat $O/dump/done
fi
kill -INT $PID 2>/dev/null; for i in $(seq 1 30); do kill -0 $PID 2>/dev/null || break; sleep 1; done; kill -9 $PID 2>/dev/null
grep -rh "phx attn capture" $O/home | tail -3
n=$(ls -d $O/dump/slot*/ 2>/dev/null | wc -l); echo "captures: $n"; du -sh $O/dump
[ $ok = 1 ] && [ -f $O/dump/slot0/arena.bin ] && [ -f $O/dump/slot0/meta.json ] && echo pass > $GPUQ_JOB_DIR/verdict
exit 0
