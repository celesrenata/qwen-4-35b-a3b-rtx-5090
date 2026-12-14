#!/usr/bin/env bash
# Detached submit: ships session_remote.sh + CMDFILE to esnixi and starts them as a transient unit that queues on the GPU lock
# (session_remote.sh holds flock /run/foxfire-gpu.lock for the whole session). Survives Mac reboots; poll with fetch.sh.
#   submit.sh NAME CMDFILE [CAP_SEC=2600]
set -eu
NAME=${1:?}; CMDS=${2:?}; CAP=${3:-2600}; HOST=${HOST:-root@192.168.133.3}; HERE=$(cd "$(dirname "$0")" && pwd); OUT=/root/photon/$NAME
ssh "$HOST" "mkdir -p $OUT" && scp -q "$HERE/session_remote.sh" "$CMDS" "$HOST:$OUT/"
ssh "$HOST" "systemd-run --unit=photon-sess-$NAME --collect -q --setenv=PATH=/run/current-system/sw/bin:/run/wrappers/bin bash $OUT/session_remote.sh $NAME $CAP $OUT/$(basename "$CMDS") $OUT"
echo "submitted photon-sess-$NAME"
