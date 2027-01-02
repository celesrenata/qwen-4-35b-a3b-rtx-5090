set -euo pipefail
umask 077
source path.sh
test ! -e health.csv && test ! -e STOP && test ! -e submission.txt || exit 1
test -z "$(ls -A runs)"
bash verify_offline.sh >offline.log 2>&1
cat offline.log
systemctl is-active --quiet foxfire-gpuq
systemctl is-active --quiet foxfire-qwen4
python3 verify.py >before.txt
cat before.txt
sha256sum *.py *.sh engine-entry raw/bin/basalt enhanced/bin/basalt window.patch engine.sha256 original/serve/engine/{process,ff64_clock}.py candidate62/serve/engine/{process,ff64_clock}.py > manifest.sha256
