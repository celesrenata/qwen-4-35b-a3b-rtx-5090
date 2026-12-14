#!/run/current-system/sw/bin/bash
# usage: payload_cells.sh R0|KV|probe [cellname ...]   (default: all cells of the pack)
. /var/lib/foxfire/r0mkv/bridge/scripts/env_bridge.sh
T=$1; shift
if [ $T = probe ]; then   # does the BATCH-A engine boot R0M-KV (hc_fp8)? 16K, nvfp4, 1 and 2 sessions, 1 repeat
  cell probe-KV-16k-nvfp4 $KVP nvfp4 20480 16384 1,2 256 0 6 1; exit 0
fi
[ $T = R0 ] && P=$R0P || P=$KVP; W=${*:-d16n d16i d64n d64i s16n m128n}
for c in $W; do case $c in
  d16n) cell $T-d16-nvfp4 $P nvfp4 20480 16384 1,2,4,6 768 0 6 2;;
  d16i) cell $T-d16-int8  $P int8  20480 16384 1,2,4,6 768 0 6 2;;
  d64n) cell $T-d64-nvfp4 $P nvfp4 69632 65536 1,4,6 2048 0 6 2;;
  d64i) cell $T-d64-int8  $P int8  69632 65536 1,4,6 2048 0 6 2;;
  s16n) cell $T-s16-nvfp4-spec2 $P nvfp4 20480 16384 1,2 768 2 6 2;;
  m128n) cell $T-d128-nvfp4 $P nvfp4 133120 129024 1,2 1024 0 2 2;;
esac; done
