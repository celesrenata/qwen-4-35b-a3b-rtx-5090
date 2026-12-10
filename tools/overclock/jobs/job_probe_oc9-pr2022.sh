. /var/lib/foxfire/nw01/scripts/env_nw01.sh
ENG=/nix/store/3hhczvb8b1fjj13iwsc82qzmj9zakvwl-basalt-qwen4-oc-pr2022-0.7.2
[ "$(sha256sum $ENG/bin/basalt | cut -d" " -f1)" = a68cde552c6bda7fe442df392183525b4d28d1d1701036d448e0b3e73061e2ad ] || { echo "engine hash differs" >&2; exit 2; }
OUT=/var/lib/foxfire/overclock/probe/oc9-pr2022; rm -rf $OUT; mkdir -p $OUT
sha256sum /var/lib/foxfire/packs-candidates/r0mkv-mtp1207/Qwen4-35B-A3B-NVFP4.r0mkv-mtp1207.basalt > $OUT/pack.sha256; echo $ENG > $OUT/engine.path
$SERVE_PY/bin/python3 /var/lib/foxfire/overclock/spec_probe2.py --engine $ENG --serve-py $SERVE_PY --pack /var/lib/foxfire/packs-candidates/r0mkv-mtp1207/Qwen4-35B-A3B-NVFP4.r0mkv-mtp1207.basalt --prof $PROF --out $OUT --modes mtp8,dflash8 --kinds text,code,tool --conc 1,2,4,6 --nreq 12 
rc=$?
if [ $rc = 0 ] && [ -s $OUT/probe.json ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
