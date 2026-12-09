. /var/lib/foxfire/nw01/scripts/env_nw01.sh
ENG=/nix/store/v194nz660d5q8rr0n54mjynzx692b0i4-basalt-qwen4-oc-c072-0.7.2
[ "$(sha256sum $ENG/bin/basalt | cut -d" " -f1)" = 814827827d1889e85821b3e146cab959285d104c59d1de6257dde48285803200 ] || { echo "engine hash differs" >&2; exit 2; }
OUT=/var/lib/foxfire/overclock/probe/dmtp1; rm -rf $OUT; mkdir -p $OUT
sha256sum /var/lib/foxfire/packs-candidates/r0mkv-mtp1207-dmtp/Qwen4-35B-A3B-NVFP4.r0mkv-mtp1207-dmtp.basalt > $OUT/pack.sha256; echo $ENG > $OUT/engine.path
$SERVE_PY/bin/python3 /var/lib/foxfire/overclock/spec_probe2.py --engine $ENG --serve-py $SERVE_PY --pack /var/lib/foxfire/packs-candidates/r0mkv-mtp1207-dmtp/Qwen4-35B-A3B-NVFP4.r0mkv-mtp1207-dmtp.basalt --prof $PROF --out $OUT --modes spec0,mtp8,dflash8,dmtp8,dmtpnv8 --kinds text,code,reasoning,json,tool --conc 1,2,4,6 --nreq 12 
rc=$?
if [ $rc = 0 ] && [ -s $OUT/probe.json ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
