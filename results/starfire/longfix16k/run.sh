set -euo pipefail
: "${GPUQ_JOB_DIR:?}"
umask 022
ulimit -c 0
cd /tmp/opencode/starfire/stq4468
p=/tmp/opencode/starfire/longfix.qLAyDs
out="$PWD/runs/$GPUQ_JOB"
mkdir "$out"
exec > "$out/progress.log" 2>&1
export TZ=America/Los_Angeles LD_LIBRARY_PATH=/run/opengl-driver/lib CUDA_MODULE_LOADING=LAZY
trap 'echo "exit $? $(date -Is)"' EXIT
if systemctl is-active --quiet foxfire-qwen4; then exit 2; fi
sha256sum --quiet -c "$p/lock"
for arm in nv-base nv-e4 nv-protected shared-base shared-e4 shared-protected nv-bf16 shared-bf16 nv-half shared-half; do
    echo "$arm $(date -Is)"
    timeout -k 5 115 python3 -B "$p/probe.py" "$out/$arm" "$arm"
done
echo pass > "$GPUQ_JOB_DIR/verdict"
