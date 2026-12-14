# PHOENIX II QSA restoration cost profile: Nsight Systems (cuda trace) kernel summaries per arm for (a) one cold ~32K-token
# prompt read and (b) four concurrent 256-token greedy prose decodes (the aggregate-4 point of the stream probe), each in its
# own collection window. Arms booted with the production line. Wrapper sets ARMS="label|ENG|ESHA|PACK|PACKSHA ...".
# Verdict pass when every arm boots, both phases reply and both reports exist.
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_QSA_FP8_BUDGET_MULT=1
SP=/nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env
NSYS=/nix/store/3zhw2mh5w7jdfxsbrm12jk9ldwry6jlm-cuda13.3-nsight_systems-2026.1.3.425/target-linux-x64/nsys
O=/var/lib/foxfire/phoenix/qsa/nsys-$(basename $GPUQ_JOB_DIR); mkdir -p $O; echo fail > $GPUQ_JOB_DIR/verdict
BAD=0
cli() {  # $1 = mode (prompt|agg4), $2 = nonce
  $SP/bin/python3 - "$1" "$2" <<'PY'
import concurrent.futures as cf, hashlib, json, random, sys, urllib.request
mode, nonce = sys.argv[1], sys.argv[2]
def post(msgs, mt):
    body = {"messages": msgs, "max_tokens": mt, "temperature": 0, "reasoning_effort": "none"}
    req = urllib.request.Request("http://127.0.0.1:18595/v1/chat/completions", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=900).read()).get("usage")
if mode == "prompt":
    r = random.Random(int(hashlib.sha256(nonce.encode()).hexdigest()[:8], 16))
    w = ["alpha", "beta", "gamma", "delta", "kernel", "buffer", "socket", "stream", "token", "index", "shard", "queue", "cache", "frame", "node", "route"]
    lines, total, i = [f"Session {nonce}."], 0, 0
    while total < 64000:
        s = f"Record {i}: " + " ".join(r.choice(w) + str(r.randrange(10000)) for _ in range(8)) + "."
        lines.append(s); total += len(s) + 1; i += 1
    print(post([{"role": "user", "content": "\n".join(lines) + "\n\nHow many Records are listed above? Answer with a number only."}], 8))
else:
    topics = ["the history of lighthouses", "how bread rises", "why the sky is blue", "the life of honeybees"]
    with cf.ThreadPoolExecutor(4) as ex:
        print(list(ex.map(lambda t: post([{"role": "user", "content": f"({nonce}) Write a long, flowing essay about {t}."}], 256), topics)))
PY
}
for arm in $ARMS; do
  IFS='|' read -r L E ES P PS <<< "$arm"
  A=$O/$L; mkdir -p $A/home
  ge=$(sha256sum $E/bin/basalt | cut -d" " -f1); gp=$(sha256sum $P | cut -d" " -f1); echo "$L engine $E $ge pack $P $gp" | tee -a $O/hash.txt
  [ "$ge" = "$ES" ] && [ "$gp" = "$PS" ] || { echo "$L hash mismatch"; BAD=1; continue; }
  HOME=$A/home $NSYS launch --session-new=q$L --trace=cuda $E/bin/basalt serve $P --python $SP/bin/python3 --port 18595 --max-context 149504 --max-running 6 \
    --spec 8 --kv nvfp4 --greedy --gpu 0 --vram-reserve-mib 1024 --drafter dflash2 --prefill 8192 > $A/server.out 2>&1 & PID=$!
  ok=0; for i in $(seq 1 500); do curl -s -m 2 http://127.0.0.1:18595/v1/models | grep -q '"loaded"' && { ok=1; break; }; kill -0 $PID 2>/dev/null || break; sleep 1; done
  if [ $ok = 1 ]; then
    cli agg4 warm > $A/warm.txt 2>&1 || BAD=1
    for ph in prompt agg4; do
      $NSYS start --session=q$L --output=$A/$ph --force-overwrite=true > $A/nsys-$ph.txt 2>&1
      cli $ph "$ph-$L-$(date +%s%N)" > $A/$ph.txt 2>&1 || BAD=1
      $NSYS stop --session=q$L >> $A/nsys-$ph.txt 2>&1; sleep 3
    done
  else BAD=1; fi
  pkill -INT -f "port 18595"; for i in $(seq 1 40); do pgrep -f "port 18595" > /dev/null || break; sleep 1; done; pkill -9 -f "port 18595"
  $NSYS shutdown --session=q$L > /dev/null 2>&1; wait $PID 2>/dev/null
  for ph in prompt agg4; do
    f=$(ls $A/$ph*.nsys-rep 2>/dev/null | head -1)
    [ -n "$f" ] && $NSYS stats --report cuda_gpu_kern_sum --format csv --output $A/kern-$ph $f > /dev/null 2>&1 || { echo "$L $ph: no report"; BAD=1; }
  done
  grep -rhE "basalt serve: prompt [0-9]+ tokens" $A/home | tail -6 > $A/prompt_lines.txt; cat $A/prompt_lines.txt | cut -c1-200
done
[ $BAD = 0 ] && echo pass > $GPUQ_JOB_DIR/verdict
exit 0
