#!/run/current-system/sw/bin/bash
# NW-01 smoke payload (inside session_nw01.sh: lock held, inkling2-rtx stopped, deadman armed).
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
OUT=$S/${NW_SESSION:-smoke}/result; mkdir -p $OUT
exec $SERVE_PY/bin/python3 $S/scripts/nw01_smoke.py --kv-pack $KVP --mt-pack $MTP --engine $ENGINE --serve-py $SERVE_PY --prof $PROF --data $DATA --out $OUT --max-context 16384
