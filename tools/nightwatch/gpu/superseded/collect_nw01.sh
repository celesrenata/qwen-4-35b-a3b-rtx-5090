#!/usr/bin/env bash
# Collect the NW-01 smoke window from esnixi and write the Mac-side GPU completion marker atomically.
#   collect_nw01.sh [NAME]
# The marker is written only when the host recorded gpu-done.json (which exists only after verified restoration), whatever the
# scientific verdict. If the host recorded gpu-restore-failed.json, no marker is written and the script exits 3.
set -eu
NAME=${1:-smoke1}; HOST=root@192.168.133.3; D=/var/lib/foxfire/nw01/$NAME
REPO=$(cd "$(dirname "$0")/../../.." && pwd); DEST=$REPO/results/nightwatch/nw01-smoke-$NAME; MK=$REPO/.agents/tasks/nightwatch/nw01-gpu-done.json
mkdir -p "$DEST" "$(dirname "$MK")"
if ssh "$HOST" "test -f $D/gpu-restore-failed.json"; then echo "RESTORE FAILED on host; no marker written" >&2; rsync -a "$HOST:$D/" "$DEST/"; exit 3; fi
ssh "$HOST" "test -f $D/gpu-done.json" || { echo "window not finished (no gpu-done.json yet)" >&2; exit 1; }
rsync -a --exclude 'home' --exclude 'engine.err' "$HOST:$D/" "$DEST/"
PM="${MK%.json}-$NAME.json"   # one marker per window, never overwritten; the unsuffixed marker is the latest window
cp "$DEST/gpu-done.json" "$PM.tmp.$$" && mv -f "$PM.tmp.$$" "$PM"
cp "$DEST/gpu-done.json" "$MK.tmp.$$" && mv -f "$MK.tmp.$$" "$MK"
echo "collected to $DEST"; cat "$MK"
