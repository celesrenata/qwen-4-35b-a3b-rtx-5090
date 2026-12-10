# AS-03 candidates for mkmid_a3b::k_mid's int8-row pair ring: byte-identity of the raw outputs against the as03b baseline (real and random
# weights, T=1..8, 8 layers), interleaved bench (base, c0..c4, base) x3 on the real tensors, ncu of the baseline and of the fastest
# bit-identical candidate.  Verdict from measured fields: any differing dump, missing timing or missing ncu metric fails it.
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
declare -A BIN SHA
BIN[base]=/nix/store/hf83zz0y1ih6mwjiv6xm7rj82xdk8fkq-basalt-qwen4-as03-bench-0.7.2
SHA[base]=ef707cd0bb30fed034d0c2c14b9afb6c4329346a86522ea40ca8206c202a16b8
BIN[c0]=/nix/store/10s9r9qlzbz6cs5bkgd6rx3amk2xvmi1-basalt-qwen4-as03-c0-0.7.2
SHA[c0]=8c4bca5717445d3001110b151e9a1dd4484c149b7fc8a88387679718b5bb4e6f
BIN[c1]=/nix/store/8byzmhjaqh1gn4r1c48kwaki3pl5i28r-basalt-qwen4-as03-c1-0.7.2
SHA[c1]=2fafbcc2ef938c9cda5c4946b14b1a5f5d6d16df27d4a1cbb729bfb1fca9eb4f
BIN[c2]=/nix/store/i6zlmncl58w46s125m4z2dayvf5k3sr7-basalt-qwen4-as03-c2-0.7.2
SHA[c2]=59d6643d45cfabf24f5a7f3a514ce8c08f03345c0c99f272c83817da5f2a443b
BIN[c3]=/nix/store/mb45phbmpgi8xh6vdlx96lsyc66ibyb4-basalt-qwen4-as03-c3-0.7.2
SHA[c3]=bccb4443ccbec10ecf9e58402c5a783415799d9c8df40871ac15d0ebb87283d7
BIN[c4]=/nix/store/a7cd8k2w0l6yd1dl16vrqvbhmimcalp4-basalt-qwen4-as03-c4-0.7.2
SHA[c4]=7ef4a90a967b632e61b3431a539b2fa1feb44e88fce6c1c21c6743cca04f6f53
NCU=/nix/store/06y381q4rmrzsabv41h1f1ryx79z7g6x-cuda13.4-nsight_compute-2026.3.1.2/bin/ncu
TEN=/var/lib/foxfire/aftershock/as03/tensors
J=$GPUQ_JOB_DIR
NAMES="base c0 c1 c2 c3 c4"
for n in $NAMES; do
  [ "$(sha256sum ${BIN[$n]}/bin/mid_chain_parity | cut -d" " -f1)" = "${SHA[$n]}" ] || { echo "hash $n" >&2; exit 2; }
  echo "$n ${BIN[$n]}/bin/mid_chain_parity sha256 ${SHA[$n]}" | tee -a $J/binary.txt
done
$SERVE_PY/bin/python3 - <<PY || { echo tensor-hash >&2; exit 2; }
import json, hashlib, sys
s = json.load(open("$TEN/SHA256SUMS.json"))
for n, v in s["files"].items():
    h = hashlib.sha256(open("$TEN/" + n, "rb").read()).hexdigest()
    if h != v["sha256"]: sys.exit(n)
print("tensors ok", len(s["files"]))
PY
nvidia-smi --query-gpu=name,clocks.sm,clocks.mem,clocks.max.sm,power.draw,temperature.gpu --format=csv | tee $J/gpu.txt
bad=0
# 1. dumps (no timing: modes 0), real and random weights
for n in $NAMES; do
  ${BIN[$n]}/bin/mid_chain_parity --a3b-bench-i8 --weights $TEN --bench-modes 0 --a3b-i8-dump $J/dump_${n}_real.bin > $J/dump_${n}_real.log 2>&1 || bad=1
  ${BIN[$n]}/bin/mid_chain_parity --a3b-bench-i8 --bench-modes 0 --a3b-i8-dump $J/dump_${n}_rand.bin > $J/dump_${n}_rand.log 2>&1 || bad=1
  sha256sum $J/dump_${n}_real.bin $J/dump_${n}_rand.bin >> $J/dump_sha256.txt
