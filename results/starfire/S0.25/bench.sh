#!/run/current-system/sw/bin/bash
set -eu
export PATH=/run/current-system/sw/bin:/etc/profiles/per-user/celes/bin
for arm in control0 candidate0 candidate1;do
 systemctl is-active --quiet sf25-window
 test ! -e /run/sf25/finish
 bin=/run/sf24/exact
 if [[ $arm == control* ]];then bin=/run/sf25/control;fi
 systemd-run --unit=sf25-http --collect -p RuntimeMaxSec=1100 /run/current-system/sw/bin/bash "$bin"
 for i in $(seq 1 100);do
  systemctl is-active --quiet sf25-http
  if curl -fs --max-time 3 localhost:18084/metrics|grep -q '"expert_slots": 10240';then break;fi
  sleep 1
 done
 runuser -u celes -- /etc/profiles/per-user/celes/bin/python3 -B -u capped.py "${arm%?}" "$(cat /run/sf25/started)" "${arm: -1}"
 systemctl stop sf25-http
 sleep 5
done
