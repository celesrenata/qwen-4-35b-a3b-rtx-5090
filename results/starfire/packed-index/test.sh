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
sha256sum --quiet -c "$p/test.lock"
nvidia-smi --query-gpu=uuid,name,driver_version,power.limit --format=csv > "$out/device.csv"
timeout 45 "$p/test"
echo pass > "$GPUQ_JOB_DIR/verdict"
