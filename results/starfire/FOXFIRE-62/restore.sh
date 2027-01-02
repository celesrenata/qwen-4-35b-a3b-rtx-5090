set -e
for i in {1..5000};do
 if test -s guard.log && systemctl is-active --quiet foxfire-qwen4;then
  for j in {1..120};do
   if curl -fsS localhost:18081/ready 2>/dev/null|grep -q true;then
    python3 verify.py >restored.txt
    ssh -o BatchMode=yes root@localhost 'journalctl -u foxfire-qwen4 --since "2026-12-30 05:45:00" --no-pager |grep "systemd\[1\]"' >service.txt
    date;cat restored.txt;exit 0
   fi
   sleep 2
  done
  exit 1
 fi
 sleep 6
done
