#!/run/current-system/sw/bin/bash
# AS-05: switch esnixi from the transient FOXFIRE units to the declarative NixOS generation, at a gpuq job boundary.
# Holding /run/foxfire-gpu.lock makes the old runner block before it marks its next job running, so no job is killed.
export PATH=/run/current-system/sw/bin:/run/wrappers/bin:$PATH
set -u
GEN=${1:?system store path}
LOG=/var/lib/foxfire/gpuq/as05-switch.log
exec >> $LOG 2>&1
echo "$(date -Is) waiting for the GPU lock"
exec 9>/run/foxfire-gpu.lock; flock 9
echo "$(date -Is) lock held; running jobs: $(grep -l running /var/lib/foxfire/gpuq/jobs/*/state 2>/dev/null | wc -l)"
systemctl stop foxfire-primary-watch foxfire-gpuq 2>&1
for u in foxfire-qwen4 foxfire-front foxfire-telemetry foxfire-primary-watch; do
  systemctl stop $u 2>&1
  [ -f /run/systemd/system/$u.service ] && mv /run/systemd/system/$u.service /var/lib/foxfire/gpuq/as05-old-$u.service
done
systemctl daemon-reload
systemctl reset-failed foxfire-gpuq foxfire-qwen4 foxfire-front foxfire-telemetry foxfire-primary-watch 2>/dev/null
echo "$(date -Is) switching to $GEN"
$GEN/bin/switch-to-configuration switch; echo "switch rc $?"
for u in foxfire-gpuq foxfire-qwen4 foxfire-front foxfire-telemetry; do echo "$u $(systemctl is-active $u) $(systemctl show $u -p FragmentPath --value)"; done
echo "$(date -Is) releasing the lock"
flock -u 9