done
# the dump must be deterministic: the baseline twice
for w in real rand; do
  ${BIN[base]}/bin/mid_chain_parity --a3b-bench-i8 $( [ $w = real ] && echo "--weights $TEN" ) --bench-modes 0 --a3b-i8-dump $J/dump_base_${w}_again.bin > $J/dump_base_${w}_again.log 2>&1 || bad=1
  if cmp $J/dump_base_$w.bin $J/dump_base_${w}_again.bin > $J/cmp_base_$w.txt 2>&1; then echo identical > $J/cmp_base_$w.res; else echo DIFFERENT > $J/cmp_base_$w.res; fi
done
for n in c0 c1 c2 c3 c4; do
  for w in real rand; do
    if cmp $J/dump_base_$w.bin $J/dump_${n}_$w.bin > $J/cmp_${n}_$w.txt 2>&1; then echo identical > $J/cmp_${n}_$w.res; else echo DIFFERENT > $J/cmp_${n}_$w.res; fi
  done
done
# 2. bench: 3 interleaved rounds, base c0 c1 c2 c3 c4 base, chain + pair only, T = 1, 3, 8, real tensors
for r in 1 2 3; do
  for n in base c0 c1 c2 c3 c4 base; do
    k=$n; [ $n = base ] && [ -e $J/bench_base_r$r.log ] && k=base2
    ${BIN[$n]}/bin/mid_chain_parity --a3b-bench-i8 --weights $TEN --bench-modes 3 > $J/bench_${k}_r$r.log 2>&1 || bad=1
  done
done
# 3. the fastest bit-identical candidate by the mean chain time at T=1 (measured), then ncu of it and of the baseline
BEST=$($SERVE_PY/bin/python3 - <<PY
import re, glob
J = "$J"
def chain(n):
    v = []
    for f in glob.glob("%s/bench_%s_r*.log" % (J, n)):
        m = re.search(r"^\s+1\s+mid_chain \(pair \+ recurrence\)\s+([0-9.]+)", open(f).read(), re.M)
        if m: v.append(float(m.group(1)))
    return sum(v) / len(v) if v else 1e9
best, bt = "none", 1e9
for n in ("c1", "c2", "c3", "c4"):
    ok = all(open("%s/cmp_%s_%s.res" % (J, n, w)).read().strip() == "identical" for w in ("real", "rand"))
    t = chain(n)
    if ok and t < bt: best, bt = n, t
print(best)
PY
)
echo "best bit-identical candidate: $BEST" | tee $J/best.txt
SECT="--section SpeedOfLight --section MemoryWorkloadAnalysis --section WarpStateStats --section LaunchStats --section Occupancy --section SchedulerStats"
MET=gpu__time_duration.sum,dram__bytes_read.sum,dram__throughput.avg.pct_of_peak_sustained_elapsed,fbpa__dram_read_bytes.sum,lts__t_sectors_srcunit_tex_op_read.sum,lts__t_requests_srcunit_tex_op_read.sum,l1tex__data_bank_conflicts_pipe_lsu_mem_shared_op_ld.sum,l1tex__data_pipe_lsu_wavefronts_mem_shared_op_ld.sum,l1tex__data_bank_conflicts_pipe_lsu_mem_shared.sum,l1tex__data_pipe_lsu_wavefronts_mem_shared.sum,launch__registers_per_thread,sm__warps_active.avg.pct_of_peak_sustained_active,smsp__inst_executed.sum,smsp__warp_issue_stalled_long_scoreboard_per_warp_active.pct,smsp__warp_issue_stalled_barrier_per_warp_active.pct,smsp__warp_issue_stalled_short_scoreboard_per_warp_active.pct,smsp__warp_issue_stalled_math_pipe_throttle_per_warp_active.pct,smsp__warp_issue_stalled_lg_throttle_per_warp_active.pct,smsp__warp_issue_stalled_mio_throttle_per_warp_active.pct,smsp__warp_issue_stalled_wait_per_warp_active.pct,smsp__warp_issue_stalled_no_instruction_per_warp_active.pct,smsp__warp_issue_stalled_membar_per_warp_active.pct,smsp__warp_issue_stalled_sleeping_per_warp_active.pct
PROF="base"; [ "$BEST" != none ] && PROF="base $BEST"
for n in $PROF; do
  for m in 1 2; do
    nm=chain; [ $m = 2 ] && nm=pair
    $NCU --kernel-name regex:k_mid --launch-skip 96 --launch-count 6 --cache-control all --clock-control none $SECT --metrics $MET --print-metric-instances values -f -o $J/ncu_${n}_$nm \
        ${BIN[$n]}/bin/mid_chain_parity --a3b-bench-i8 --weights $TEN --bench-t 1 --bench-modes $m --bench-reps 1 > $J/ncu_${n}_$nm.log 2>&1 || bad=1
    $NCU -i $J/ncu_${n}_$nm.ncu-repz --page raw --csv --print-metric-instances values > $J/ncu_${n}_$nm.raw.csv 2>$J/ncu_${n}_$nm.raw.err || bad=1
    $SERVE_PY/bin/python3 /var/lib/foxfire/aftershock/as03/as03_ncu_summary.py $J/ncu_${n}_$nm.raw.csv --json $J/ncu_${n}_$nm.summary.json > $J/ncu_${n}_$nm.summary.txt 2>&1 || bad=1
  done
