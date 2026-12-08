#!/run/current-system/sw/bin/bash
# Session e: attribution variants scored against R0 on the same streams and the same seeded corpus subset (cont-R0.json from session a1).
# usage: payload_variants.sh V1 V2 ...   (pack names below)
. /var/lib/foxfire/r0mkv/scripts/env_r0mkv.sh; OUT=$R/out-e; mkdir -p $OUT
declare -A N=([V1]=r0+dense_i8.v2 [V2]=r0+hc_fp8.v3 [V3]=r0+head_i8.v2 [V4]=r0+ple_iq4nl.v2)
for V in "$@"; do
  python3 $SC/run_tf.py --tag $V --pack $VAR/${N[$V]}.basalt --engine $FX --out $OUT --data $DATA --set tf,32K --subset toolcall:15,codeedit:10,needle:5 --cont $CONT --max-context 65536 --no-fv; echo "$V rc=$?"
done
