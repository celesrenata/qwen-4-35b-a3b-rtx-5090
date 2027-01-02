set -euo pipefail
for dir in . links;do
 (
 cd "$dir"
 job=$(cat submission.txt)
 [[ $job =~ ^[0-9]+-[0-9]+-foxfire54-(recall|links)$ ]]
 ssh root@localhost "gpuq status $job; cat /var/lib/foxfire/gpuq/jobs/$job/health" >status.txt
 head -1 status.txt
 grep -q succeeded status.txt
 tail -n+2 status.txt >health.csv
 awk -F, 'NR==1{lo=$2} {if($1>hi)hi=$1;if($2<lo)lo=$2} END{print NR,hi,lo}' health.csv
 sha256sum --quiet -c inputs.sha256
 bash tok.sh score.py --final >scores.txt
 )
done
python3 audit.py --final |tee summary.txt
cat links/scores.txt
for i in {1..90}; do if curl -fsS http://127.0.0.1:18081/ready 2>/dev/null | grep -q true; then break; fi; sleep 1; done
python3 -B verify.py |tee restored.txt
