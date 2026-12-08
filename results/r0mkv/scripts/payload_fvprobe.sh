#!/run/current-system/sw/bin/bash
# Short probe (first GPU use): does the engine accept score_top=248320? Also boots both packs on the FOXFIRE engine.
. /var/lib/foxfire/r0mkv/scripts/env_r0mkv.sh; OUT=$R/out-probe; mkdir -p $OUT
python3 $SC/run_tf.py --tag R0 --pack $R0P --engine $FX --out $OUT --data $DATA --set tf --probe-fv --max-context 65536; echo "R0 probe rc=$?"
python3 $SC/run_tf.py --tag KV --pack $KVP --engine $FX --out $OUT --data $DATA --set tf --probe-fv --max-context 65536; echo "KV probe rc=$?"
