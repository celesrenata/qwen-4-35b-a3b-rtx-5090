#!/run/current-system/sw/bin/bash
# Session c: retrieval cells 64K/128K/256K x depth 10/50/90 x 3 needles x 2 repeats, R0 then R0M-KV, int8 KV. usage: payload_retrieval.sh [KVMODE]
. /var/lib/foxfire/r0mkv/scripts/env_r0mkv.sh; KV=${1:-int8}; OUT=$R/out-c-$KV; mkdir -p $OUT
python3 $SC/run_retrieval.py --tag R0 --pack $R0P --engine $FX --out $OUT --data $DATA --kv $KV; echo "R0 rc=$?"
python3 $SC/run_retrieval.py --tag KV --pack $KVP --engine $FX --out $OUT --data $DATA --kv $KV; echo "KV rc=$?"
