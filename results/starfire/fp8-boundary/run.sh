set -euo pipefail
: "${GPUQ_JOB_DIR:?}"
umask 022
ulimit -c 0
cd /tmp/opencode/starfire/stq4468
p=/tmp/opencode/starfire/fp8diag.uuK7NB
out="$PWD/runs/$GPUQ_JOB"
mkdir "$out"
exec > "$out/progress.log" 2>&1
export TZ=America/Los_Angeles LD_LIBRARY_PATH=/run/opengl-driver/lib CUDA_MODULE_LOADING=LAZY
trap 'echo "exit $? $(date -Is)"' EXIT
if systemctl is-active --quiet foxfire-qwen4; then exit 2; fi
sha256sum --quiet -c "$p/lock"
for tag in fp1 round1 byte1 fp2 round2 byte2 watch-fp1 watch-round1 watch-byte1 watch-fp2 watch-round2 watch-byte2; do
    echo "$tag $(date -Is)"
    timeout -k 4 75 python3 -B "$p/collect.py" "$out" "$tag"
done
echo pass > "$GPUQ_JOB_DIR/verdict"
