set -eu
cd "$(dirname "$0")"
source path.sh
for i in {1..5000}; do
 if test -s guard.log && systemctl is-active --quiet foxfire-qwen4 && ! systemctl is-active --quiet foxfire64c16headless-worker; then
  systemctl show foxfire-qwen4 -p MainPID -p ActiveState -p ActiveEnterTimestamp > service.txt
  python3 report.py
  for j in {1..120};do
   if curl -fsS -m 3 localhost:18081/ready 2>/dev/null | grep -q true; then
    if python3 verify.py > restored.tmp; then
     mv restored.tmp restored.txt
     date -Is; cat restored.txt; exit 0
    fi
   fi
   sleep 2
  done
  echo 'restoration verification failed'; exit 1
 fi
 sleep 6
done
exit 1
