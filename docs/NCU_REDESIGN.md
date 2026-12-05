# Nsight Compute redesign (OVERDRIVE phase 2, FEAT-006)

Nothing here ran on a GPU. Evidence classes are named per claim: **source-derived** (read from `work/upstream/basalt` at bd262913), **log-derived** (engine stderr and executor results of Campaign O), **measured** (nsys export, step walls), **compiled** (built on gremlin-1, never run). No claim below is a runtime-dispatch or performance result of ncu.

## 1. What happened in Campaign O

| plan | engine | step | limit | outcome | log-derived facts |
|---|---|---|---|---|---|
| o-03-ncu-hc8 | control A | ncu_probe (`hc8_(down\|up\|norm)_kernel`, 1 launch, 1 metric, 726-token prompt, 2 new) | 80 s | killed at the limit; a `.ncu-rep` was written (one profiled launch) | stderr ends at `basalt verify: captured the 1-token window (...), 360 programmatic dependent launches`; the engine had logged `hc: ... checked bit for bit against the plain read`; prefill 725 tokens under ncu 3131.7 ms (231.5 tok/s) |
| o-04-ncu-decode-kernels | control A | ncu_decode (regex of 5 decode kernels, `--launch-skip 200`, 30 launches, 8K prompt, 64 new) | 170 s | killed at the limit; no `.ncu-rep` | same last line; prefill 7662 tokens under ncu 27455.8 ms (279.1 tok/s), against a whole unprofiled 8K step of 6 to 8 s |

Raw files (gitignored, `results/overdrive/raw/co-w1-r1`): `o-03-ncu-hc8/ncu_probe.stderr` SHA-256 `ffc5a6d8e97924a9a73d368af77f63ff01cd17de10684ca7f8e280f4c462ef7c`, `o-04-ncu-decode-kernels/ncu_decode.stderr` `214ac23f0b14ba17abb70c36422c1964e2369218e69eac8b3098dccb874ddc6a`, `o-07-candidate-smoke/nsys_up_dec8K.sqlite` `4d67060cea29a3bdc8d9beedebf514f8b1b984e5697e81063b9e65b5e32a16ac`; committed export `results/overdrive/nsys/nsys_up_dec8K.json` `b75efefbbde213d838259a2b0022e217aa0987e8551f0588fdac594bea26525d`.

## 2. UP hotspots (measured, nsys, 8K decode, UP 91d60ed1, 19 verify rounds)

Round period median 4555.7 us, GPU idle between rounds 27 us. Per window (decode phase) launches and summed kernel ms: `hc_fused_kernel` 1539 (19.5 ms; `<2,false>` 1053, 13.6 ms), `mkmid_a3b::k_mid<2,14,14,14,false>` 390 (10.8 ms; all T: 570, 15.6 ms), `native_gu_multi_kernel<40,false,128>` 760 (10.0 ms), `native_small_q80_kernel` (output head, 177 launches, 12.6 ms), `native_down_sub8_kernel<40,true,32>` 760 (6.1 ms), `gdn_commit_layers_dyn_kernel` 19 (5.8 ms), `native_mmvq_multi_kernel<Q6K...>` 1946 (5.2 ms), `dense_tc_one_kernel<14,24>` 570 (3.9 ms). Per round: 81 hc_fused, 30 k_mid, 40 gu, 40 down. The 8K step is dominated by **graph launches** (56 `cudaGraphLaunch` in the export).

