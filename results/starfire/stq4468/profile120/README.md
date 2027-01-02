# STARFIRE under 16-client contention

**Target verification dominates the 16-slot priority run.** Per 32,768 generated tokens, verification took 9.528 seconds of 12.933 seconds elapsed. The draft interval took 1.230 seconds. When all 16 slots were active the respective means were 20.64 and 2.70 ms per verifier group. Three quarters of rejected proposals came from fresh code. Keep the existing production configuration.

[Measurements and run order](RESULTS.md) · [Acceptance by draft position](DEPTH.md) · [Measurement patch](profile.patch) · [Restored service](split/after.json)

## What the replay measures

The normal run offered 34,201 proposals in 6,714 slot windows, accepted 26,310 and rejected 7,891. Of those rejections 7,832 were inside the remaining output budget. An additional 318 verification rows were beyond the useful output limit, including 59 rejections and 259 accepted but unconsumed proposals. Three output tokens came during admission, outside these windows.

A diagnostic oracle reads frozen greedy outputs and compares them with the actual proposals. It shortens the verifier input at the first mismatch or the output budget, always retaining the anchor. It never substitutes a reference token for the target output. Both arms read the same reference files. This is a profiling-only build with required instrumentation and reference paths. It cannot schedule unknown requests.

The oracle reduced verification by **1.041 seconds (10.9%)** and elapsed time by **1.111 seconds (8.6%)**. Both orders agreed. This measures a change to the whole run. The oracle also removes unused end rows, changes future draft choices and runs 475 groups versus 480. It trimmed 8,561 of its own proposals. Shared kernels have no isolated stopwatch for a rejected row. Do not interpret the difference as an exact per-rejection cost or a deployable gain.

## Kernel evidence

CUPTI concurrent kernel records use the same timestamp source as the serve-loop markers. Each group has a verifier interval, acceptance/setup, commit submission and a draft interval that includes emission, draft_batch and slot completion. A kernel belongs to the interval in which it starts. Host timings include waits. Grouped verification includes 3,072 forced prompt rows. Startup, warmups, standalone prefill and unmarked work are outside the phase kernel tables. Wall time includes the timed queue's standalone prefill and final drain.

Draft-phase kernels excluding names containing commit summed to 1.167 seconds. Deferred state commits added 1.130 seconds of concurrent kernel durations. These sums overlap heavily. In the separate trace their combined GPU time with overlaps counted once was 1.202 seconds. This is a phase-based attribution, so asynchronous launches can cross boundaries.

The STQ routed projections use Basalt's exl3_pair kernels in this pin. A [second profiler](split/profile.cpp) records grid width and validates the in → gate/up → mid → down → out sequence from src/kernels/cuda/exl3_kernels.cu. Each group had 40 launches per projection. Banded gate/up uses grid X 32, the sparse row variant uses 64, and banded down uses 64. Kernel order resolves the ambiguous width. Gate/up took 2.503 seconds and down 1.971 seconds in that normal run. The mirrored trace measured 4.482 seconds combined on average. Summed kernel durations include overlapped work and must not be added to host intervals.

## Controls and limitations

Use the [16-slot priority workload](../latency120/METHOD.md), immediate refill, adaptive 8–16 lookup, all 10,240 STQ experts on one RTX 5090, greedy DFlash2 and 4,096 context. Each process uses two excluded warmups, then 64 fresh requests in Python, Go, TypeScript or Rust, 32 Python edits and 32 repetitive generations. Prompts repeat. Each response contains 256 tokens. [Protocol replay](screen.py) checked archived slot assignments and responses before GPU use. The initial launch stopped after warmup on a missing driver import, documented in launch/. It contributed no timed records.

The main runs used normal, oracle, oracle, normal order. Separate normal and oracle traces split the projections. All six runs passed reference ID checks, and CUPTI reported zero dropped or invalid records. Profiling overhead matters. Normal throughput was about 2,534 tokens/s versus roughly 2,740 on the [earlier untimed-by-CUPTI control](../pace120/RESULTS.md). Use within-profile comparisons. Production and long-context throughput cannot be inferred.

[Basalt PR 5880](https://github.com/jesdga95/basalt/pull/5880) concerns window accounting at admission. Counts here reconcile group records per request against BDONE and separately check the full token stream. [PR 5892](https://github.com/jesdga95/basalt/pull/5892) covers launch dependencies in DFlash2 and Q8 kernels. [Issue 2937](https://github.com/jesdga95/basalt/issues/2937) reports a different long-context environment. This run keeps expert residency and context fixed. No upstream change was applied.

## Next test

Replay a confidence-based stopping rule on fresh coding before another GPU comparison. Positions 2–4 account for 3,240 in-budget rejections on fresh code. Positions 8–15 account for only 78. A blanket width reduction would also discard many accepted edits and repetitions. Gate/up is the larger individual projection and deserves a separate matched kernel test.

Run `bash verify.sh` here with the adjacent latency120 archive. It checks the recorded build locks, both raw streams per mode in the primary comparison, the projection split, exact outputs and restoration. GPU build scripts refer to original local object files under /tmp/opencode/starfire/stq4468. No service changes were installed.
