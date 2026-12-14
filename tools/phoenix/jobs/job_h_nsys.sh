# PHOENIX II section 5, step 2: kernel profile of one cold ~32K-token prompt read, deployed line (Rp) vs profile H, under
# Nsight Systems (cuda trace only, collection started after load and stopped after the reply). Also one unprofiled arm "Hcap"
# (H's capacity flags only: 262144x16, --kv-resident 20480, --kv-ram-pool-mib 49152; Rp's reserve, no profile, no env gates).
# Wrapper sets ARMS="label|FLAGS|ENV|PROFILE(0/1) ...". Output: per arm the engine's prompt lines and, profiled, nsys stats
# cuda_gpu_kern_sum. Verdict pass when every arm boots and every prompt has its engine line.
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
SP=/nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env
NSYS=/nix/store/3zhw2mh5w7jdfxsbrm12jk9ldwry6jlm-cuda13.3-nsight_systems-2026.1.3.425/target-linux-x64/nsys
E=/nix/store/x0rs6pki3cf8ysrdq3pw4y7xx4izwbvb-basalt-qwen4-crown-rc2-0.7.2; ES=549178402b3502e8d4b14c89157b93f59b97e69d930aad5a5883dc3ce88504ec
P=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt; PS=713ac2fbcf8e6a97d252fa55feba7a2c21fd347e4c315ddcbc547cddcd8f646c
O=/var/lib/foxfire/phoenix/hpf/nsys-$(basename $GPUQ_JOB_DIR); mkdir -p $O; echo fail > $GPUQ_JOB_DIR/verdict
[ "$(sha256sum $E/bin/basalt | cut -d" " -f1)" = $ES ] && [ "$(sha256sum $P | cut -d" " -f1)" = $PS ] || { echo hash | tee $O/hash.txt; exit 2; }
BAD=0
ask() {  # $1 = target tokens, $2 = nonce
  $SP/bin/python3 - "$1" "$2" <<'PY'
import hashlib, json, random, sys, urllib.request
n, nonce = int(sys.argv[1]), sys.argv[2]
r = random.Random(int(hashlib.sha256(nonce.encode()).hexdigest()[:8], 16))
w = ["alpha", "beta", "gamma", "delta", "kernel", "buffer", "socket", "stream", "token", "index", "shard", "queue", "cache", "frame", "node", "route"]
lines, total, i = [f"Session {nonce}."], 0, 0
while total < n * 2:
    s = f"Record {i}: " + " ".join(r.choice(w) + str(r.randrange(10000)) for _ in range(8)) + "."
    lines.append(s); total += len(s) + 1; i += 1
body = {"messages": [{"role": "user", "content": "\n".join(lines) + "\n\nHow many Records are listed above? Answer with a number only."}],
        "max_tokens": 8, "temperature": 0, "reasoning_effort": "none"}
req = urllib.request.Request("http://127.0.0.1:18596/v1/chat/completions", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
print(json.loads(urllib.request.urlopen(req, timeout=900).read()).get("usage"))
PY
}
for arm in $ARMS; do
  IFS='|' read -r L X V PR <<< "$arm"; X=${X//,/ }; V=${V//,/ }
  A=$O/$L; mkdir -p $A/home; echo "$L flags [$X] env [$V] profiled $PR" | tee $A/arm.txt
  CMD="$E/bin/basalt serve $P --python $SP/bin/python3 --port 18596 --kv nvfp4 --spec 8 --drafter dflash2 --greedy --gpu 0 $X"
  if [ "$PR" = 1 ]; then
    env BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_QSA_FP8_BUDGET_MULT=1 $V HOME=$A/home $NSYS launch --session-new=phx$L --trace=cuda $CMD > $A/server.out 2>&1 & PID=$!
  else
    env BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_QSA_FP8_BUDGET_MULT=1 $V HOME=$A/home $CMD > $A/server.out 2>&1 & PID=$!
  fi
  ok=0; for i in $(seq 1 500); do curl -s -m 2 http://127.0.0.1:18596/v1/models | grep -q '"loaded"' && { ok=1; break; }; kill -0 $PID 2>/dev/null || break; sleep 1; done
  if [ $ok = 1 ]; then
    ask 8000 "warm-$L-$(date +%s%N)" > $A/warm.txt 2>&1 || BAD=1; sleep 2
    [ "$PR" = 1 ] && $NSYS start --session=phx$L --output=$A/prof --force-overwrite=true > $A/nsys-start.txt 2>&1
    ask 32000 "p-$L-$(date +%s%N)" > $A/ask.txt 2>&1 || BAD=1; sleep 2
    [ "$PR" = 1 ] && { $NSYS stop --session=phx$L > $A/nsys-stop.txt 2>&1; sleep 5; }
  else BAD=1; fi
  pkill -INT -f "basalt serve $P --python $SP/bin/python3 --port 18596" ; for i in $(seq 1 40); do pgrep -f "port 18596" > /dev/null || break; sleep 1; done; pkill -9 -f "port 18596"
  [ "$PR" = 1 ] && $NSYS shutdown --session=phx$L > /dev/null 2>&1
  wait $PID 2>/dev/null
  grep -rhE "basalt serve: prompt [0-9]+ tokens" $A/home > $A/prompt_lines.txt
  [ "$(wc -l < $A/prompt_lines.txt)" -ge 2 ] || { echo "$L: prompt lines missing" >&2; BAD=1; }
  echo "$L:"; sed -E 's/.*prompt ([0-9]+) tokens = ([0-9]+) reused \+ ([0-9]+).* read in ([0-9.]+) ms \(([0-9.]+) tok\/s\).*/  read \3 in \4 ms, \5 tok\/s/' $A/prompt_lines.txt
  if [ "$PR" = 1 ]; then
    f=$(ls $A/prof*.nsys-rep 2>/dev/null | head -1)
    if [ -n "$f" ]; then $NSYS stats --report cuda_gpu_kern_sum --format csv --output $A/kern $f > /dev/null 2>&1; ls $A/kern* | head -2; else echo "$L: no report" >&2; BAD=1; fi
  fi
done
[ $BAD = 0 ] && echo pass > $GPUQ_JOB_DIR/verdict
exit 0
