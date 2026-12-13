# PHOENIX smoke boot: ENG/ESHA from the wrapper, R0M-KV pack, the production serving line (--prefill 8192), one greedy request.
# Exit 1 (job failed: dependent jobs are blocked) unless the server loads, the banner shows the line, and the reply is non-empty.
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_PYTHON_VERSIONS=any
SP=/nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env
O=/var/lib/foxfire/phoenix/smoke-$(basename $GPUQ_JOB_DIR); mkdir -p $O/home; echo fail > $GPUQ_JOB_DIR/verdict
[ "$(sha256sum $ENG/bin/basalt | cut -d" " -f1)" = "$ESHA" ] || { echo hash; exit 1; }
HOME=$O/home $ENG/bin/basalt serve $KVP --python $SP/bin/python3 --port 18599 --max-context 149504 --max-running 6 --spec 8 --kv nvfp4 --greedy --gpu 0 \
  --vram-reserve-mib 1024 --drafter dflash2 --prefill 8192 > $O/server.out 2>&1 & P=$!
ok=0; for i in $(seq 1 240); do curl -s -m 2 http://127.0.0.1:18599/v1/models | grep -q '"loaded"' && { ok=1; break; }; kill -0 $P 2>/dev/null || break; sleep 1; done
r=""; [ $ok = 1 ] && r=$(curl -s -m 120 http://127.0.0.1:18599/v1/chat/completions -H "Content-Type: application/json" -d '{"messages":[{"role":"user","content":"What is 17 times 3? Answer with the number only."}],"max_tokens":16,"temperature":0,"reasoning_effort":"none"}')
echo "$r" > $O/reply.json; kill -INT $P 2>/dev/null; sleep 8; kill -9 $P 2>/dev/null
grep -m1 "drafter=" $O/server.out; grep -iE "error" $O/server.out | head -5; echo "reply: $r" | cut -c1-300
[ $ok = 1 ] && echo "$r" | grep -q '"content"' && grep -q "drafter=dflash2" $O/server.out && { echo pass > $GPUQ_JOB_DIR/verdict; exit 0; }
exit 1
