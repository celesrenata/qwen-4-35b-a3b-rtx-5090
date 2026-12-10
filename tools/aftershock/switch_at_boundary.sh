#!/run/current-system/sw/bin/bash
# Switch esnixi to a built NixOS generation at a gpuq job boundary: holding /run/foxfire-gpu.lock makes the runner block before
# it marks its next job running, so the runner restart kills no job. Usage: switch_at_boundary.sh SYSTEM_STORE_PATH
export PATH=/run/current-system/sw/bin:/run/wrappers/bin:$PATH
GEN=${1:?system store path}; LOG=/var/lib/foxfire/gpuq/switch.log
exec >> $LOG 2>&1
echo "$(date -Is) waiting for the GPU lock to switch to $GEN"
exec 9>/run/foxfire-gpu.lock; flock 9
echo "$(date -Is) lock held; running jobs: $(grep -l running /var/lib/foxfire/gpuq/jobs/*/state 2>/dev/null | wc -l)"
nix-env -p /nix/var/nix/profiles/system --set $GEN && $GEN/bin/switch-to-configuration switch; echo "switch rc $?"
echo "$(date -Is) foxfire-gpuq $(systemctl is-active foxfire-gpuq) $(systemctl show foxfire-gpuq -p ExecStart --value | grep -o '/nix/store/[^ ]*gpuq-runner.sh')"
flock -u 9
