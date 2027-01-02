set -euo pipefail
: "${GPUQ_JOB_DIR:?}"
umask 022
ulimit -c 0
cd /tmp/opencode/starfire/stq4468
p=/tmp/opencode/starfire/pack28.ORyY7c
out="$PWD/runs/$GPUQ_JOB"
mkdir "$out"
exec > "$out/progress.log" 2>&1
export TZ=America/Los_Angeles LD_LIBRARY_PATH=/run/opengl-driver/lib CUDA_MODULE_LOADING=LAZY
trap 'echo "exit $? $(date -Is)"' EXIT
if systemctl is-active --quiet foxfire-qwen4; then exit 2;fi
sha256sum --quiet -c "$p/accuracy.lock"
for arm in shared-packed;do
    echo "$arm $(date -Is)"
    timeout -k 5 125 python3 -B "$p/probe.py" "$out/$arm" "$arm"
    for suite in continuation clean distributed; do mkdir "$out/$suite";done
    timeout -k 5 80 python3 -B "$p/probe3.py" "$out/continuation/$arm" "$arm"
    timeout -k 5 80 python3 -B "$p/probe2.py" "$out/clean/$arm" "$arm" clean
    timeout -k 5 80 python3 -B "$p/probe4.py" "$out/distributed/$arm" "$arm" clean
done
echo pass > "$GPUQ_JOB_DIR/verdict"
