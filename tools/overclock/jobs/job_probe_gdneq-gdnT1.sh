. /var/lib/foxfire/nw01/scripts/env_nw01.sh
ENG=/nix/store/b6dc82a3jj955p60gih95qdfhranj8xl-basalt-qwen4-oc-gdn-t1-0.7.2
[ "$(sha256sum $ENG/bin/basalt | cut -d" " -f1)" = 6665214a01b63e533ebb912619d7cc9b90eae573d9e95afb500024d12a22c963 ] || { echo "engine hash differs" >&2; exit 2; }
OUT=/var/lib/foxfire/overclock/probe/gdneq-gdnT1; rm -rf $OUT; mkdir -p $OUT
sha256sum /var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt > $OUT/pack.sha256; echo $ENG > $OUT/engine.path
$SERVE_PY/bin/python3 /var/lib/foxfire/overclock/spec_probe2.py --engine $ENG --serve-py $SERVE_PY --pack /var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt --prof $PROF --out $OUT --modes spec0 --kinds text,code,json --conc 1,6 --nreq 8 
rc=$?
if [ $rc = 0 ] && [ -s $OUT/probe.json ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
