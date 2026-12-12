# CROWN CR-03 diagnostic: the selective-FP32 arm (--indexer-repr e4m3 --indexer-fp32-layers 8,7,9) failed to start in cr03c-s0 (illegal memory access
# after "invalid argument" during the prompt-path warm-up).  Boots the release and the dbg engine with the selective flags (plain, then under
# compute-sanitizer memcheck) at the Stage 0 context, and the release engine with one FP32 layer (0) and with e4m3 alone as controls.
# Verdict: pass when every run was attempted and its server.out was captured; the boot outcomes are the measurement.
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
REL=/nix/store/s01d2vwnk7cj9sbi8fv9l87fyrvb1593-basalt-qwen4-crown-idx-0.7.2
DBG=/nix/store/yfh67inl2b9nv0pdkfigqczsg3a6ccf1-basalt-qwen4-crown-idx-dbg-0.7.2
KVP=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt
SAN=/nix/store/v1p0qx8lf90hhsacahl0842mk7rgy5mv-cuda13.3-cuda_sanitizer_api-13.3.75/bin/compute-sanitizer
O=/var/lib/foxfire/crown/idx/seldiag-$(basename $GPUQ_JOB_DIR); mkdir -p $O
echo fail > $GPUQ_JOB_DIR/verdict
reap() { for f in /proc/[0-9]*/environ; do p=${f#/proc/}; p=${p%/environ}; [ "$p" = $$ ] && continue
  tr '\0' '\n' < $f 2>/dev/null | grep -qx "GPUQ_JOB=$GPUQ_JOB" && kill -KILL $p 2>/dev/null; done; }
trap 'reap; exit 143' TERM INT
trap reap EXIT
export BASALT_QWEN4_PROMPT_WHOLE=1
boot() {   # name engine wrapper flags...
  local n=$1 e=$2 w=$3; shift 3
  mkdir -p $O/$n/home
  echo "$n $(sha256sum $e/bin/basalt | cut -d' ' -f1)" >> $O/hash.txt
  HOME=$O/$n/home setsid $w $e/bin/basalt serve $KVP --python $SERVE_PY/bin/python3 --port 18611 --max-context 149504 --max-running 1 --spec 0 --kv nvfp4 \
      --greedy --gpu 0 --vram-reserve-mib 1024 "$@" > $O/$n/server.out 2>&1 &
  local p=$! t=0 st=timeout
  while [ $t -lt 1200 ]; do
    if ! kill -0 $p 2>/dev/null; then st=exited; break; fi
    if curl -s -m 3 http://127.0.0.1:18611/v1/models | grep -q '"loaded"'; then st=loaded; break; fi
    sleep 2; t=$((t+2))
  done
  kill -INT -$p 2>/dev/null; sleep 5; kill -KILL -$p 2>/dev/null; wait $p 2>/dev/null
  pkill -KILL -f "port 18611" 2>/dev/null
  echo "$n $st ${t}s" | tee -a $O/summary.txt
  cp $O/$n/home/.cache/basalt/*/engine.log $O/$n/engine.log 2>/dev/null
}
SEL="--indexer-repr e4m3 --indexer-fp32-layers 8,7,9"
boot rel-e4m3 $REL "" --indexer-repr e4m3
boot rel-sel0 $REL "" --indexer-repr e4m3 --indexer-fp32-layers 0
boot rel-sel $REL "" $SEL
boot dbg-sel $DBG "" $SEL
boot rel-sel-san $REL "$SAN --tool memcheck --target-processes all --print-limit 40" $SEL
grep -m 60 -E "Invalid|========= +(at|by)|ERROR SUMMARY|Program hit" $O/rel-sel-san/server.out > $O/san_head.txt
cat $O/summary.txt; cat $O/san_head.txt | head -60
[ "$(wc -l < $O/summary.txt)" -ge 5 ] && echo pass > $GPUQ_JOB_DIR/verdict
exit 0
