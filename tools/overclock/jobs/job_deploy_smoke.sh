. /var/lib/foxfire/nw01/scripts/env_nw01.sh
OUT=/var/lib/foxfire/overclock/deploy-smoke; rm -rf $OUT; mkdir -p $OUT
systemctl start --no-block foxfire-qwen4
sleep 1
$SERVE_PY/bin/python3 /var/lib/foxfire/deploy/deploy_smoke.py $OUT; rc=$?
journalctl -u foxfire-qwen4 --since "-30 min" -o cat --no-pager | grep -E "done|error|cancel|stop" | tail -40 > $OUT/engine-tail.txt
cp /var/lib/foxfire/telemetry/requests.jsonl /var/lib/foxfire/telemetry/http.jsonl $OUT/ 2>/dev/null
systemctl stop foxfire-qwen4
if [ $rc = 0 ]; then echo pass > $GPUQ_JOB_DIR/verdict; else echo fail > $GPUQ_JOB_DIR/verdict; fi
exit 0
