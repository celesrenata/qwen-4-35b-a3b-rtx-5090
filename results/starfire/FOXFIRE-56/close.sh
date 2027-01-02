set -eo pipefail
job=$(cat submission.txt)
[[ $job =~ ^[0-9]+-[0-9]+-foxfire56-grammar$ ]]
ssh root@localhost "gpuq status $job; cat /var/lib/foxfire/gpuq/jobs/$job/health" >status.txt
head -1 status.txt
grep -q succeeded status.txt
tail -n+2 status.txt >health.csv
awk -F, 'NR==1{lo=$2} {if($1>hi)hi=$1;if($2<lo)lo=$2} END{print NR,hi,lo}' health.csv
sha256sum --quiet -c inputs.sha256
python3 inspect_inputs.py
python3 evaluate.py --final | tee results.txt
bash tok.sh replay.py | tee replay.txt
for i in {1..100}; do if curl -fsS http://127.0.0.1:18081/ready 2>/dev/null|grep -q true; then break; fi; sleep 1; done
python3 verify.py |tee restored.txt
ssh root@localhost 'journalctl -u foxfire-qwen4 --since "2026-12-30 00:13:30" --no-pager |grep "systemd\[1\]"' >service.txt
