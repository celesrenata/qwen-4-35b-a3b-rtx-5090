#!/run/current-system/sw/bin/bash
# Repeat 2 of the R0-pass / R0M-KV-fail cases (gate section 1: critical tool-call regression needs two repeats on both packs). usage: payload_rep.sh GROUP MANIFEST TAG
. /var/lib/foxfire/r0mkv/scripts/env_r0mkv.sh; G=$1; M=$2; OUT=$R/out-rep-$3; mkdir -p $OUT
if [ "$G" = 32K ]; then CTX=48128; KV=fp16; else CTX=149504; KV=nvfp4; fi
for ARM in control candidate; do
  [ $ARM = control ] && P=$R0P || P=$KVP
  python3 $SC/s1_20_client.py run --manifest $M --archive $ARCHIVE --group $G --arm $ARM --base-url http://127.0.0.1:18190 \
     --out $OUT/$ARM --token-identity exact --request-timeout 900 --ready-timeout 900 -- $FX/bin/basalt serve $P --python $SERVE_PY/bin/python3 --port 18190 \
     --max-context $CTX --spec 0 --prefill 256 --max-running 1 --gpu 0 --vram-reserve-mib 1024 --kv $KV; echo "$ARM rc=$?"
done
