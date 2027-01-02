set -euo pipefail
for dir in . replay off;do
 job=$(cat "$dir/submission.txt")
 [[ $job =~ ^[0-9]+-[0-9]+-foxfire59-[a-z]+$ ]]
 ssh root@localhost "gpuq status $job; cat /var/lib/foxfire/gpuq/jobs/$job/health" >"$dir/status.txt"
 head -1 "$dir/status.txt"
 (cd "$dir" && sha256sum --quiet -c inputs.sha256)
done
for dir in attempt1 . replay off;do tail -n+2 "$dir/status.txt";done >health.csv
awk -F, 'NR==1{lo=$2} {if($1>hi)hi=$1;if($2<lo)lo=$2} END{print NR,hi,lo}' health.csv
for i in {1..100};do if curl -fsS http://127.0.0.1:18081/ready 2>/dev/null|grep -q true;then break;fi;sleep 1;done
python3 verify.py |tee restored.txt
ssh root@localhost 'journalctl -u foxfire-qwen4 --since "2026-12-30 01:32:17" --no-pager |grep "systemd\[1\]"' >service.txt
python3 analyze.py --final >summary.txt
python3 paired.py |tee pairs.txt
(cd replay && python3 evaluate.py --final |tee summary.txt)
(cd off && python3 evaluate.py --final |tee summary.txt)
