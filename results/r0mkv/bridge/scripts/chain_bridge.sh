#!/run/current-system/sw/bin/bash
# FEAT-003 bridge sessions, one after another with >=10 min between them (the lock is shared with PHOTON). Run on esnixi as root, nohup.
export PATH=/run/current-system/sw/bin:/run/wrappers/bin:$PATH
cd /var/lib/foxfire/r0mkv
run() { flock -x /run/foxfire-gpu.lock bash scripts/session_r0mkv.sh "$@"; sleep 20; }
run br-r0 2400 bash bridge/scripts/payload_cells.sh R0
run br-kv 2400 bash bridge/scripts/payload_cells.sh KV
run br-prefill 2400 bash bridge/scripts/payload_bench.sh prefill
run br-mtp 2400 bash bridge/scripts/payload_bench.sh mtp
echo chain-done $(date -Is) >> /var/lib/foxfire/r0mkv/br-chain.log
