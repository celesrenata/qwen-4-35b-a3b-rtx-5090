# PHOENIX Layer 5 engineering-capability suite (docs/phoenix/LAYER5_SUITE.md) against one or more arms booted with the
# production serving line (R0M-KV line, PROMPT_WHOLE=1). Wrapper sets SPLIT (dev|final) and ARMS="label|ENG|ESHA|PACK|PACKSHA ...".
# Verdict pass when every arm's hashes match, the server loads with drafter=dflash2 and run.py exits 0 with its summary.
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_QSA_FP8_BUDGET_MULT=1 BASALT_PYTHON_VERSIONS=any
SP=/nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env
L5=/var/lib/foxfire/phoenix/layer5
O=/var/lib/foxfire/phoenix/l5/${SPLIT:?}-$(basename $GPUQ_JOB_DIR); mkdir -p $O; echo fail > $GPUQ_JOB_DIR/verdict
bash /var/lib/foxfire/phoenix/tools/telemetry.sh start $O
BAD=0
for arm in $ARMS; do
  IFS='|' read -r L E ES P PS <<< "$arm"
  A=$O/$L; mkdir -p $A/home
  ge=$(sha256sum $E/bin/basalt | cut -d" " -f1); gp=$(sha256sum $P | cut -d" " -f1)
  echo "$L engine $E $ge pack $P $gp" | tee -a $O/hash.txt
  [ "$ge" = "$ES" ] && [ "$gp" = "$PS" ] || { echo "$L hash mismatch" | tee -a $O/hash.txt; BAD=1; continue; }
  HOME=$A/home $E/bin/basalt serve $P --python $SP/bin/python3 --port 18597 --max-context 149504 --max-running 6 --spec 8 --kv nvfp4 --greedy --gpu 0 \
    --vram-reserve-mib 1024 --drafter dflash2 --prefill 8192 > $A/server.out 2>&1 & PID=$!
  ok=0; for i in $(seq 1 300); do curl -s -m 2 http://127.0.0.1:18597/v1/models | grep -q '"loaded"' && { ok=1; break; }; kill -0 $PID 2>/dev/null || break; sleep 1; done
  if [ $ok = 1 ]; then
    python3 $L5/run.py --base-url http://127.0.0.1:18597/v1 --model qwen4 --split $SPLIT --out $A/run > $A/run.out 2>&1 || BAD=1
    tail -5 $A/run.out
  else BAD=1; fi
  kill -INT $PID 2>/dev/null; for i in $(seq 1 30); do kill -0 $PID 2>/dev/null || break; sleep 1; done; kill -9 $PID 2>/dev/null
  grep -q "drafter=dflash2" $A/server.out || { echo "$L: no drafter banner" >&2; BAD=1; }
done
bash /var/lib/foxfire/phoenix/tools/telemetry.sh stop $O 2>/dev/null
[ $BAD = 0 ] && echo pass > $GPUQ_JOB_DIR/verdict
exit 0
