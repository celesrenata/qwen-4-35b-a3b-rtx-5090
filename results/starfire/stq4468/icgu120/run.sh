set -euo pipefail
umask 022
ulimit -c 0
: "${GPUQ_JOB_DIR:?}"
cd /tmp/opencode/starfire/stq4468
export LD_LIBRARY_PATH=/run/opengl-driver/lib CUDA_MODULE_LOADING=LAZY
out="$PWD/runs/$GPUQ_JOB"
mkdir "$out"
exec >"$out/progress.log" 2>&1
if systemctl is-active --quiet foxfire-qwen4;then exit 2;fi
p=long/icgu120
sha256sum -c "$p/lock"
model=/home/celes/.local/share/starfire/packs/58b1cbd6/Qwen4-35B-A3B-STQ-4.000bpw-24GB.basalt
private=$(mktemp -d)
export FIXED_DATA="$private/fixed.bin"
nvidia-smi --query-gpu=timestamp,clocks.sm,clocks.mem,power.draw,temperature.gpu,utilization.gpu --format=csv,noheader,nounits -lms 100 >"$out/clocks.csv" &
sampler=$!
trap 'echo "exit $? $(date -Is)";kill "$sampler" || :;rm -f "$FIXED_DATA";rmdir "$private"' EXIT
mark(){ echo "$1 $(date +%s.%N)"|tee -a "$out/phases"; }
live(){
    mark "$1"
    timeout 80 python3 -B "$p/controlled.py" "$out/$1" "$model" "${1#*-}" 0
}
live 0-capture
test -s "$FIXED_DATA"
bin=$PWD/$p/fixed/bin/basalt
mark timing
REPLAY_FIXED=1 timeout 45 "$bin" >"$out/timing"
for arm in 0 1;do
    mark fixed$arm
    ONE_ARM=$arm REPLAY_FIXED=1 CUDA_INJECTION64_PATH="$PWD/$p/profile.so" STARFIRE_PROFILE="$out/fixed$arm.kernels" timeout 30 "$bin" >"$out/fixed$arm"
done
mark counters
ncu=/nix/store/06y381q4rmrzsabv41h1f1ryx79z7g6x-cuda13.4-nsight_compute-2026.3.1.2/bin/ncu
metrics=smsp__warp_issue_stalled_no_instruction_per_warp_active.pct,smsp__warps_issue_stalled_no_instruction.sum,smsp__inst_executed.sum,sm__cycles_elapsed.avg.per_second,gpu__time_duration.sum
COUNTERS=1 REPLAY_FIXED=1 timeout 70 "$ncu" --profile-from-start off --clock-control none --cache-control none --kernel-name 'regex:.*exl3_pair_bands_v8_dev_kernel.*' --metrics "$metrics" --csv --print-units base --log-file "$out/ncu.csv" "$bin" >"$out/ncu.log" 2>&1 || echo "inspect ncu"
for name in 1-A 2-C 3-C 4-A diag0-A diag1-B diag2-C diag3-C diag4-B diag5-A;do live "$name";done
mark done
python3 -B "$p/validate.py" "$out"
grep -q '^exact$' "$out/timing"
grep -q smsp__ "$out/ncu.csv"
echo pass > "$GPUQ_JOB_DIR/verdict"
