. /var/lib/foxfire/nw01/scripts/env_nw01.sh
. /root/integ/tools/integrated/env.sh
R0D=/var/lib/foxfire/packs/qwen4-radixark-nvfp4-text-dflash2.basalt
MTP=/var/lib/foxfire/packs-candidates/r0mkv-mtp1207/Qwen4-35B-A3B-NVFP4.r0mkv-mtp1207.basalt
ENG=/nix/store/xn2ar3k00xdwj3ys2rwvc3jl144xmd4s-basalt-qwen4-oc-cwhn-0.7.2
export BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_HC_UP_Q8=0 BASALT_QWEN4_NATIVE_WINDOW_ROWS=1
[ "$(sha256sum $ENG/bin/basalt | cut -d" " -f1)" = 75e21f97eb7ac645d26b51e171c3973a2121174a94ecfaf1fb49a9b2ffcbefdd ] || { echo "engine hash differs" >&2; exit 2; }
OUT=/var/lib/foxfire/overclock/a01/r1/oc6-nwr-A; rm -rf $OUT; mkdir -p $OUT; cd /root/integ
$PY /root/integ/tools/integrated/inkcmp/inkbench_d.py --arm oc6-nwr-A --out $OUT --work /root/integ/ink/work/work-qwen4.jsonl.gz --plan /root/integ/ink/work/plan.json --passes 6:full --boot-engine $ENG --pack $KVP --spec 0 --drafter dflash2 
rc=$?
sha256sum $KVP > $OUT/pack.sha256; echo $ENG > $OUT/engine.path; sha256sum $ENG/bin/basalt > $OUT/engine.sha256
nvidia-smi --query-gpu=memory.used,memory.total --format=csv,noheader >> $OUT/vram_after.txt
if [ $rc = 0 ] && [ -s $OUT/L6-full/responses.jsonl ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
