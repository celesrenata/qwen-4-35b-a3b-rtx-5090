set -euo pipefail
: "${GPUQ_JOB_DIR:?}"
umask 022
ulimit -c 0
cd /tmp/opencode/starfire/stq4468
p=/tmp/opencode/starfire/trace24.JSD1CN/hist132/fix
out="$PWD/runs/$GPUQ_JOB"
mkdir "$out"
exec > "$out/progress.log" 2>&1
export TZ=America/Los_Angeles LD_LIBRARY_PATH=/run/opengl-driver/lib CUDA_MODULE_LOADING=LAZY
trap 'echo "exit $? $(date -Is)"' EXIT
if systemctl is-active --quiet foxfire-qwen4; then exit 2;fi
sha256sum --quiet -c "$p/fix.lock"
export BASALT_QSA_FP8_BUDGET_MULT=1
timeout -k 5 840 python3 -B "$p/trace.py" "$out/bench" /home/celes/.local/share/starfire/packs/58b1cbd6/Qwen4-35B-A3B-STQ-4.000bpw-24GB.basalt uniform_long uniform_short reset_long reset_short exact_long exact_short packed_long packed_short
echo pass > "$GPUQ_JOB_DIR/verdict"
