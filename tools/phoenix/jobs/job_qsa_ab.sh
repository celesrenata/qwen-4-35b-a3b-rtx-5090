# PHOENIX II QSA restoration A/B: boot each arm with the production serving line (R0M-KV line: --max-context 149504
# --max-running 6 --spec 8 --kv nvfp4 --greedy --vram-reserve-mib 1024 --drafter dflash2 --prefill 8192, PROMPT_WHOLE=1),
# send qsa_ab_client.py's frozen greedy requests one at a time, record the replies, the engine's own load lines and
# the card's memory after load; then compare every arm with the first.
# Wrapper sets ARMS="label|ENG|ESHA|PACK|PACKSHA[|EXTRA] ..." (first arm = reference; EXTRA: flags after the line, commas for spaces,
# e.g. --spec,0 - the engine takes the later value). Verdict pass when every arm's hashes match,
# its server loads with drafter=dflash2 and every request gets a reply; the comparisons are the measurement.
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_QSA_FP8_BUDGET_MULT=1 BASALT_PYTHON_VERSIONS=any
SP=/nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env
T=/var/lib/foxfire/phoenix/tools
O=/var/lib/foxfire/phoenix/qsa/ab-$(basename $GPUQ_JOB_DIR); mkdir -p $O; echo fail > $GPUQ_JOB_DIR/verdict
env | grep -E "^(BASALT|CUDA)_" | sort > $O/env.txt
bash $T/telemetry.sh start $O
BAD=0; FIRST=""
for arm in $ARMS; do
  IFS='|' read -r L E ES P PS X <<< "$arm"; X=${X//,/ }
  A=$O/$L; mkdir -p $A/home
  ge=$(sha256sum $E/bin/basalt | cut -d" " -f1); gp=$(sha256sum $P | cut -d" " -f1)
  echo "$L engine $E $ge pack $P $gp extra [$X]" | tee -a $O/hash.txt
  [ "$ge" = "$ES" ] && [ "$gp" = "$PS" ] || { echo "$L hash mismatch" | tee -a $O/hash.txt; BAD=1; continue; }
  HOME=$A/home $E/bin/basalt serve $P --python $SP/bin/python3 --port 18599 --max-context 149504 --max-running 6 --spec 8 --kv nvfp4 --greedy --gpu 0 \
    --vram-reserve-mib 1024 --drafter dflash2 --prefill 8192 $X > $A/server.out 2>&1 & PID=$!
  ok=0; for i in $(seq 1 300); do curl -s -m 2 http://127.0.0.1:18599/v1/models | grep -q '"loaded"' && { ok=1; break; }; kill -0 $PID 2>/dev/null || break; sleep 1; done
  nvidia-smi --query-gpu=memory.used,memory.total --format=csv,noheader > $A/vram.txt
  if [ $ok = 1 ]; then $SP/bin/python3 $T/qsa_ab_client.py --port 18599 --label $L --out $A/replies.json > $A/client.out 2>&1 || BAD=1; else BAD=1; fi
  nvidia-smi --query-gpu=memory.used --format=csv,noheader > $A/vram_after.txt
  kill -INT $PID 2>/dev/null; for i in $(seq 1 20); do kill -0 $PID 2>/dev/null || break; sleep 1; done; kill -9 $PID 2>/dev/null
  [[ "$X" == *"--spec 0"* ]] || grep -q "drafter=dflash2" $A/server.out || { echo "$L: no drafter=dflash2 banner" >&2; BAD=1; }
  grep -E "mixed dense forms|native projection matrices|dense_i8|drafter=" $A/server.out | head -8 > $A/load_lines.txt
  cat $A/client.out
  [ -z "$FIRST" ] && FIRST=$L || $SP/bin/python3 $T/qsa_ab_client.py --compare $O/$FIRST/replies.json $A/replies.json > $O/cmp-$FIRST-vs-$L.json
done
bash $T/telemetry.sh stop $O 2>/dev/null
for f in $O/cmp-*.json; do echo "$f: $(python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["identical"], "/", d["of"])' $f)"; done
[ $BAD = 0 ] && echo pass > $GPUQ_JOB_DIR/verdict
exit 0
