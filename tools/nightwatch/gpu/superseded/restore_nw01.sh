#!/run/current-system/sw/bin/bash
# Restore inkling2-rtx after the NW-01 window (also the transient deadman). Safe to run twice. Root on esnixi.
export PATH=/run/current-system/sw/bin:/run/wrappers/bin:$PATH
S=/var/lib/foxfire/nw01; mkdir -p $S
exec >> $S/restore.log 2>&1
echo "restore start $(date -Is) pid=$$ args=$*"
# only this task's processes: the payload wrapper and engines on the two NW-01 packs
pkill -f "nw01-session-payload"
pkill -f "bin/basalt.*(r0mkv-mtp1207|kaushikvira-3d7ac372)"
pkill -f "serve\.server.*(r0mkv-mtp1207)"; sleep 3
ORIG=$(cat $S/orig-pl 2>/dev/null || echo 575)
nvidia-smi -pl "$ORIG" >/dev/null
systemctl reset-failed inkling2-rtx
systemctl is-active --quiet inkling2-rtx || systemctl start inkling2-rtx
echo "restore done $(date -Is)"
