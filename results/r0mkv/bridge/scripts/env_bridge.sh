# FEAT-003 bridge environment (esnixi). R0, R0D and the MTP1207 pack are read only.
. /var/lib/foxfire/r0mkv/scripts/env_r0mkv.sh
BA=/nix/store/g4bxvj3bkaqc2b7m2hhn090jh9b8lji3-basalt-qwen4-up07-batch-a-0.7.0   # BATCH-A, bin sha256 12e78e2b... (CONVERGENCE WC-1 engine)
M1207P=$PK/qwen4-radixark-nvfp4-text.r0-mtp1207.basalt
PROF=$UP/data/profiles/qwen4exp-40x256.prof
TREE=$R/tree; BR=$R/bridge; PORT=18290; SEED=20260101
ENG=${BRIDGE_ENGINE:-$BA}
# cell NAME PACK KV CTX TARGET LEVELS MAXNEW SPEC MAXRUN REPEATS : one occupied-context burst cell, same client and flags as CONVERGENCE CV-GL-*
cell() {
  local N=$1 P=$2 KV=$3 CTX=$4 TGT=$5 LV=$6 MN=$7 SP=$8 MR=$9 RP=${10}; local O=$BR/$N; mkdir -p $O
  echo "== cell $N $(date -Is)"
  ( cd $TREE/tools/wildfire && timeout -k 30 1500 $SERVE_PY/bin/python3 occ_load.py --target-context $TGT --max-new $MN --base-url http://127.0.0.1:$PORT --out $O \
      --burst conc --levels $LV --repeats $RP --seed $SEED --workloads $TREE/results/wildfire/firebreak/workloads -- \
      $ENG/bin/basalt serve $P --python $SERVE_PY/bin/python3 --port $PORT --max-context $CTX --greedy --gpu 0 --vram-reserve-mib 1024 --eos-ids 248046,248044 \
      --spec $SP --kv $KV --max-running $MR --expert-profile $PROF > $O/client.log 2>&1 ); echo "$N rc=$? $(date -Is)"
  nvidia-smi --query-gpu=memory.used,memory.free --format=csv,noheader >> $O/vram-after.txt
  sleep 10
}
# bench NAME PACK KV DEPTHS TESTS [engine args...] : basalt-bench, matched to AFTERBURNER window.sh rc.sh
bench() {
  local N=$1 P=$2 KV=$3 DP=$4 T=$5; shift 5; local O=$BR/bench/$N; mkdir -p $O; echo "== bench $N $(date -Is)"
  local sel=(); [ -n "$DP" ] && sel+=(-p $DP); [ -n "$T" ] && sel+=(-t $T)
  timeout -k 30 1500 $UP/bin/basalt-bench --model $P --engine $ENG/bin/basalt "${sel[@]}" --seed 1 -r 1 -o json --logs $O/logs -- --kv $KV --max-context 262144 --max-running 1 --gpu 0 \
    --ple-io ram --expert-profile $PROF --prefill 16384 "$@" > $O/bench.json 2> $O/bench.err; echo "$N rc=$? $(date -Is)"
  nvidia-smi --query-gpu=memory.used,memory.free --format=csv,noheader >> $O/vram-after.txt; sleep 10
}
