#!/run/current-system/sw/bin/bash
# Starts foxfire-qwen4 when the GPU queue has been empty for IDLE_S seconds (default 120) and the service is not running. The gpuq jobs stop it themselves
# (nw01/scripts/env_nw01.sh); nothing here restores anything between experiments. `touch /var/lib/foxfire/primary.disabled` stops the watcher from starting it.
export PATH=/run/current-system/sw/bin:$PATH
Q=/var/lib/foxfire/gpuq/jobs; IDLE_S=${IDLE_S:-120}; quiet=0
while :; do
  busy=0
  for d in $Q/*/; do s=$(cat $d/state 2>/dev/null); [ "$s" = queued ] || [ "$s" = running ] && { busy=1; break; }; done
  if [ $busy = 1 ]; then quiet=0; else quiet=$((quiet+10)); fi
  if [ $quiet -ge $IDLE_S ] && [ ! -e /var/lib/foxfire/primary.disabled ] && ! systemctl is-active --quiet foxfire-qwen4 && ! systemctl is-active --quiet inkling2-rtx; then
    echo "$(date -Is) queue idle $quiet s: starting foxfire-qwen4" >> /var/lib/foxfire/gpuq/primary-watch.log
    systemctl start foxfire-qwen4 || echo "$(date -Is) start failed" >> /var/lib/foxfire/gpuq/primary-watch.log
    quiet=0
  fi
  sleep 10
done
