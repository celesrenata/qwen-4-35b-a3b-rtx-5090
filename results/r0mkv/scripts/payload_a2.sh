#!/run/current-system/sw/bin/bash
# Session a2: teacher-forced fidelity on the 128K corpus group (int8 KV, context 262144).
. /var/lib/foxfire/r0mkv/scripts/env_r0mkv.sh; OUT=$R/out-a2; mkdir -p $OUT
python3 $SC/run_tf.py --tag R0  --pack $R0P --engine $FX --out $OUT --data $DATA --set 128K --gen-cont --cont $CONT; echo "R0 rc=$?"
python3 $SC/run_tf.py --tag KV  --pack $KVP --engine $FX --out $OUT --data $DATA --set 128K --cont $CONT; echo "KV rc=$?"