Finding: UP's routed down kernel is `native_down_sub8_kernel`, not `native_down_multi_kernel`. Campaign O's `DECODE_REGEX` named `native_down_multi_kernel` (control engine's name); on UP that name would match nothing. The new cells use the UP names.

The nsys export of the UP run (`--trace=cuda,nvtx,osrt`) has **no `NVTX_EVENTS` table** (log-derived: whether NVTX was compiled in is not known; `trace.hpp` compiles it out when the toolkit has no `nvtx3/nvToolsExt.h`).

## 3. Stall hypothesis (source-derived plus log-derived; NOT proven)

1. `hc_fused_kernel` is one CTA per SM and a work queue handed on through global-memory counters; it needs every CTA's items to be reachable (`hc_fused.hpp`), and it is chained by programmatic dependent launch with `k_mid`. `k_mid` "needs every CTA resident" and "must be launched with the stream drained of kernels that wait on later work (it is a programmatic dependent of the first read and the second read is its dependent)" (`mid_chain.hpp`); a hand-off wait that passes its bound (2 s, `MKB_NS`) sets an abort word and falls through (`wait_abort.hpp`).
2. The decode graph keeps side branches at stream priority -5 (engine log) and has device-side waits in `mid_chain` helpers.
3. ncu kernel replay serializes launches, saves and restores memory around multi-pass replay and runs each kernel alone. A persistent kernel that expects a neighbour (PDL dependent, side-branch producer) to run concurrently can wait until its bound (2 s per wait) per pass, per launch. That would look like a profiler that "went silent": 1 profiled launch, then nothing until the limit.
4. o-03 profiled one launch from the **eager** setup (`hc8_*`, outside the fused read) and stalled afterwards; o-04 with `--launch-skip 200` never reached its first target in 170 s, while its prefill alone took 27.5 s under interception.

Alternatives not excluded: (a) with `--launch-skip` large, ncu intercepts every launch of the 30-chunk prefill (about 388k kernels in the UP trace's prefill), so the time went to counting, not to a stall; (b) the unmeasured per-launch cost was far above the 3 s upper bound. The three probes below separate these.

## 4. Methodology, cheapest and most isolated first

| id | method | what it decides |
|---|---|---|
| A `o2-ncu-graph-probe` | `ncu --graph-profiling graph`, 726-token prompt, 2 new tokens, one metric (`gpu__time_duration.sum`), `--launch-count 1`, cache-control none (a graph is one workload) | whether a graph launch profiles at all |
| B `o2-ncu-eager-count` then `o2-ncu-eager-probe` | engine `--no-capture --no-pool`, nsys counting step, then ncu with `--nvtx --nvtx-include basalt@decode_window]` when the count shows NVTX rows, else a `--launch-skip` taken from the counted launch order; `--launch-count 3` | which kernels the eager path reaches and whether eager launches profile |
| C `o2-ncu-replay-*` | the compiled parity programs of flake output `basalt-ncu-replay`, one cell per kernel family, `--kernel-name regex`, `--launch-count 3`, cache-control all | the final method: a process of seconds, root only for it |

Constraints found in source that shape B:
* `--no-capture` is refused unless `--no-pool` is also given (`token_path.cpp`: the eager `session_token` has no CPU expert pool hook, so routed experts would contribute nothing). The eager run is therefore a different model (a GPU-only floor).
* `hc_fused_read` and `mid_chain` are called only from `decode/verify/record_layer.cpp`, `record_head.cpp` and `decode/mtp/forward.cpp`, which are graph-capture paths. **The eager path does not launch `hc_fused_kernel` or `k_mid`** (source-derived; the counting step confirms by names against the UP nsys export). B can only profile the kernels the eager path has (`hc8_*`, the grouped expert kernels of `session_token` where they exist); `hc_fused` and `k_mid` go to C.
* `--stage-timing` requires `--no-capture`; not used.

Metric choice: A uses `gpu__time_duration.sum` only. B and C use the groups `time`, `memory_throughput`, `occupancy`, `warp_stalls` of `tools/wildfire/nsight/metrics.py` (all validated against the GB202 query list). `--clock-control none` everywhere (no change of GPU clocks or driver state). `--cache-control all` in B and C (every decode layer reads different weights: cold-cache bytes); `none` in A (a graph is one workload, there is no per-kernel flush).

Privilege: scoped to the profiled process. No profiling-permission, driver, sysctl or unit change; if the unit itself has to be root again, the approved secret-masking drop-in pattern (`b09c5dd9...`) is the fallback and needs a new owner approval. Nothing is authorized or recorded here.

## 5. Step limits (tools/wildfire/ncu_plans.py `derive_limit`)

`limit = ceil10(start + prompt_tokens / ncu_prefill_tok_per_s + per_launch_s * launches + fixed_s)`, where `start` = 18.7 s (measured: slowest first engine start of Campaign O, `dec8K_A1`, which includes an unprofiled 8K prefill and 128 new tokens, so it overstates a 726-token start), `ncu_prefill_tok_per_s` = 231.5 (measured under ncu, o-03), `per_launch_s` = 3.0 and `fixed_s` = 20 (**stated upper bounds, not measured**: the Campaign O values, never confirmed because no profiled run progressed). C has no engine: `start` = 30 s (stated: no parity program was ever run in this repository; unmeasured). Results are recorded in each cell's `limit_derivation`; the largest is below the 170 s that o-04 was killed at, and each step is at most 5 % and each plan at most 25 % of the 2,700 s window ceiling (tests). A limit that is hit ends the chain: no raise-and-retry.

Decision rule: A passes -> B localizes inside the graph path with what the eager path has; A fails -> go to B; in every case the hot fused kernels (`hc_fused`, `k_mid`) are profiled only by C. If A passes with a graph workload report but B/C kernels show different times, the C numbers are the instrumented isolated ones, never production timings.

## 6. (C) feasibility per kernel (source-derived; compiled output in `identities.json` NCUREPLAY, never run)

The harness is not a new patch: upstream already ships GPU parity programs that launch each kernel outside any graph with plain device buffers and real geometry (`hc_fused_parity`, `mid_chain_parity`, `native_grouped_parity`, `dense_tc_parity`, `hc8_parity`, `dec_commit_parity`, `q80_vhead_parity`, `q6k_head_parity`). Flake output `basalt-ncu-replay` is `basalt-upstream-cpu-tests` (UP source, `series.upstream`) without the check phase, shipping them as `bin/ncu_replay_<name>`. Inputs are synthetic random weights of the real shapes, **not the pack's weights** (the plan's "loads one layer's real weights from the pack" is not done: it needs a loader that does not exist in the tree and a new patch; deferred). Kernel results are timing and stall counters for real shapes; values depend on data only through memory access, not on weights' values for these kernels (an assumption, not tested).

| kernel | program | plain buffers | note |
|---|---|---|---|
| `hc_fused_kernel` | `hc_fused_parity 3 1 8 --check-only` | yes | persistent: runs alone, all CTAs resident; PDL neighbour absent |
| `k_mid` | `mid_chain_parity 3` | yes | the program builds the first read and second read around it (same PDL chain, in its own small graph) |
| `native_gu_multi_kernel`, `native_down_sub8_kernel` | `native_grouped_parity --bench` | yes | |
| `dense_tc_one/tile_kernel` | `dense_tc_parity --bench-only` | yes | |
| `hc8_*` | `hc8_parity --a3b` | yes | |
| `gdn_commit_layers_dyn_kernel` | `dec_commit_parity` | yes | |
| output head | `q80_vhead_parity`, `q6k_head_parity` | yes | UP uses `native_small_q80_kernel` / `native_mmvq_multi_kernel` |
| `dm_*` device-planned MoE tail | none | **needs engine state** (Verifier, residency table, `DmPlan`) | off when every expert is resident (as in all measured runs); profiled via B if ever needed |
| `dec_moe_parity` | not built here | needs the multi-card build branch of CMakeLists (line 2523 is inside a condition) | not shipped |

The programs' own checks run before the profiled launches. `--kernel-name regex` selects only the target family, so no launch-skip is used. A parity program run as profiled process is a different workload from the engine: the numbers say how the kernel behaves isolated, which is exactly the contrast with A and B.

## 7. Not reached

* No ncu, nsys, engine or GPU run (owner constraints): every claim about whether graph or eager launches profile is open until A and B run in a window.
* The pack's real weights are not loaded by C (see section 6).
* NVTX presence in the UP build is unknown until `o2-ncu-eager-count` runs; the selector is therefore `selector_pending` in the eager probe cell.
* The `--graph-profiling graph` report layout is assumed in `tests/wildfire/test_nsight_parsers.py` (synthetic); `parse_ncu.py` needed no change.
