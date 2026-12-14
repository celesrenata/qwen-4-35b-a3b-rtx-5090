# PHOENIX II section 5: where profile H's prompt-read rate goes. One-factor arms on the deployed rc2 engine and R0M-KV:
# each arm boots `--kv nvfp4 --spec 8 --drafter dflash2 --greedy --gpu 0` plus its own flags, reads cold unique prompts of
# about 8K, 32K and 100K tokens (cr14_stream.py's filler text, max_tokens 8, two repeats of the first two), and the rate is
# the engine's own "basalt serve: prompt ... read in ... ms (... tok/s)" line. Wrapper sets ARMS="label|FLAGS|ENV ..."
# (commas for spaces in FLAGS and ENV). Verdict pass when every arm boots and every prompt has its engine line.
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
SP=/nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env
E=/nix/store/x0rs6pki3cf8ysrdq3pw4y7xx4izwbvb-basalt-qwen4-crown-rc2-0.7.2; ES=549178402b3502e8d4b14c89157b93f59b97e69d930aad5a5883dc3ce88504ec
P=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt; PS=713ac2fbcf8e6a97d252fa55feba7a2c21fd347e4c315ddcbc547cddcd8f646c
O=/var/lib/foxfire/phoenix/hpf/$(basename $GPUQ_JOB_DIR); mkdir -p $O; echo fail > $GPUQ_JOB_DIR/verdict
[ "$(sha256sum $E/bin/basalt | cut -d" " -f1)" = $ES ] && [ "$(sha256sum $P | cut -d" " -f1)" = $PS ] || { echo hash | tee $O/hash.txt; exit 2; }
bash /var/lib/foxfire/phoenix/tools/telemetry.sh start $O
BAD=0
for arm in $ARMS; do
  IFS='|' read -r L X V <<< "$arm"; X=${X//,/ }; V=${V//,/ }
  A=$O/$L; mkdir -p $A/home
  echo "$L flags [$X] env [$V]" | tee $A/arm.txt
  env BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_QSA_FP8_BUDGET_MULT=1 $V HOME=$A/home $E/bin/basalt serve $P --python $SP/bin/python3 --port 18598 \
    --kv nvfp4 --spec 8 --drafter dflash2 --greedy --gpu 0 $X > $A/server.out 2>&1 & PID=$!
  ok=0; for i in $(seq 1 400); do curl -s -m 2 http://127.0.0.1:18598/v1/models | grep -q '"loaded"' && { ok=1; break; }; kill -0 $PID 2>/dev/null || break; sleep 1; done
  if [ $ok = 1 ]; then
    $SP/bin/python3 - $A <<'PY' || BAD=1
import hashlib, json, random, sys, time, urllib.request
A = sys.argv[1]
def filler(n, nonce):
    r = random.Random(int(hashlib.sha256(nonce.encode()).hexdigest()[:8], 16))
    w = ["alpha", "beta", "gamma", "delta", "kernel", "buffer", "socket", "stream", "token", "index", "shard", "queue", "cache", "frame", "node", "route"]
    lines, total, i = [f"Session {nonce}."], 0, 0
    while total < n * 2:
        s = f"Record {i}: " + " ".join(r.choice(w) + str(r.randrange(10000)) for _ in range(8)) + "."
        lines.append(s); total += len(s) + 1; i += 1
    return "\n".join(lines)
rows = []
for n, reps in ((8000, 2), (32000, 2), (100000, 1)):
    for rep in range(reps):
        body = {"messages": [{"role": "user", "content": filler(n, f"{n}-{rep}-{time.time()}") + "\n\nHow many Records are listed above? Answer with a number only."}],
                "max_tokens": 8, "temperature": 0, "reasoning_effort": "none"}
        t0 = time.time()
        req = urllib.request.Request("http://127.0.0.1:18598/v1/chat/completions", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
        u = json.loads(urllib.request.urlopen(req, timeout=900).read()).get("usage")
        rows.append({"target": n, "rep": rep, "usage": u, "wall_s": round(time.time() - t0, 3)}); time.sleep(1.5)
json.dump(rows, open(A + "/client.json", "w"), indent=1)
PY
  else BAD=1; fi
  nvidia-smi --query-gpu=memory.used --format=csv,noheader > $A/vram.txt
  kill -INT $PID 2>/dev/null; for i in $(seq 1 30); do kill -0 $PID 2>/dev/null || break; sleep 1; done; kill -9 $PID 2>/dev/null
  grep -E "basalt serve: prompt [0-9]+ tokens" $A/server.out > $A/prompt_lines.txt
  n=$(wc -l < $A/prompt_lines.txt); [ "$n" -ge 5 ] || { echo "$L: $n prompt lines" >&2; BAD=1; }
  echo "$L:"; sed -E 's/.*prompt ([0-9]+) tokens = ([0-9]+) reused \+ ([0-9]+).* read in ([0-9.]+) ms \(([0-9.]+) tok\/s\).*/  prompt \1 read \3 \4 ms \5 tok\/s/' $A/prompt_lines.txt
done
bash /var/lib/foxfire/phoenix/tools/telemetry.sh stop $O 2>/dev/null
[ $BAD = 0 ] && echo pass > $GPUQ_JOB_DIR/verdict
exit 0
