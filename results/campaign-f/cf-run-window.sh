#!/usr/bin/env bash
# run ONE authorized Campaign F window end to end: preflight, authorize this window only, run, wait, independent restoration checks
set -u
W=$1; S=/var/lib/foxfire/stage; SMI=/run/current-system/sw/bin/nvidia-smi; LOG=/root/foxfire/cf-window-$W.log
say(){ echo "[cf-w$W $(date +%T)] $*"; }
# preflight
[ "$(systemctl is-active inkling2-rtx.service)" = active ] || { say "ABORT prod not active"; exit 2; }
M=$(systemctl show inkling2-rtx.service -p MainPID --value); ls -l /proc/$M/fd | grep -q 5090.lock || { say "ABORT lease not held by prod"; exit 2; }
APPS=$($SMI --query-compute-apps=pid --format=csv,noheader) || { say "ABORT smi failed"; exit 2; }
[ "$(echo "$APPS" | grep -c .)" = 1 ] || { say "ABORT unexpected GPU apps: $APPS"; exit 2; }
pgrep -i discord >/dev/null && { say "ABORT discord running"; exit 2; }
[ -e /run/qwen4-window/armed ] && { say "ABORT window armed"; exit 2; }
[ -e /var/lib/foxfire/runs/cf-w$W-r1 ] && { say "ABORT run root exists"; exit 2; }
say "preflight ok (prod MainPID $M)"
$S/cf-authorize.sh $W "celes (owner)" "FIREBREAK Campaign F window $W; entered by the agent on the owner's explicit instruction (2026-12-05)" || { say "ABORT authorize failed"; exit 3; }
nohup $S/cf-window.sh $W > $LOG 2>&1 &
WP=$!
until grep -q "^LAUNCHED" $LOG 2>/dev/null; do kill -0 $WP 2>/dev/null || { say "window script exited before launch:"; tail -5 $LOG; break; }; sleep 5; done
say "launched"; sleep 10
while [ -e /run/qwen4-window/armed ] || systemctl is-active -q foxfire-fl.service; do sleep 15; done
sleep 5
say "window ended"; tail -3 $LOG | cut -c1-200
O=$(ls -t /var/lib/qwen4-rtx-exp/window/outage-*.txt | head -1); grep -E "^(outage_s|deadline|t0=)" $O
P=/nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3
$P -c 'import json,sys;r=json.load(open(sys.argv[1]))
print("fatal",r["fatal"],"final",r["final"])
for p in r["plans"]: print(" ",p["experiment_id"],p["status"],p.get("duration_s"),p.get("peak_gpu_mib"),(p.get("reason") or "")[:160])' /var/lib/foxfire/runs/cf-w$W-r1/campaign-result.json
# independent restoration
ok=1; [ "$(systemctl is-active inkling2-rtx.service)" = active ] || ok=0
M=$(systemctl show inkling2-rtx.service -p MainPID --value); ls -l /proc/$M/fd | grep -q 5090.lock || ok=0
APPS=$($SMI --query-compute-apps=pid --format=csv,noheader); rc=$?; [ $rc = 0 ] || ok=0
for p in $APPS; do grep -q inkling2-rtx.service /proc/$p/cgroup || ok=0; done
curl -sf -m5 http://127.0.0.1:18081/v1/models | grep -q inkling-2-mini || ok=0
A=$(curl -s -m60 http://127.0.0.1:18081/v1/chat/completions -H "Content-Type: application/json" -d '{"model":"inkling-2-mini","messages":[{"role":"user","content":"What is 11*11? Answer with the number."}],"max_tokens":200}' | grep -o '"content": "[^"]*"' | head -1)
echo "$A" | grep -q 121 || ok=0
pgrep -fa "basalt-qwen4|foxfire-fl" | grep -v pgrep && ok=0
[ -e /run/qwen4-window/armed ] && ok=0
ID=$(grep -h "prod_identity" /run/qwen4-window/armed 2>/dev/null; grep -h "^restored\|identity" /var/lib/qwen4-rtx-exp/window/window.log | tail -1 | grep -o "identity [0-9a-f]*")
say "restoration: MainPID $M smi_rc $rc apps [$APPS] chat $A $ID -> $([ $ok = 1 ] && echo VERIFIED || echo FAILED)"
[ $ok = 1 ]
