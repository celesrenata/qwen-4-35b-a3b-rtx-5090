#!/run/current-system/sw/bin/bash
# Sessions b1/b2: corpus task answers (S1-20 client, transport gates, token identity exact) for control=R0 and candidate=R0M-KV, --spec 0, grading afterwards on the CPU.
# usage: payload_s120.sh 32K|128K [control|candidate]   (one arm per session keeps sessions under ~45 min)
. /var/lib/foxfire/r0mkv/scripts/env_r0mkv.sh; G=$1; OUT=$R/out-s120-$G; mkdir -p $OUT
if [ "$G" = 32K ]; then CTX=48128; KV=fp16; else CTX=149504; KV=nvfp4; fi
for ARM in ${2:-control candidate}; do
  [ $ARM = control ] && P=$R0P || P=$KVP
  python3 $SC/s1_20_client.py run --manifest $MANIFEST --archive $ARCHIVE --group $G --expect-manifest-sha256 $MSHA --arm $ARM --base-url http://127.0.0.1:18190 \
     --out $OUT/$ARM --token-identity exact --request-timeout 900 --ready-timeout 900 -- $FX/bin/basalt serve $P --python $SERVE_PY/bin/python3 --port 18190 \
     --max-context $CTX --spec 0 --prefill 256 --max-running 1 --gpu 0 --vram-reserve-mib 1024 --kv $KV; echo "$ARM rc=$?"
done
