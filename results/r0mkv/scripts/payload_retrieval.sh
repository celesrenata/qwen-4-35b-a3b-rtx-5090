#!/run/current-system/sw/bin/bash
# Session c / c2: retrieval cells 64K/128K/256K x depth 10/50/90 x 3 needles x 2 repeats, int8 KV, one pack per session (<45 min).
# usage: payload_retrieval.sh [KVMODE] [R0|KV]   (default pack R0)
. /var/lib/foxfire/r0mkv/scripts/env_r0mkv.sh; KV=${1:-int8}; T=${2:-R0}; OUT=$R/out-c-$KV; mkdir -p $OUT
# The first R0 run (session c) used 64 new tokens, which cut answers off inside <think>; it is kept as out-c-int8/R0-max64 and R0 is rerun first.
[ $T = KV ] && [ -d $OUT/R0 ] && ! grep -q max_new $OUT/R0/retrieval.json && mv $OUT/R0 $OUT/R0-max64 && T="R0 KV"
for t in $T; do
  [ $t = R0 ] && P=$R0P || P=$KVP
  python3 $SC/run_retrieval.py --tag $t --pack $P --engine $FX --out $OUT --data $DATA --kv $KV; echo "$t rc=$?"
done
