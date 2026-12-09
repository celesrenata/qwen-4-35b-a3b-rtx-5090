. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# NW-01 smoke2 as a gpuq job (policy 2026-12-09): exclusive GPU is the queue's; no restore, no deadman, no quiet period. Identity checks are
# cheap (engine binary sha256, pack sizes against the recorded values; the packs are root-owned 0444 and were hashed in full when staged).
NAME=smoke2b; W=$S/$NAME; mkdir -p $W; OUT=$W/result; mkdir -p $OUT
sz() { stat -c %s "$1"; }
[ "$(sha256sum $ENGINE/bin/basalt | cut -d' ' -f1)" = $ENGINE_BIN_SHA256 ] || { echo "engine binary sha256 differs" >&2; exit 2; }
[ "$(sz $MTP)" = 34384264172 ] && [ "$(sz $KVP)" = 34384262390 ] || { echo "pack size differs" >&2; exit 2; }
echo "engine=$ENGINE_BIN_SHA256 mtp=$MTP_SHA256 kv=$KV_SHA256 (staged hash $(cat $(dirname $MTP)/SHA256))" > $W/identity.txt
$SERVE_PY/bin/python3 $S/scripts/nw01_smoke.py --kv-pack $KVP --mt-pack $MTP --engine $ENGINE --serve-py $SERVE_PY --prof $PROF --data $DATA --out $OUT \
    --max-context 16384 --ref-tokens $S/ref-ctl-MT-tokens.json
rc=$?
V=$($SERVE_PY/bin/python3 -c "import json;print(json.load(open('$OUT/smoke-result.json')).get('verdict','NO-VERDICT'))" 2>/dev/null)
# the completion record: atomic, written whether the science passed or failed
printf '{"status":"complete","window":"%s","payload_rc":%s,"scientific_verdict":"%s","finished_utc":"%s","inkling_restored":false,"note":"policy 2026-12-09: no restore between experiments"}\n' "$NAME" "$rc" "${V:-NO-RESULT}" "$(date -u +%FT%TZ)" > $W/gpu-done.json.tmp && mv -f $W/gpu-done.json.tmp $W/gpu-done.json
[ "$V" = GPU-SMOKE-PASS ] && echo pass > $GPUQ_JOB_DIR/verdict || echo fail > $GPUQ_JOB_DIR/verdict
exit 0
