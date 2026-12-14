#!/run/current-system/sw/bin/bash
# Restore inkling2-rtx after a GPU session (also used by the transient deadman). Safe to run twice.
export PATH=/run/current-system/sw/bin:/run/wrappers/bin:$PATH
S=/var/lib/foxfire/r0mkv; mkdir -p $S
exec >> $S/restore.log 2>&1
echo "restore start $(date -Is) pid=$$ args=$*"
# only processes of this task: payload wrapper and engines on Qwen4 packs (Inkling's cmdline names no Qwen4 pack)
pkill -f "r0mkv-session-payload"; pkill -f "r0mkv/scripts/(run_tf|run_retrieval|isolation_rollback)"
pkill -f "Qwen4-35B-A3B-NVFP4.basalt|qwen4-radixark|r0mkv-variants|r0-mtp1207"; sleep 3
ORIG=$(cat $S/orig-pl 2>/dev/null || echo 575)
nvidia-smi -pl "$ORIG" >/dev/null
systemctl reset-failed inkling2-rtx
systemctl is-active --quiet inkling2-rtx || systemctl start inkling2-rtx
echo "restore done $(date -Is)"
