set -e
for i in {1..540}; do
 if grep -qs 'PASS campaign' replay/campaign.log && systemctl is-active --quiet foxfire-qwen4;then
  bash finalize.sh
  echo CLOSED
  exit 0
 fi
 sleep 5
done
exit 1
