#!/run/current-system/sw/bin/bash
# usage: payload_bench.sh prefill|mtp   single-stream prefill (16K/32K/64K) plus decode fixtures; MTP depth sweep with the three drafters
. /var/lib/foxfire/r0mkv/bridge/scripts/env_bridge.sh
case $1 in
 prefill) for T in R0 KV; do [ $T = R0 ] && P=$R0P || P=$KVP; for KV in nvfp4 int8; do bench $T-$KV-prefill $P $KV 16384,32768,65536 conv,struct,prose; done; done;;
 mtp) for D in 4 8; do bench R0-nvfp4-spec$D $R0P nvfp4 "" conv,struct,prose --spec $D; bench KV-nvfp4-spec$D $KVP nvfp4 "" conv,struct,prose --spec $D; bench M1207-nvfp4-spec$D $M1207P nvfp4 "" conv,struct,prose --spec $D; done;;
esac
