#!/run/current-system/sw/bin/bash
# Session a1: teacher-forced fidelity, repo-text streams + 32K corpus group, int8 KV. R0 (also generates the fixed continuations), R0M-KV, R0 again (determinism).
. /var/lib/foxfire/r0mkv/scripts/env_r0mkv.sh; OUT=$R/out-a1; mkdir -p $OUT
python3 $SC/run_tf.py --tag R0   --pack $R0P --engine $FX --out $OUT --data $DATA --set tf,32K --gen-cont --cont $CONT --max-context 65536; echo "R0 rc=$?"
python3 $SC/run_tf.py --tag KV   --pack $KVP --engine $FX --out $OUT --data $DATA --set tf,32K --cont $CONT --max-context 65536; echo "KV rc=$?"
python3 $SC/run_tf.py --tag R0b  --pack $R0P --engine $FX --out $OUT --data $DATA --set tf,32K --cont $CONT --max-context 65536 --limit 12 --fv-per-cat 16; echo "R0b rc=$?"
