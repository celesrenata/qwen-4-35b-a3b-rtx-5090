cd /var/lib/foxfire/r0mkv
while pgrep -f "[s]ession_r0mkv.sh c " >/dev/null; do sleep 20; done
G(){ flock -x /run/foxfire-gpu.lock bash scripts/session_r0mkv.sh "$@"; }
G m1 5400 bash scripts/payload_multi.sh "payload_retrieval.sh int8 KV" "payload_d.sh"
G m2 5400 bash scripts/payload_multi.sh "payload_variants.sh V2 V1 V3 V4"
G m3 5400 bash scripts/payload_multi.sh "payload_rep.sh 32K /var/lib/foxfire/r0mkv/data/repeat-manifest-32K.json 32K" "payload_rep.sh 128K /var/lib/foxfire/r0mkv/data/repeat-manifest-128K.json 128K" "payload_a3.sh"
