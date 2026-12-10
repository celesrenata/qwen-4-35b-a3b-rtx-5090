# AS-03 baseline profile of mkmid_a3b::k_mid's int8-row pair phase: bench timings (chain, pair only, ceilings) on random and on real
# tensors at T = 1, 3, 8, then ncu of k_mid (chain and pair only).  Verdict from measured fields.
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
BIN=/nix/store/h18f7fraadmi2c37p55pb8xfyx00rbkc-basalt-qwen4-as03-bench-0.7.2
BIN_SHA=b3e54d6d29faf0a72b514d0e72350a7f6acadccb12812715914f55f681a8c5b5
NCU=/nix/store/06y381q4rmrzsabv41h1f1ryx79z7g6x-cuda13.4-nsight_compute-2026.3.1.2/bin/ncu
TEN=/var/lib/foxfire/aftershock/as03/tensors
J=$GPUQ_JOB_DIR
[ "$(sha256sum $BIN/bin/mid_chain_parity | cut -d" " -f1)" = "$BIN_SHA" ] || { echo hash >&2; exit 2; }
echo "bench binary $BIN/bin/mid_chain_parity sha256 $BIN_SHA" | tee $J/binary.txt
# the tensors are the extracted ones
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
$BIN/bin/mid_chain_parity --a3b-parity > $J/parity.log 2>&1; prc=$?; echo "a3b-parity rc=$prc" | tee -a $J/parity.log
$BIN/bin/mid_chain_parity --a3b-bench-i8 > $J/bench_rand.log 2>&1 || bad=1
$BIN/bin/mid_chain_parity --a3b-bench-i8 --weights $TEN > $J/bench_real.log 2>&1 || bad=1
$BIN/bin/mid_chain_parity --a3b-bench-i8 --weights $TEN > $J/bench_real2.log 2>&1 || bad=1
# ncu: the k_mid launches of one window width, cold (ncu flushes caches between passes); modes 1 = chain, 2 = pair only
SECT="--section SpeedOfLight --section MemoryWorkloadAnalysis --section WarpStateStats --section LaunchStats --section Occupancy --section SchedulerStats"
MET=gpu__time_duration.sum,dram__bytes_read.sum,dram__throughput.avg.pct_of_peak_sustained_elapsed,fbpa__dram_read_bytes.sum,lts__t_sectors_srcunit_tex_op_read.sum,lts__t_sectors_srcunit_tex_op_read_lookup_hit.sum,lts__t_requests_srcunit_tex_op_read.sum,l1tex__data_bank_conflicts_pipe_lsu_mem_shared_op_ld.sum,l1tex__data_pipe_lsu_wavefronts_mem_shared_op_ld.sum,l1tex__data_bank_conflicts_pipe_lsu_mem_shared.sum,l1tex__data_pipe_lsu_wavefronts_mem_shared.sum,launch__registers_per_thread,sm__warps_active.avg.pct_of_peak_sustained_active,smsp__inst_executed.sum,smsp__warp_issue_stalled_long_scoreboard_per_warp_active.pct,smsp__warp_issue_stalled_barrier_per_warp_active.pct,smsp__warp_issue_stalled_short_scoreboard_per_warp_active.pct,smsp__warp_issue_stalled_math_pipe_throttle_per_warp_active.pct,smsp__warp_issue_stalled_lg_throttle_per_warp_active.pct,smsp__warp_issue_stalled_mio_throttle_per_warp_active.pct,smsp__warp_issue_stalled_wait_per_warp_active.pct,smsp__warp_issue_stalled_no_instruction_per_warp_active.pct,smsp__warp_issue_stalled_membar_per_warp_active.pct,smsp__warp_issue_stalled_sleeping_per_warp_active.pct
for m in 1 2; do
  nm=chain; [ $m = 2 ] && nm=pair
  # launches before the profiled ones: the 3 warm-up graph launches and the first rep of the 48 layers are skipped (one rep: 48 launches)
  $NCU --kernel-name regex:k_mid --launch-skip 96 --launch-count 6 --cache-control all --clock-control none $SECT --metrics $MET --print-metric-instances values -f -o $J/ncu_$nm \
      $BIN/bin/mid_chain_parity --a3b-bench-i8 --weights $TEN --bench-t 1 --bench-modes $m --bench-reps 1 > $J/ncu_$nm.log 2>&1 || bad=1
  $NCU -i $J/ncu_$nm.ncu-repz --page details --csv --print-metric-instances values > $J/ncu_$nm.details.csv 2>$J/ncu_$nm.details.err || bad=1
  $NCU -i $J/ncu_$nm.ncu-repz --page raw --csv --print-metric-instances values > $J/ncu_$nm.raw.csv 2>$J/ncu_$nm.raw.err || bad=1
  $SERVE_PY/bin/python3 /var/lib/foxfire/aftershock/as03/as03_ncu_summary.py $J/ncu_$nm.raw.csv --json $J/ncu_$nm.summary.json > $J/ncu_$nm.summary.txt 2>&1 || bad=1
done
# the verdict: every bench log has a timing row (us/layer, a number) for chain and pair only at T = 1, 3, 8 and the three ceilings; the
# parity guard passed; both ncu reports hold k_mid rows with a measured duration and DRAM byte count
$SERVE_PY/bin/python3 - <<PY > $J/verdict.why 2>&1 && echo pass > $J/verdict || echo fail > $J/verdict
import re, sys, csv
J = "$J"
ok = True
def need(c, msg):
    global ok
    print(("ok   " if c else "FAIL ") + msg)
    ok = ok and c
need(open(J + "/parity.log").read().rstrip().endswith("rc=0"), "a3b-parity rc=0")
for f in ("bench_rand", "bench_real", "bench_real2"):
    t = open(J + "/" + f + ".log").read()
    for T in (1, 3, 8):
        for nm in ("mid_chain (pair + recurrence)", "mid_chain pair only"):
            m = re.search(r"^\s+%d\s+%s\s+([0-9.]+)\s+([0-9.]+)\s*$" % (T, re.escape(nm)), t, re.M)
            need(bool(m) and float(m.group(1)) > 0 and float(m.group(2)) > 0, "%s T=%d %s timing" % (f, T, nm))
    for nm in ("bulk ring, 1 slot", "bulk ring, 2 half-tile slots", "coalesced uint4"):
        m = re.search(r"ceiling: %s.*?\s([0-9.]+)\s+([0-9.]+)\s*$" % nm, t, re.M)
        need(bool(m) and float(m.group(2)) > 0, "%s ceiling %s" % (f, nm))
    need("a3b bench: no error" in t, f + " finished without a CUDA error")
need("real int8-row tensors" in open(J + "/bench_real.log").read(), "bench_real used the real tensors")
import json
for nm in ("chain", "pair"):
    j = json.load(open(J + "/ncu_%s.summary.json" % nm))
    m = j["metrics"]
    need(j["launches"] >= 1, "ncu %s: %d k_mid launches" % (nm, j["launches"]))
    for k in ("gpu__time_duration.sum", "fbpa__dram_read_bytes.sum", "launch__registers_per_thread"):
        need(m.get(k, 0) > 0, "ncu %s: %s measured: %s" % (nm, k, m.get(k)))
sys.exit(0 if ok else 1)
PY
cat $J/verdict.why
exit 0
