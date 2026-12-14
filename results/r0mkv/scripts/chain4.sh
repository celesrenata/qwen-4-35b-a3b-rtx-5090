export PATH=/run/current-system/sw/bin:/run/wrappers/bin:$PATH
cd /var/lib/foxfire/r0mkv
while systemctl is-active --quiet r0mkv-chain3b || pgrep -f "[b]uild_variants.py --r0" >/dev/null; do sleep 20; done
flock -x /run/foxfire-gpu.lock bash scripts/session_r0mkv.sh m4 5400 bash scripts/payload_multi.sh "payload_variants.sh V2 V1 V3 V4"
