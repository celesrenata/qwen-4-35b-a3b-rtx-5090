. /var/lib/foxfire/nw01/scripts/env_nw01.sh
. /root/integ/tools/integrated/env.sh
R0D=/var/lib/foxfire/packs/qwen4-radixark-nvfp4-text-dflash2.basalt
MTP=/var/lib/foxfire/packs-candidates/r0mkv-mtp1207/Qwen4-35B-A3B-NVFP4.r0mkv-mtp1207.basalt
ENG=/nix/store/a28a987wqbh3s6m609a4cnnxlkcwak1d-basalt-qwen4-as04-0.7.2
export BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0
[ "$(sha256sum $ENG/bin/basalt | cut -d" " -f1)" = 102da19f1467cd9dd3ad4cdb87a8a9c47a08c99b20145c6700e96b33d0e963eb ] || { echo "engine hash differs" >&2; exit 2; }
OUT=/var/lib/foxfire/aftershock/a06/r3/a06-E700-D8; rm -rf $OUT; mkdir -p $OUT; cd /root/integ
$PY /root/integ/tools/integrated/inkcmp/inkbench_d.py --arm a06-E700-D8 --out $OUT --work /root/integ/ink/work/work-qwen4.jsonl.gz --plan /root/integ/ink/work/plan.json --passes 6:full --boot-engine $ENG --pack $KVP --spec 8 --drafter dflash2 "--server-extra=--vram-reserve-mib 700"
rc=$?
sha256sum $KVP > $OUT/pack.sha256; echo $ENG > $OUT/engine.path; sha256sum $ENG/bin/basalt > $OUT/engine.sha256
nvidia-smi --query-gpu=memory.used,memory.total --format=csv,noheader >> $OUT/vram_after.txt
if [ $rc = 0 ] && [ -s $OUT/L6-full/responses.jsonl ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