done
# 4. verdict
$SERVE_PY/bin/python3 - <<PY > $J/verdict.why 2>&1 && echo pass > $J/verdict || echo fail > $J/verdict
import re, os, sys, json
J = "$J"
ok = True
def need(c, msg):
    global ok
    print(("ok   " if c else "FAIL ") + msg)
    ok = ok and c
for n in "base c0 c1 c2 c3 c4".split():
    for w in ("real", "rand"):
        sz = os.path.getsize("%s/dump_%s_%s.bin" % (J, n, w)) if os.path.exists("%s/dump_%s_%s.bin" % (J, n, w)) else 0
        need(sz > 1000000, "dump %s %s written (%d bytes)" % (n, w, sz))
for w in ("real", "rand"):
    need(open("%s/cmp_base_%s.res" % (J, w)).read().strip() == "identical", "baseline dump run twice, %s weights, byte-identical (the dump is deterministic)" % w)
for n in "c0 c1 c2 c3 c4".split():
    for w in ("real", "rand"):
        need(open("%s/cmp_%s_%s.res" % (J, n, w)).read().strip() == "identical", "dump %s vs base, %s weights, byte-identical" % (n, w))
for n in "base c0 c1 c2 c3 c4".split():
    for r in (1, 2, 3):
        fs = [J + "/bench_%s_r%d.log" % (n, r)] + ([J + "/bench_base2_r%d.log" % r] if n == "base" else [])
        for f in fs:
            t = open(f).read()
            for T in (1, 3, 8):
                for nm in ("mid_chain (pair + recurrence)", "mid_chain pair only"):
                    m = re.search(r"^\s+%d\s+%s\s+([0-9.]+)\s+([0-9.]+)\s*$" % (T, re.escape(nm)), t, re.M)
                    need(bool(m) and float(m.group(1)) > 0, "%s T=%d %s timing" % (os.path.basename(f), T, nm))
            need("a3b bench: no error" in t, os.path.basename(f) + " finished without a CUDA error")
best = open(J + "/best.txt").read().split(":")[1].strip()
for n in ["base"] + ([best] if best != "none" else []):
    for nm in ("chain", "pair"):
        j = json.load(open("%s/ncu_%s_%s.summary.json" % (J, n, nm)))
        need(j["launches"] >= 1, "ncu %s %s: %d k_mid launches" % (n, nm, j["launches"]))
        for k in ("gpu__time_duration.sum", "fbpa__dram_read_bytes.sum", "launch__registers_per_thread"):
            need(j["metrics"].get(k, 0) > 0, "ncu %s %s: %s measured: %s" % (n, nm, k, j["metrics"].get(k)))
sys.exit(0 if ok else 1)
PY
cat $J/verdict.why
exit 0
