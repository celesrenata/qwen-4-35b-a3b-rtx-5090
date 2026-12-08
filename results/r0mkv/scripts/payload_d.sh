#!/run/current-system/sw/bin/bash
# Session d: isolation and rollback, R0M-KV and R0, INT8 and NVFP4 KV.
. /var/lib/foxfire/r0mkv/scripts/env_r0mkv.sh; OUT=$R/out-d; mkdir -p $OUT
for KV in int8 nvfp4; do for T in KV R0; do
  [ $T = KV ] && P=$KVP || P=$R0P
  python3 $SC/isolation_rollback.py --tag $T --pack $P --engine $FX --out $OUT --kv $KV --serve-py $SERVE_PY; echo "$T $KV rc=$?"
done; done
