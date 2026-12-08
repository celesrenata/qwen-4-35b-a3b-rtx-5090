#!/run/current-system/sw/bin/bash
export PATH=/run/current-system/sw/bin:/run/wrappers/bin:$PATH
ORIG=$(cat /var/lib/foxfire/afterburner-s3/orig-pl 2>/dev/null || echo 575)
pkill -f run_eval.py; pkill -f basalt-bench; pkill -f "qwen4-upstream-ref|basalt-qwen4-up07" ; sleep 3
nvidia-smi -pl "$ORIG"
systemctl reset-failed inkling2-rtx
systemctl is-active --quiet inkling2-rtx || systemctl start inkling2-rtx
echo "restore done $(date -Is)" >> /var/lib/foxfire/afterburner-s3/restore.log
