#!/usr/bin/env bash
# Launch one revised GPU session on esnixi. Gate check comes first: refuses unless both predecessor markers are complete.
#   launch_revised.sh NAME CAP_SECONDS PAYLOAD [args...]      DRY_RUN=1 prints what it would do and never touches the host.
# No waiting or polling: a failed gate exits 1 immediately.
set -u
HERE=$(cd "$(dirname "$0")" && pwd); REPO=$(cd "$HERE/../../.." && pwd)
T=${TASK_ROOT:-/Users/celes/sources/celesrenata/qwen-4-35b-a3b-rtx-5090/.agents/tasks}
MARKERS=("$T/foxfire-r0mkv/gpu-done.json" "$T/foxfire-integrated/gpu-done.json")
if ! python3 "$REPO/tools/infra/gpu_gate.py" "${MARKERS[@]}"; then
  echo "REFUSED: GPU gate not satisfied (PENDING-GPU). No GPU work, no waiting." >&2; exit 1
fi
NAME=${1:?NAME}; CAP=${2:-5400}; shift 2; HOST=root@192.168.133.3; D=/var/lib/foxfire/revised
CMD="systemd-run --unit=foxfire-revised-$NAME --collect flock /run/foxfire-gpu.lock bash $D/scripts/session_revised.sh $NAME $CAP $*"
if [ "${DRY_RUN:-0}" = 1 ]; then echo "DRY_RUN: gate ok; would rsync $HERE/ and corpus to $HOST:$D then: ssh $HOST $CMD"; exit 0; fi
ssh "$HOST" "mkdir -p $D/scripts $D/corpus" && rsync -a "$HERE/" "$HOST:$D/scripts/" && rsync -a "$REPO/results/revised/corpus/" "$HOST:$D/corpus/" \
  && rsync -a "$REPO/results/revised/corpus-manifest.json" "$REPO/results/revised/serving" "$HOST:$D/" \
  && ssh "$HOST" "cp $D/scripts/restore_revised.sh $D/ && $CMD"
