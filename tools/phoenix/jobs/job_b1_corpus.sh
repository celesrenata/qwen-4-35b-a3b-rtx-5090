# PHOENIX B1 factorial corpus run (docs/phoenix/ACCURACY_FACTORIAL.md). gpuq job on esnixi. Wrapper sets ARM (P00|P01|P02|P03) and RUN.
# Engine basalt-crown-rc-k8v5 for every arm (hash-gated); pack and --kv from the arm; flags of the CR-11 corpus line; telemetry once per second.
# Verdict pass when 185 responses exist and the engine's own server line shows spec=8, max-running=6 and the arm's kv.
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
. /root/integ/tools/integrated/env.sh
ENG=/nix/store/zx54v6mkgpkqd7l0br640ni8989qxcnm-basalt-qwen4-crown-rc-k8v5-0.7.2; ESHA=7ff2705fb42f298d84bdee155f89421a7b8f712403123a506ee8fc6a471c62c4
R0MKV=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt; R0MKV_SHA=713ac2fbcf8e6a97d252fa55feba7a2c21fd347e4c315ddcbc547cddcd8f646c
DENSE=/var/lib/foxfire/packs-candidates/crown-final/R0-dense-q8-dflash2.basalt; DENSE_SHA=28e5f8419d2d33c81317f5789a2bcec57a83b5e9c82a331c1cb1dee3d21b509a
case $ARM in
  P00) PK=$R0MKV; PS=$R0MKV_SHA; KV=nvfp4;; P01) PK=$R0MKV; PS=$R0MKV_SHA; KV=k8v5;;
  P02) PK=$DENSE; PS=$DENSE_SHA; KV=nvfp4;; P03) PK=$DENSE; PS=$DENSE_SHA; KV=k8v5;;
  *) echo "ARM?" >&2; exit 2;;
esac
T=/var/lib/foxfire/phoenix/tools
O=/var/lib/foxfire/phoenix/b1/$ARM-$RUN-$(basename $GPUQ_JOB_DIR); mkdir -p $O
echo fail > $GPUQ_JOB_DIR/verdict
ge=$(sha256sum $ENG/bin/basalt | cut -d" " -f1); gp=$(sha256sum $PK | cut -d" " -f1)
echo "engine $ENG sha256 $ge; pack $PK sha256 $gp; arm $ARM kv $KV run $RUN" | tee $O/hash.txt
[ "$ge" = $ESHA ] && [ "$gp" = $PS ] || { echo hash mismatch; exit 2; }
env | grep -E "^(BASALT|CUDA)_" | sort > $O/env.txt
bash $T/telemetry.sh start $O
cd /root/integ
$PY /root/integ/tools/integrated/inkcmp/inkbench_d.py --arm phx-$ARM --out $O --work /root/integ/ink/work/work-qwen4.jsonl.gz --plan /root/integ/ink/work/plan.json --passes 6:full \
  --boot-engine $ENG --pack $PK --spec 8 --drafter dflash2 "--server-extra=--kv $KV" > $O/inkbench.out 2>&1
bash $T/telemetry.sh stop $O > /dev/null
l=$(wc -l < $O/L6-full/responses.jsonl 2>/dev/null || echo 0)
ln=$(grep -h -m1 "drafter=" $O/server.stdout 2>/dev/null); echo "$ln" > $O/arm.txt
echo "responses $l; server: $ln"
[ "$l" = 185 ] && [[ "$ln" == *"spec=8"* ]] && [[ "$ln" == *"max-running=6"* ]] && [[ "$ln" == *"kv=$KV"* ]] && echo pass > $GPUQ_JOB_DIR/verdict
cat $O/telemetry_summary.json
echo "job verdict: $(cat $GPUQ_JOB_DIR/verdict)"
exit 0
