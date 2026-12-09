. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# NW-03 init-effect ABBA, engine pi-nw03 (hash checked), R0M-KV pack, two cells; the policy of 2026-12-09 applies (no restore, no quiet).
E3=/nix/store/lp10yn76c10z8c4gfllyrxnfrdj6aq5k-basalt-qwen4-pi-nw03-0.7.0
[ "$(sha256sum $E3/bin/basalt | cut -d' ' -f1)" = 70ec856ea641c802b6563885aa77dc030b0b9c48d37ccf499d0c0d48aea7af37 ] || { echo "engine hash differs" >&2; exit 2; }
OUT=/var/lib/foxfire/nw03/abba1; mkdir -p $OUT
$SERVE_PY/bin/python3 /var/lib/foxfire/nw01/scripts/nw03_abba.py --engine $E3 --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $OUT --blocks 3 --reqs 3 --cells spec0,spec4
rc=$?
[ $rc = 0 ] && echo pass > $GPUQ_JOB_DIR/verdict || echo fail > $GPUQ_JOB_DIR/verdict
exit 0
