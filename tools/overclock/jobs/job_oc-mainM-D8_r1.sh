. /var/lib/foxfire/nw01/scripts/env_nw01.sh
. /root/integ/tools/integrated/env.sh
R0D=/var/lib/foxfire/packs/qwen4-radixark-nvfp4-text-dflash2.basalt
MTP=/var/lib/foxfire/packs-candidates/r0mkv-mtp1207/Qwen4-35B-A3B-NVFP4.r0mkv-mtp1207.basalt
ENG=/nix/store/mk9xgac9r4sb2wj8fjx5if9mv6p4ayqk-basalt-qwen4-oc-main-m-0.7.2
[ "$(sha256sum $ENG/bin/basalt | cut -d" " -f1)" = c0f08401bc0fe463999e6f6e296d9bc7adab346f752ca6aa9729ffb5db00f362 ] || { echo "engine hash differs" >&2; exit 2; }
OUT=/var/lib/foxfire/overclock/a01/r1/oc-mainM-D8; rm -rf $OUT; mkdir -p $OUT; cd /root/integ
$PY /root/integ/tools/integrated/inkcmp/inkbench_d.py --arm oc-mainM-D8 --out $OUT --work /root/integ/ink/work/work-qwen4.jsonl.gz --plan /root/integ/ink/work/plan.json --passes 6:full --boot-engine $ENG --pack $KVP --spec 8 --drafter dflash2 
rc=$?
sha256sum $KVP > $OUT/pack.sha256; echo $ENG > $OUT/engine.path; sha256sum $ENG/bin/basalt > $OUT/engine.sha256
nvidia-smi --query-gpu=memory.used,memory.total --format=csv,noheader >> $OUT/vram_after.txt
if [ $rc = 0 ] && [ -s $OUT/L6-full/responses.jsonl ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
