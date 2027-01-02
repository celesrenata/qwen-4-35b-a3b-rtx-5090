set -e
for i in {1..240}; do
 if grep -q 'PASS campaign' campaign.log && systemctl is-active --quiet foxfire-qwen4;then
  bash close.sh
  python3 paired.py | tee pairs.txt
  echo CLOSED
  exit 0
 fi
 sleep 2
done
exit 1
