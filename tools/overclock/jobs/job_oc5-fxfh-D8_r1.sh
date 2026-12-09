. /var/lib/foxfire/nw01/scripts/env_nw01.sh
. /root/integ/tools/integrated/env.sh
R0D=/var/lib/foxfire/packs/qwen4-radixark-nvfp4-text-dflash2.basalt
MTP=/var/lib/foxfire/packs-candidates/r0mkv-mtp1207/Qwen4-35B-A3B-NVFP4.r0mkv-mtp1207.basalt
ENG=/nix/store/gydk3mv7a0qn8fqbvjj95x2mdlcnrpmw-basalt-qwen4-oc-foldx-0.7.2
export BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_HC_UP_Q8=1
[ "$(sha256sum $ENG/bin/basalt | cut -d" " -f1)" = 1a104eb08a4c69fe819efa4dfbfa25fb7d9e5d137e6fc9458616191bd55aae9c ] || { echo "engine hash differs" >&2; exit 2; }
OUT=/var/lib/foxfire/overclock/a01/r1/oc5-fxfh-D8; rm -rf $OUT; mkdir -p $OUT; cd /root/integ
$PY /root/integ/tools/integrated/inkcmp/inkbench_d.py --arm oc5-fxfh-D8 --out $OUT --work /root/integ/ink/work/work-qwen4.jsonl.gz --plan /root/integ/ink/work/plan.json --passes 6:full --boot-engine $ENG --pack $KVP --spec 8 --drafter dflash2 --server-extra "--exp gdn_fold=1"
rc=$?
sha256sum $KVP > $OUT/pack.sha256; echo $ENG > $OUT/engine.path; sha256sum $ENG/bin/basalt > $OUT/engine.sha256
nvidia-smi --query-gpu=memory.used,memory.total --format=csv,noheader >> $OUT/vram_after.txt
if [ $rc = 0 ] && [ -s $OUT/L6-full/responses.jsonl ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
