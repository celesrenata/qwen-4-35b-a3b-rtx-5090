set -euo pipefail
umask 022
ulimit -c 0
: "${GPUQ_JOB_DIR:?}"
cd /tmp/opencode/starfire/stq4468
p=long/ciq120.WiBDIa
export LD_LIBRARY_PATH=/run/opengl-driver/lib CUDA_MODULE_LOADING=LAZY TZ=America/Los_Angeles
out="$PWD/runs/$GPUQ_JOB"
mkdir "$out"
exec >"$out/progress.log" 2>&1
if systemctl is-active --quiet foxfire-qwen4; then exit 2; fi
if (( $(date +%s) > $(date -d '2027-01-01 19:30:00' +%s) ));then exit 3;fi
sha256sum --quiet -c "$p/lock"
sha256sum --quiet -c "$p/confirm.lock"
nvidia-smi --query-gpu=timestamp,clocks.sm,clocks.mem,power.draw,temperature.gpu,utilization.gpu,memory.used --format=csv,noheader,nounits -lms 200 >"$out/clocks.csv" &
sampler=$!
trap 'echo "exit $? $(date -Is)";kill "$sampler" || :' EXIT
model=/home/celes/.local/share/starfire/packs/58b1cbd6/Qwen4-35B-A3B-STQ-4.000bpw-24GB.basalt
for entry in 0-wide 1-base 2-base 3-wide 4-base 5-wide 6-wide 7-base;do
    date -Is
    timeout -k 5 50 python3 -B "$p/controlled.py" "$out/$entry" "$model" "${entry#*-}" 0
done
python3 -B "$p/confirm.py" "$out"
echo pass >"$GPUQ_JOB_DIR/verdict"
