set -e
for i in {1..750};do
 if systemctl is-active --quiet foxfire-qwen4; then
  bash close.sh
  echo CLOSED
  exit 0
 fi
 sleep 5
done
exit 1
