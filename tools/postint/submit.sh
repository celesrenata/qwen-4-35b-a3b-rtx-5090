#!/usr/bin/env bash
# Mac side. submit.sh NAME CMDFILE [CAP_SEC=9000]   Same wrapper as tools/integrated/submit.sh (flock /run/foxfire-gpu.lock, inkling2-rtx stopped and restored and verified, deadman),
# but the gate is the INTEGRATED baseline's positive completion marker and it is REQUIRED: this script never submits without it. It is run only by the owner or the orchestrator,
# after the integrated baseline has been measured. It is not run by any workflow step that prepares it. Needs tools/integrated and tools/infra/gpu_gate.py (merge `integrated` first).
set -eu
NAME=${1:?}; CMDS=${2:?}; CAP=${3:-9000}; HOST=${HOST:-root@192.168.133.3}; HERE=$(cd "$(dirname "$0")" && pwd); ROOT=$(cd "$HERE/../.." && pwd)
AFTER=${AFTER:-/Users/celes/sources/celesrenata/qwen-4-35b-a3b-rtx-5090/.agents/tasks/foxfire-integrated/gpu-done.json}
[ -n "$AFTER" ] && [ -f "$ROOT/tools/infra/gpu_gate.py" ] && [ -d "$ROOT/tools/integrated" ] || { echo "needs tools/infra/gpu_gate.py and tools/integrated (merge branch integrated) and a non-empty AFTER" >&2; exit 4; }
python3 "$ROOT/tools/infra/gpu_gate.py" "$AFTER" || { echo "integrated baseline not complete; not submitting $NAME" >&2; exit 3; }
OUT=/root/integ/sessions/$NAME
ssh "$HOST" "mkdir -p /root/integ/tools /root/integ/results/wildfire/firebreak /root/integ/sessions/$NAME" && rsync -a --exclude __pycache__ "$ROOT/tools/wildfire" "$ROOT/tools/integrated" "$ROOT/tools/postint" "$HOST:/root/integ/tools/" && rsync -a "$ROOT/results/wildfire/firebreak/workloads" "$HOST:/root/integ/results/wildfire/firebreak/" && scp -q "$CMDS" "$ROOT/tools/integrated/session_remote.sh" "$HOST:$OUT/"
ssh "$HOST" "systemd-run --unit=integ-$NAME --collect -q --setenv=PATH=/run/current-system/sw/bin:/run/wrappers/bin flock /run/foxfire-gpu.lock env GPU_LOCK_HELD=1 bash $OUT/session_remote.sh $NAME $CAP $OUT/$(basename "$CMDS") $OUT"
echo "submitted integ-$NAME"
