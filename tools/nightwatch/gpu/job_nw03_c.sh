. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# NW-03 rerun of arm C (the first run's C hook was a no-op: patch fixed in nightwatch 8bc8042) against A, both cells.
E3=$(cat /var/lib/foxfire/nw03/engine-b.path)
[ "$(sha256sum $E3/bin/basalt | cut -d" " -f1)" = "$(cat /var/lib/foxfire/nw03/engine-b.sha256)" ] || { echo "engine hash differs" >&2; exit 2; }
OUT=/var/lib/foxfire/nw03/abba2; mkdir -p $OUT
$SERVE_PY/bin/python3 /var/lib/foxfire/nw01/scripts/nw03_abba.py --engine $E3 --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $OUT --blocks 5 --reqs 3 --cells spec0,spec4 --arms A,C
rc=$?
if [ $rc = 0 ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
