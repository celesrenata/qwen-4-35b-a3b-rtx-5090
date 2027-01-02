set -euo pipefail
umask 077
unit=foxfire-candidate.service
restore=starfire-restore-s016
function restore_incumbent() {
  rc=$?
  trap - EXIT
  set +e
  if [ -n "${sampler:-}" ]; then kill -TERM "$sampler" 2>/dev/null || true; fi
  echo "restoring rc=$rc $(date -Is)"
  systemctl start "$restore.service"
  result=$?
  if [ "$result" -eq 0 ] && systemctl is-active --quiet foxfire-qwen4 && grep -q '"verdict": "RESTORED"' /run/$restore/verdict.json; then
    systemctl stop "$restore.timer"
    echo verified-restoration
  else
    echo restoration-needs-attention
    exit 4
  fi
  exit "$rc"
}
trap restore_incumbent EXIT
systemctl is-active --quiet "$restore.timer"
test "$(systemctl show -p ActiveState --value foxfire-qwen4)" = inactive
inc=/nix/store/rz4xlqhchivq1b85z0kmv9icxlb9l794-basalt-qwen4-phx-fp8h-0.7.2
cand=/nix/store/fa5y69853qbavmswsir4jvh9cy9ld794-basalt-qwen4-starfire-screening-0.7.2
launcher=/nix/store/bvr7wrz13m7zgbyqm2ax24g4sn4nzci7-foxfire-qwen4-run
c=4
nvidia-smi -i 0 --query-gpu=timestamp,clocks.sm,clocks.mem,temperature.gpu,power.draw,clocks_event_reasons.active,clocks_event_reasons.hw_thermal_slowdown,clocks_event_reasons.sw_thermal_slowdown,utilization.gpu,memory.used --format=csv,noheader,nounits -l 1 > telemetry.csv &
sampler=$!
test "$SECONDS" -lt 400
systemctl is-active --quiet "$restore.timer"
echo "testing actual_draft_parity"
systemd-run --unit="$unit" --wait --pipe --collect --property=KillMode=control-group --property=RuntimeMaxSec=65 --property=LimitCORE=0 --property=PrivateTmp=yes --property=ProtectSystem=strict --setenv=LD_LIBRARY_PATH=/run/opengl-driver/lib --setenv=CUDA_VISIBLE_DEVICES=0 /nix/store/a79y3dy3cjqdkniy6jnwyvv243c2sbp2-actual_draft_parity  > actual_draft_parity.unitlog 2>&1 || { tail -8 actual_draft_parity.unitlog; exit 5; }
tail -2 actual_draft_parity.unitlog
echo pass > verdict
