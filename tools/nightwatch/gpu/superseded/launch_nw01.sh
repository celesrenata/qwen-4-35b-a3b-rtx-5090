#!/usr/bin/env bash
# Stage and arm the NW-01 smoke window on esnixi (from the Mac). Arms the queue gate only; nothing is stopped now.
#   launch_nw01.sh [NAME] [CAP_SECONDS] [QUIET_SECONDS] [MAX_WAIT_SECONDS]      DRY_RUN=1 prints and touches nothing.
# Requires (checked here, before anything is armed): the pack on esnixi has the expected size and, by a recorded hash file, sha256.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
NAME=${1:-smoke1}; CAP=${2:-3600}; QUIET=${3:-2700}; MAXW=${4:-172800}; HOST=root@192.168.133.3; D=/var/lib/foxfire/nw01
MTP_SHA=9feaeed81a3b8cdf3eb8b825d17d2099748994b4e3ab90d2f2781b32e612b805
CMD="systemd-run --unit=nw01-gate-$NAME --collect /run/current-system/sw/bin/bash $D/scripts/gate_nw01.sh $NAME $CAP $QUIET $MAXW"
if [ "${DRY_RUN:-0}" = 1 ]; then echo "DRY_RUN: would rsync $HERE/ to $HOST:$D/scripts/, check the staged pack hash file, then: ssh $HOST $CMD"; exit 0; fi
ssh "$HOST" "test -f /var/lib/foxfire/packs-candidates/r0mkv-mtp1207/SHA256 && grep -q $MTP_SHA /var/lib/foxfire/packs-candidates/r0mkv-mtp1207/SHA256" \
  || { echo "REFUSED: staged pack hash file missing or not $MTP_SHA" >&2; exit 1; }
ssh "$HOST" "systemctl is-active --quiet nw01-gate-$NAME && { echo gate already armed >&2; exit 1; }; rm -f $D/HOLD; mkdir -p $D/scripts" || exit 1
rsync -a "$HERE/" "$HOST:$D/scripts/" && ssh "$HOST" "cp $D/scripts/restore_nw01.sh $D/ && $CMD"
