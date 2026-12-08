#!/run/current-system/sw/bin/bash
# Session a3 (labelled supplementary analysis, not a gate input): continuations generated greedily by R0M-KV on the 32K group, scored by both packs.
# Averaging with a1 (R0-generated continuations) cancels the self-generation bias of teacher forcing on one pack's own greedy output.
. /var/lib/foxfire/r0mkv/scripts/env_r0mkv.sh; OUT=$R/out-a3; mkdir -p $OUT; CK=$R/data/cont-KV.json
python3 $SC/run_tf.py --tag KV --pack $KVP --engine $FX --out $OUT --data $DATA --set 32K --gen-cont --cont $CK --max-context 65536 --no-fv; echo "KV rc=$?"
python3 $SC/run_tf.py --tag R0 --pack $R0P --engine $FX --out $OUT --data $DATA --set 32K --cont $CK --max-context 65536 --no-fv; echo "R0 rc=$?"
