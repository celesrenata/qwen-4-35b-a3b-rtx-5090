set -eu
job=$(tail -1 submission.txt)
[[ $job =~ ^[0-9]+-[0-9]+-foxfire4[89]-[a-z]+$ ]]
ssh root@localhost "gpuq status $job; cat /var/lib/foxfire/gpuq/jobs/$job/health" >status.txt
head -1 status.txt
grep -q succeeded status.txt
tail -n+2 status.txt >health.csv
awk -F, 'NR==1{lo=$2} {if($1>hi)hi=$1;if($2<lo)lo=$2} END{print NR,hi,lo}' health.csv
ssh root@localhost "cd $PWD; python3 verify.py" >restored.txt
cat restored.txt
python3 compare.py >summary.txt
tail -4 summary.txt
