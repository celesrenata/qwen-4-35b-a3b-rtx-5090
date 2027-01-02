set -eu
umask 022
ulimit -c 0
: "${GPUQ_JOB_DIR:?}"
cd /tmp/opencode/starfire/stq4468
export LD_LIBRARY_PATH=/run/opengl-driver/lib CUDA_MODULE_LOADING=LAZY TZ=America/Los_Angeles
p=long/ciq120.WiBDIa/controls
out="$PWD/runs/$GPUQ_JOB"
mkdir "$out"
exec >"$out/progress.log" 2>&1
trap 'echo "exit $? $(date -Is)"' EXIT
if systemctl is-active --quiet foxfire-qwen4; then exit 2; fi
if (( $(date +%s) > $(date -d '2027-01-01 19:34:00' +%s) ));then exit 3;fi
sha256sum --quiet -c "$p/lock"
for arm in again-fp32 prior-fp32 watch-fp32 watch-x1 watch-x2; do
    echo "$arm $(date -Is)"
    timeout -k 5 45 python3 -B "$p/score.py" "$out" "$arm"
done
echo pass > "$GPUQ_JOB_DIR/verdict"
