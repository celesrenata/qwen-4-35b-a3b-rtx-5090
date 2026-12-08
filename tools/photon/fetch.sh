#!/usr/bin/env bash
# fetch.sh NAME: status of the transient unit, then rsync the session dir to results/photon/raw/NAME
set -u
NAME=${1:?}; HOST=${HOST:-root@192.168.133.3}; RAW=${RAW:-$(cd "$(dirname "$0")/../.." && pwd)/results/photon/raw}
ssh "$HOST" "systemctl is-active photon-sess-$NAME.service; tail -n 3 /root/photon/$NAME/session-$NAME.log 2>/dev/null" | cut -c1-160
mkdir -p "$RAW/$NAME"; rsync -a "$HOST:/root/photon/$NAME/" "$RAW/$NAME/"
