. /var/lib/foxfire/nw01/scripts/env_nw01.sh
. /root/integ/tools/integrated/env.sh
R0D=/var/lib/foxfire/packs/qwen4-radixark-nvfp4-text-dflash2.basalt
MTP=/var/lib/foxfire/packs-candidates/r0mkv-mtp1207/Qwen4-35B-A3B-NVFP4.r0mkv-mtp1207.basalt
ENG=/nix/store/v194nz660d5q8rr0n54mjynzx692b0i4-basalt-qwen4-oc-c072-0.7.2
[ "$(sha256sum $ENG/bin/basalt | cut -d" " -f1)" = 814827827d1889e85821b3e146cab959285d104c59d1de6257dde48285803200 ] || { echo "engine hash differs" >&2; exit 2; }
OUT=/var/lib/foxfire/overclock/a01/r1/oc-c072-D8-pauto; rm -rf $OUT; mkdir -p $OUT; cd /root/integ
$PY /root/integ/tools/integrated/inkcmp/inkbench_d.py --arm oc-c072-D8-pauto --out $OUT --work /root/integ/ink/work/work-qwen4.jsonl.gz --plan /root/integ/ink/work/plan.json --passes 6:full --boot-engine $ENG --pack $KVP --spec 8 --drafter dflash2 --server-extra "--prefill auto"
rc=$?
sha256sum $KVP > $OUT/pack.sha256; echo $ENG > $OUT/engine.path; sha256sum $ENG/bin/basalt > $OUT/engine.sha256
nvidia-smi --query-gpu=memory.used,memory.total --format=csv,noheader >> $OUT/vram_after.txt
if [ $rc = 0 ] && [ -s $OUT/L6-full/responses.jsonl ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
