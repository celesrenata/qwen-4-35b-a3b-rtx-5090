set -euo pipefail
umask 022
ulimit -c 0
: "${GPUQ_JOB_DIR:?submit through gpuq}"
cd /tmp/opencode/starfire/stq4468
export LD_LIBRARY_PATH=/run/opengl-driver/lib CUDA_MODULE_LOADING=LAZY
out="$PWD/runs/$GPUQ_JOB"
mkdir "$out"
exec >"$out/progress.log" 2>&1
trap 'echo "exit $? $(date -Is)"' EXIT
date -Is
if systemctl is-active --quiet foxfire-qwen4; then exit 2; fi
sha256sum -c binaries.sha256
sha256sum -c long/gap/checksums
sha256sum -c long/fold120/lock
nvidia-smi --query-gpu=name,driver_version,power.limit,memory.free --format=csv
nv=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt
stq=/home/celes/.local/share/starfire/packs/58b1cbd6/Qwen4-35B-A3B-STQ-4.000bpw-24GB.basalt
bench() {
    local label=$1 build=$2 depths=$3 reps=$4 pack=$stq
    local dir="$out/$label" engine="$PWD/$build/bin/basalt"
    if [[ $build == stock ]]; then pack=$nv; fi
    echo "$(date -Is) $label $build"
    mkdir "$dir"
    local -a runner=()
    if [[ $label == profile-* ]]; then
        runner=(env STARFIRE_ENGINE="$engine" STARFIRE_PROFILE="$dir/kernels.txt")
        engine="$PWD/long/gather120/profile32-engine"
    fi
    local -a cmd=("${runner[@]}" "$PWD/port/bin/basalt-bench" --engine "$engine" --model "$pack"
        --fixtures "$PWD/port/data/bench" --seed 4468 -p "$depths" -r "$reps"
        -o json --logs "$dir" -- --kv nvfp4 --max-context 73728 --prefill "$cap" --spec 0 --prompt-cache 0 --adapt-every 0 --expert-cache 10240
        --expert-profile "$PWD/port/data/profiles/qwen4exp-40x256.prof")
    printf '%q ' "${cmd[@]}" >"$dir/command"
    "${cmd[@]}" >"$dir/result.json" 2>"$dir/bench.log" || return 1
    if [[ $label == profile-* ]]; then gzip -1 "$dir/kernels.txt.trace"; fi
    nvidia-smi --query-gpu=power.limit,temperature.gpu,memory.free --format=csv
}
p=long/fold120
A=long/gather120/tile4Limit
B=$p/wave
for arm in A B;do
    build=${!arm}
    STARFIRE_CAPTURE=1 "$build/bin/moe_stq_test" 3>&1 >"$out/$arm.parity" 2>&1 |sha256sum >"$out/$arm.digest"
    ! grep -q FAIL "$out/$arm.parity" || exit 3
    grep -q 'FP16 gather exact PASS' "$out/$arm.parity"
    grep -q 'Two-expert boundary exact PASS' "$out/$arm.parity"
    test "$(grep -c '52 / 52 PASS' "$out/$arm.parity")" = 2
    if grep -q '^e3b0c442' "$out/$arm.digest";then exit 4;fi
done
cmp "$out/A.digest" "$out/B.digest"
for cap in 8192 33536;do
    for arm in A B;do
        echo "$(date -Is) check $arm $cap"
        python3 -I "$p/match.py" "$out/check-$cap-$arm" "${!arm}" "$cap" "$stq"
    done
    python3 -I "$p/check.py" "$out" "$cap"
done
i=0
for order in AB BA AB BA;do
    i=$((i+1))
    cap=8192
    if [[ $i == 2 || $i == 3 ]];then cap=33536;fi
    for j in 0 1; do
        arm=${order:$j:1}
        bench "$i-$arm" "${!arm}" 65536 4
    done
done
python3 -I "$p/check.py" "$out"
echo pass >"$GPUQ_JOB_DIR/verdict"
