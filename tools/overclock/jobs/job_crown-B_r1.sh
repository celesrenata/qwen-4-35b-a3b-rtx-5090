. /var/lib/foxfire/nw01/scripts/env_nw01.sh
. /root/integ/tools/integrated/env.sh
R0D=/var/lib/foxfire/packs/qwen4-radixark-nvfp4-text-dflash2.basalt
MTP=/var/lib/foxfire/packs-candidates/r0mkv-mtp1207/Qwen4-35B-A3B-NVFP4.r0mkv-mtp1207.basalt
ENG=/nix/store/zx54v6mkgpkqd7l0br640ni8989qxcnm-basalt-qwen4-crown-rc-k8v5-0.7.2

[ "$(sha256sum $ENG/bin/basalt | cut -d" " -f1)" = 7ff2705fb42f298d84bdee155f89421a7b8f712403123a506ee8fc6a471c62c4 ] || { echo "engine hash differs" >&2; exit 2; }
[ "$(sha256sum /var/lib/foxfire/packs-candidates/crown-final/R0-dense-q8-dflash2.basalt | cut -d" " -f1)" = 28e5f8419d2d33c81317f5789a2bcec57a83b5e9c82a331c1cb1dee3d21b509a ] || { echo "pack hash differs" >&2; exit 2; }
OUT=/var/lib/foxfire/overclock/a01/r1/crown-B; rm -rf $OUT; mkdir -p $OUT; cd /root/integ
$PY /root/integ/tools/integrated/inkcmp/inkbench_d.py --arm crown-B --out $OUT --work /root/integ/ink/work/work-qwen4.jsonl.gz --plan /root/integ/ink/work/plan.json --passes 6:full --boot-engine $ENG --pack /var/lib/foxfire/packs-candidates/crown-final/R0-dense-q8-dflash2.basalt --spec 8 --drafter dflash2 "--server-extra=--kv k8v5"
rc=$?
sha256sum /var/lib/foxfire/packs-candidates/crown-final/R0-dense-q8-dflash2.basalt > $OUT/pack.sha256; echo $ENG > $OUT/engine.path; sha256sum $ENG/bin/basalt > $OUT/engine.sha256
nvidia-smi --query-gpu=memory.used,memory.total --format=csv,noheader >> $OUT/vram_after.txt
if [ $rc = 0 ] && [ -s $OUT/L6-full/responses.jsonl ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
