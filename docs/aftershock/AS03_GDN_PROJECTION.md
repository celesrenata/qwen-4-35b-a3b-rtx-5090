# AS-03: GDN persistent projection rewrite (mkmid_a3b::k_mid, int8-row weights)

Self-contained. Operation AFTERSHOCK, task AS-03. Target: Basalt (C++/CUDA inference engine) running Qwen4-35B-A3B on one RTX 5090 (SM120a, GB202). Engine baseline: c072w (Basalt 0.7.2, R0M-KV pack with int8-row dense projections). This file holds the baseline profile (step FEAT-001), then candidates and the engine result as later steps add them.

Status: complete. Baseline profile (section 4 to 6), candidates c1..c4 benched and byte-compared (section 7), upstream mapping (section 8), engine `as03e` (PAD+HALF) evaluated (section 9), recommendation in section 10: adopt, about 1% graph time, exact output.

## 1. What is being measured

`mkmid_a3b::k_mid` (`src/models/qwen4exp/kernels/mid_chain.cu`) is the persistent kernel that runs one GDN layer's middle: the qkv and z (attn_gate) projection pair, the gated-delta-net recurrence (convolution, state update, normalization), then the output projection (ssm_out). 170 CTAs x 512 threads (one CTA per SM), 128 registers per thread, 101.4 KB dynamic shared memory (the SM120 per-block limit is 99 KB usable plus reserved, so a CTA cannot hold more).

The pair phase streams the qkv (8192 x 2048 int8) and gate (4096 x 2048 int8) weights: 768 tiles of 16 rows x 2048 B = 32 KB, 25.17 MB per layer, plus FP32 per-row scales. Tiles reach shared memory through one `cp.async.bulk` copy each (evict-first L2 policy). Two 256-thread groups take alternate tiles; each group owns one slot (`ns = 2` slots of 32 KB), so a group's next load is issued only after its compute and its 8-warp reduction. Compute is `pair_terms_xr<kNativeI8Row>` in `dense_tc.cu`: int8 `mma` fed by 32-bit shared loads at row stride 2048 B.

There are 30 GDN layers in the 40-block model (`attn_qkv`, `attn_gate` and `ssm_out` exist for 30 layers).

Rules carried from the task: identical weight representation, FP32 recurrent state, bitwise-identical outputs (a candidate keeps the per-warp chunk order and the 8-warp reduction tree). The ~200 us per token figure in the directive is an estimate, not a target.

## 2. Tools built for this step

All in the Basalt tree `/tmp/wt-as03` (branch `as03k`), exported as patches into `.worktrees/as03/patches/overclock/as03b/` (0001 was the int8-row bench; 0002..0005 are this step):

- `mid_chain_parity --a3b-bench-i8`: the mid chain at Qwen4-35B-A3B widths, int8-row weights, 48 distinct layers (more than L2 holds, so cold), launches inside a CUDA graph, 20 reps. Modes: whole chain, pair only (`pair_only`), today's separate `dense_tc_pair` kernel, ceilings. The main() brace bug that stopped the earlier build (`i` not declared) is fixed.
- `--weights DIR`: real int8-row tensors (`L<n>_qkv.bin`, `_gate.bin`, `_out.bin`: codes `[out][in]` then FP32 scale per row; `layers.txt` lists layer numbers). Each of the 48 bench layers uploads its own device copy of one of the real layers (cycling), so every layer's weights are cold.
- `--a3b-i8-dump FILE`: raw bytes of every output buffer (qkv, z, hh, gate, beta, yrec, bo, yq) for T = 1..8 and the first 8 layers, outputs cleared before each launch. Used in job `as03-cand2` to compare candidates bytewise (a stream-ordering defect found in `as03-cand` was fixed by as03b patch 0006).
- `--bench-t T`, `--bench-modes MASK` (1 chain, 2 pair only, 4 dense_tc_pair, 8 dense_tc, 16 ceilings), `--bench-reps N`: restrict the run (used for ncu).
- Ceilings (`mid_ceiling` in `mid_chain.cu`, read-only streams of the same 768 tiles of the pair's bytes, same grid and block as k_mid, no compute): (a) bulk-copy ring, 1 slot of 32 KB per group (k_mid's shape); (b) bulk-copy ring, 2 slots of 16 KB (half tiles) per group; (c) coalesced `ld.global.nc.v4` loads (no shared memory).
- `tools/aftershock/as03_extract_tensors.py`: writes the real tensors from the pack's `dense_i8` section. Pack `Qwen4-35B-A3B-NVFP4.basalt` (kaushikvira-3d7ac372) on esnixi; extracted layers 0, 13, 26, 38 to `/var/lib/foxfire/aftershock/as03/tensors/` with sha256 per file in `SHA256SUMS.json`:

| file | sha256 |
|---|---|
| L0_qkv.bin | f66b32917abcfc23fc6bd337b4422d95fda766d67c518f4b553fe66078ab2c4d |
| L0_gate.bin | 485e741b2acf34e7f66c1e72af795c8b3fa19d40aafead84193b2a29c5e0132b |
| L0_out.bin | b076d857fdd84ce85b5dbada43c8f837e3612152960d43338b47a332a83bdbe0 |
| L13_qkv.bin | da8d827da7316c725b997e691b0831793cf56d5c1cf22fec500f59c675684ce3 |
| L13_gate.bin | b740fbdab4453333187618dca9386ce8c9687ac175cefdc88abc7b96b86ba2ab |
| L13_out.bin | fd073210368b2ce88df694ae5a07a4438eefc310611ee82ede92f9d94416bab3 |
| L26_qkv.bin | bf57bfcea17260b14c3eb05d6e497e71784f7857813ec45899f284c52c2fbe37 |
| L26_gate.bin | 769e9b18bcc1344e18f00d64d69276464645706856659f65a12afeb98e1d02ce |
| L26_out.bin | c7168baa01a9f76ed2b9f8e9a9fad13dadde4dd0e7da93d1985f5dfefdd14df4 |
| L38_qkv.bin | c63facebd0137b3178d7dc9a6e86f79b2f9a95f9f068ad5cfe9cce5356befc96 |
| L38_gate.bin | 85c776da9d860d6295b7d845f5910999a1f7e4dc778baca2d21ad3fc8a6d5520 |
| L38_out.bin | 16a7eb736ff107223af2504550b7db5296fc77f5770d2961619beb778f7baf1a |

- `tools/aftershock/as03_ncu_summary.py`: median of the key ncu metrics over the profiled k_mid launches.
- `tools/aftershock/jobs/job_as03_base.sh`: the baseline job. Verdict is computed by the script from measured fields: parity guard rc, a numeric timing row for chain and pair-only at T = 1, 3, 8 in all three bench logs, a numeric row for each of the three ceilings, no CUDA error line, and ncu summaries with k_mid launch count > 0 and measured duration, DRAM bytes and registers.

Bench binary: `/nix/store/h18f7fraadmi2c37p55pb8xfyx00rbkc-basalt-qwen4-as03-bench-0.7.2/bin/mid_chain_parity`, sha256 `b3e54d6d29faf0a72b514d0e72350a7f6acadccb12812715914f55f681a8c5b5` (flake attr `basalt-as03-bench`, built on Gremlin through `tools/infra/sched.py`). Existing guard `mid_chain_parity --a3b-parity` (Q6_K/Q8_0 chains): bitwise, 196 launches, rc 0.

## 3. gpuq jobs and verdicts (all read)

| job | result | read verdict / reason |
|---|---|---|
| 20261209-181412-as03-base | unsuccessful | fail. The 2-slot ceiling failed inside the graph capture (kernel first launched during capture); the ncu report was written as `.ncu-repz` but the job looked for `.ncu-rep`. Harness defects. |
| 20261209-183240-as03-base2 | unsuccessful | fail. Ceiling defect again (the first launch of the 2-slot kernel was invalid); the ncu CSV parser choked on ncu's `==WARNING==` lines. |
| 20261209-191119-as03-base3 | unsuccessful | fail. The 2-slot ceiling asked for 128 KB of shared memory; an SM120 block has about 99 KB ("invalid argument" from `cudaFuncSetAttribute`). Fixed by using 2 slots of 16 KB (half tiles). |
| 20261209-200330-as03-base4 | succeeded | pass (`verdict.why`: every check ok). Logs and summaries copied into `docs/aftershock/as03_data/base4/`. |
| 20261209-205304-as03-cand | unsuccessful | fail. Every dump differed from the baseline, including c0 (MID_I8_CAND=0) and the unchanged-code pairs c1 vs c3, so the dump itself was nondeterministic. Cause (harness defect in the new `--a3b-i8-dump`): its `cudaMemset`/`cudaMemcpy` ran on the legacy default stream, which does not order against the non-blocking launch stream, so the clears raced the kernel. Also the ncu summary again looked for `.ncu-rep` instead of `.ncu-repz`. Fixed (as03b patch 0006, job script), all six binaries rebuilt. |
| 20261209-221105-as03-cand2 | succeeded | pass (187 checks ok, 0 FAIL): baseline dump run twice is byte-identical, c0..c4 byte-identical to baseline for real and random weights (T=1..8, 8 layers, 58,064,896 bytes each). Data in `docs/aftershock/as03_data/cand2/`. |

All numbers below are from `as03-base4` (and are repeatable: the three bench runs, one random-weight and two real-weight, agree within about 1 us). GPU state at job start: 2482 MHz SM, 14001 MHz memory, 58 C, 91 W. ncu ran with `--clock-control none --cache-control all` (caches flushed between replay passes).

## 4. Baseline: time (unprofiled graph timing, us per layer, 48 cold layers)

Real tensors (random weights in parentheses; second real run in brackets):

| T | chain (pair + recurrence + out) | pair only | today's `dense_tc_pair` |
|---|---|---|---|
| 1 | 27.0 (28.4) [28.0] | 19.9 (21.4) [20.9] | 18.1 (16.6) [17.5] |
| 3 | 30.2 (31.0) [30.3] | 20.6 (20.3) [20.3] | 17.4 (18.0) [17.1] |
| 8 | 40.2 (38.2) [41.1] | 21.7 (23.4) [21.6] | 22.9 (23.6) [23.4] |

Ceilings (read-only, same 25.17 MB, cold; real / random / real2):

| ceiling | us per layer | GB/s of the pair's bytes |
|---|---|---|
| bulk ring, 1 slot of 32 KB per group (k_mid's shape) | 16.3 / 17.1 / 17.1 | 1544 / 1473 / 1474 |
| bulk ring, 2 slots of 16 KB per group | 16.1 / 16.9 / 16.4 | 1564 / 1493 / 1537 |
| coalesced uint4 loads | 17.9 / 16.4 / 17.2 | 1406 / 1535 / 1462 |

DRAM theoretical peak of this card is about 1.76 TB/s (ncu: 1.319 TB/s is 74.9% of peak sustained). The practical read-only ceiling is about 1.47 to 1.56 TB/s (16.1 to 17.1 us for these bytes), whichever load mechanism is used.

Findings from the timing:
- Pair share of the chain at T=1: pair only is 19.9 to 21.4 us of 27.0 to 28.4 us (about 74%); recurrence plus output projection add about 7 us. ncu agrees: pair-only kernel 22.5 us, chain kernel 30.2 us (ncu's per-kernel times include its own overhead).
- The pair's achieved rate is 1.20 to 1.26 TB/s at T=1 (1.16 to 1.24 at T=8). Against the ring ceiling of about 16.3 to 17.1 us the pair loop loses about 3.5 to 4.5 us per layer at T=1. Over 30 GDN layers that is about 105 to 135 us per decoded token at most, if the loop reached the ceiling. This is the bound for AS-03 on the pair phase; the engine gain is to be measured, not assumed.
- The old `dense_tc_pair` kernel (separate launch, 16.6 to 18.1 us at T=1) already runs near the ceiling; k_mid's pair loop is slower at T=1 and T=3 and faster at T=8 (20.7 to 23.4 us against 22.4 to 24.3 us).
- Chain time rises with T (27 to 40 us) while pair-only stays about flat (20 to 23 us): the rest of the growth is the recurrence and output phases, outside AS-03's scope.

## 5. Baseline: ncu profile of k_mid (T=1, real tensors, medians of 6 launches, cold caches)

| metric | pair only | chain |
|---|---|---|
| gpu duration (us) | 22.5 | 30.2 |
| DRAM read (MB, `fbpa__dram_read_bytes.sum`) | 27.6 | 36.3 |
| DRAM throughput, % of peak (elapsed) | 74.9 | 72.9 |
| DRAM partition balance, per-partition read MB min / avg / max | 3.444 / 3.451 / 3.455 | 4.542 / 4.544 / 4.546 |
| L2 read requests from L1TEX | 214,279 | 307,933 |
| L2 read sectors from L1TEX | 821,758 | 1,185,169 |
| sectors per request | 3.83 | 3.85 |
| L2 sector hit rate for those reads | 3.1% | 9.8% |
| shared-memory load wavefronts | 1,630,991 | 1,819,310 |
| of those, bank-conflict wavefronts | 1,379,365 | 1,379,396 |
| conflict share of load wavefronts | 84.6% | 75.8% |
| registers per thread | 128 (no local-memory spills) | 128 |
| occupancy limit from registers | 1 block / SM | 1 block / SM |
| warps active (% of peak) | 34.2 | 33.8 |
| warp instructions executed | 5.45 M | 8.58 M |
| SM issue slots active | about 15% | not collected |
| issue-stall share (of active warp time): long scoreboard | 35.9% | 31.1% |
| barrier | 19.7% | 17.9% |
| wait (fixed-latency dependency) | 12.0% | 13.8% |
| short scoreboard | 4.8% | 7.5% |
| MIO throttle | 6.8% | 5.7% |
| no instruction | 2.9% | 3.5% |
| LG throttle, math pipe throttle, membar | each below 1% | each below 1% |

The pair-only kernel reads 27.6 MB of DRAM for 25.17 MB of weights: the extra 2.4 MB is read by something other than the weight tiles (not attributed: the layer's recurrence state is 2.1 MB of FP32, which the kernel may touch in pair-only mode too; not checked). The chain adds the 8.39 MB output weights (36.3 MB total).

## 6. Hypotheses and what the data says

| # | hypothesis | verdict | evidence |
|---|---|---|---|
| H1 | Global-memory transactions are wasted (partial sectors, split requests) | does not hold | Weights never go through thread loads; they arrive via `cp.async.bulk`. L2 sees 3.83 sectors per request (full 128 B lines); weight sectors match bytes (821,758 x 32 B = 26.3 MB for 27.6 MB DRAM). |
| H2 | Vectorized INT8 global loads would raise bandwidth | not applicable | No per-thread global weight loads exist in the pair loop. The coalesced-uint4 ceiling is no faster (16.4 to 17.9 us) than the bulk-copy ceiling (16.1 to 17.1 us). |
| H3 | Misalignment of weight tiles | does not hold | Tiles are 32 KB at 256 B-aligned offsets (pack `align` 256), row stride 2048 B, all copies 16 B-aligned and a multiple of 16 B. |
| H4 | TMA tiled staging would raise bandwidth | no evidence | The loop already uses bulk (TMA-unit) copies. A tiled tensor-map variant could only matter for padding rows, which per-row bulk copies already do (as `out_req` does). The no-compute ring reaches 1.47 to 1.54 TB/s, so the copy mechanism itself is not the limit. |
| H5 | L2 locality or prefetch is missing | partly | Weights are read once per layer, so L2 reuse is nil (hit rate 3% in the pair). The next out-weight tile is only prefetched when `ot + G < O_TILES`, which never holds on a 170-CTA grid, so the 8.4 MB output-weight read starts cold after the pair and recurrence phases (candidate PFO). This affects the chain, not the pair loop. |
| H6 | Register pressure limits the loop | does not hold | 128 registers, no spills; the one-block-per-SM limit is by design (persistent kernel, 512 threads). |
| H7 | Shared-memory bank conflicts on the weight reads | holds | 8-way pattern from the 2048 B row stride (all 8 rows of a quad group hit the same banks). Of 1.63 M load wavefronts 1.38 M are conflict replays (84.6%); the conflict-free count would be about 0.25 M, so the loop issues about 6.5x the shared-load wavefronts it needs. LSU shared pipe is not saturated by itself, but it lengthens each tile's compute. |
| H8 | Load and compute do not overlap (one slot per group) | holds | `ns = 2` slots for 2 groups: a group issues its next copy only after its compute and reduction. Stalls: long scoreboard (mbarrier wait on the bulk copy) 35.9%, barrier 19.7%. SM issue active only about 15%; DRAM at 74.9% of peak against a ceiling around 85%. |
| H9 | Memory-partition imbalance | does not hold | per-partition read bytes differ by 0.3% (3.444 to 3.455 MB). |
| H10 | Instruction-level parallelism / issue-bound | does not hold | issue active about 15%, math pipe throttle 0.2%, warps wait on memory and barriers. |
| H11 | Occupancy | by design | 16 warps per SM (34% of the maximum); the persistent design needs every CTA resident for its hand-off counters. |

Conclusion that decides the next step: the loop is limited by the lack of load/compute overlap (H8) with bank conflicts (H7) lengthening the compute that cannot overlap. Everything that concerns the load mechanism (H1 to H4, H6, H9, H10) is refuted or not applicable. Candidates planned: PAD (padded row stride via 16 per-row bulk copies, removes H7), HALF (column-half sub-slots so a group's next half loads while the first computes, addresses H8; bit-identical accumulation order, `acc` carried across halves), PFO (L2 prefetch of the CTA's own out tile after its last pair fill). The loop's bound is the ring ceiling (about 16.1 to 17.1 us), so the most the pair phase can give is about 3.5 to 4.5 us per layer.

## 7. Candidates, engine evaluation, recommendation
### 7.1 Candidates (FEAT-002; all restricted to the int8-row type, selected by the compile-time bitmask `MID_I8_CAND`, default 0 = the old code)
Hypotheses from section 6 that held: bank conflicts (H7) and no load/compute overlap with one slot per group (H8). The candidate set was therefore as planned; nothing was refuted so nothing was dropped.
| attr | bits | mechanism |
|---|---|---|
| c0 | 0 | the new code with the feature off (must equal the baseline) |
| c1 PAD | 1 | the 16-row tile is loaded as 16 per-row bulk copies into rows of 2064 B (odd number of 16 B units), so the 8 `g` rows of a quad group hit different banks |
| c2 PAD+HALF | 3 | as c1, but a tile is two column halves (16 rows x 1024 B, stride 1040 B), one mbarrier each. A warp consumes half 0 (its chunk j=0), a group barrier follows, half 0 is refilled with the next tile's half 0 while half 1 is consumed; `acc` carries across the halves, so each warp's chunk order and the 8-warp `gred` tree are unchanged |
| c3 PFO | 4 | L2 prefetch of the tile after the ring (one tile ahead) and of this CTA's out tile (32 KB) once the last pair fill is issued |
| c4 | 7 | PAD+HALF+PFO |
Sources: Basalt `/tmp/wt-as03` branch `as03k` commit `fec03247` (kernel) and `HEAD` (dump stream fix); patches `patches/overclock/as03k`, `as03-c1..c4` (one-line define), `as03b/0006`. Attrs `basalt-as03-c0..c4`. ncu reports 128 registers per thread (the launch-bound cap) for baseline and c2, `launch__occupancy_limit_registers` 1; spills were not separately read from ptxas.
### 7.2 Parity
`as03-cand2`: every candidate's raw output dump (qkv, z, hh, gate, beta, yrec, bo, yq for T=1..8, first 8 layers) is byte-identical to the baseline's, for the real tensors and for random weights. The baseline run twice is also identical, so the comparison can fail. Scope: the dumps use fixed-seed synthetic activations and state with real weights from 4 layers cycled over the 8 dumped layers, so byte identity is shown for those inputs only. Real-activation evidence is the engine greedy equivalence (section 9, 256-token outputs, 5 kinds). Baseline dump sha256 (real) `9b33bf17c023be72564b0c501df2b1c84e4e950eeba00e9bb3230c0d2ff7c426`, (random) `3ed0e76f4508c53bf0bb143635b49c7eaadeb15e05b94fb0f52aa53ac7890aa1`.
### 7.3 Bench (unprofiled, 48 cold real-tensor layers in a graph, us per layer, mean (min-max) of 3 interleaved runs; baseline 6 runs)
| T | measure | base | c0 | c1 PAD | c2 PAD+HALF | c3 PFO | c4 |
|---|---|---|---|---|---|---|---|
| 1 | chain | 28.34 (27.95-28.98) | 28.57 | 27.70 | **27.14 (26.80-27.32)** | 29.49 | 30.52 |
| 1 | pair only | 20.84 | 21.32 | 20.64 | 21.07 | 24.12 | 25.03 |
| 3 | chain | 30.46 (29.70-31.88) | 30.31 | 27.30 | **27.47** | 30.84 | 30.65 |
| 3 | pair only | 21.03 | 20.97 | 21.36 | 21.44 | 24.82 | 25.35 |
| 8 | chain | 39.48 (39.15-39.98) | 39.47 | 37.96 | **36.88 (35.86-37.57)** | 42.13 | 40.33 |
| 8 | pair only | 21.31 | 21.18 | 21.10 | 21.88 | 25.52 | 25.65 |
GB/s of the pair's bytes (chain, T=1): base 888, c1 909, c2 927, c3 854, c4 825. c0 is equal to the baseline within noise, as intended.
Choice of c2 over c1: the job's decision rule picks the lowest T=1 chain mean, which is c2 (27.14 vs 27.70 us). The 0.56 us gap is within run spread, c1 is ahead at T=3 (27.30 vs 27.47), and c2 is ahead at T=8 (36.88 vs 37.96). c1 is simpler (no second mbarrier, no extra group barrier; HALF adds about 25% instructions, section 7.4) and was never built into an engine. AS-06 should treat `MID_I8_CAND=1` as an untested alternative and run it in the engine if the 1% matters.

Results: c2 chain time is 4.2% (T=1), 9.8% (T=3), 6.6% (T=8) below the baseline mean, and its worst run is below the baseline's best run at T=1 and T=8. c1 gains less (2.3%, 10.4% at T=3, 3.9%). c3 (PFO) loses 4 to 20% in the pair phase (the prefetches compete with the demand loads): reject. c4 inherits that loss.
The pair-only mode barely moves for c1/c2 (within +-3%), the gain shows up in the full chain. A reading consistent with the data, not proven: the pair phase is DRAM-bound at about 1.2 TB/s, so removing bank conflicts does not shorten it, but it shortens the SM's pair-phase tail and the following phases start sooner.
### 7.4 ncu (T=1, cold, 6 launches median, `--cache-control all`): baseline vs c2
| metric | chain base | chain c2 | pair base | pair c2 |
|---|---|---|---|---|
| shared-load bank-conflict wavefronts | 1,383,775 | 6,338 | 1,383,134 | 5,843 |
| shared wavefronts | 1,916,460 | 600,758 | 1,695,656 | 380,023 |
| stalled long_scoreboard % | 30.9 | 20.8 | 35.1 | 23.0 |
| stalled mio_throttle % | 5.7 | 1.2 | 6.8 | 0.7 |
| stalled barrier % | 17.9 | 20.8 | 19.2 | 27.1 |
| instructions executed | 8.62 M | 10.18 M | 5.49 M | 6.82 M |
| DRAM % of peak | 71.7 | 68.0 | 72.7 | 71.1 |
| gpu time (us, profiled) | 30.08 | 31.57 | 22.42 | 22.91 |
The bank conflicts are removed (99.6%) and the shared wavefronts drop to the 1/4 to 1/5, but the extra barrier and instructions cost. Caveat: under ncu (single cold kernel, caches flushed, one launch at a time) c2 is 2 to 5% slower than the baseline, while in the graph bench (back-to-back layers) it is faster. The two measurements disagree on the sign; the graph bench matches how the engine runs k_mid, so the decision rule uses it, but an engine-level measurement is required before this is believed.
### 7.5 Decision (FEAT-002)
Rule: adopt the best bit-identical candidate if it improves chain time by >= 2% beyond the baseline spread. c2 does at T=1, 3 and 8. **Decision: adopt-candidate-c2 (MID_I8_CAND=3)** for engine integration and measurement (FEAT-003). The projected gain is about 1.2 us/layer at T=1 (x30 GDN layers = about 36 us/token) to 3 us/layer at T=3, far below the 200 us estimate. It is a bench result, not an engine result.
Upstream #2138/#2141 are studied in section 8.

## 8. Upstream #2138 and #2141 (owner delta 2026-12-09): which techniques apply to the int8-row k_mid
Sources read: jesdga95/basalt #2138 (merged, head `ae8c25fdd7ba4f1d661f34cce8871b1c40269a7c`), the files `dense_sk_q8.cu` (new, 395 lines) and the 11-line `dense_tc.cu` hook; #2141 (open, head `803060cb5ca3f74790cf11cdfa18f42857d00a84`), `hc_fused.cu` (+378 lines). Local refs `pr/2138`, `pr/2141` in `/Users/celes/work/basalt-up`. No model representation was changed and neither kernel was activated.

**What they do.** #2138 adds `dense_sk_q8`, a wide-window path (more than 8 tokens, `ncols > kMaxCols`) for Q8_0 (type 8) `dense_tc` and `dense_tc_pair`. Each CTA owns a BM x BN tile of weight rows by tokens. A cp.async pipeline of at least 2 stages copies one 256-value super-block per row (8 Q8_0 blocks = 272 B, 16 B aligned, 17 units of 16 B, odd) and per token into shared memory, and `mma.sync.m16n8k32.s8.s8.s32` consumes it, so one weight tile load serves every token of the window. The super-block visit order and per-block float accumulation are chosen to reproduce `dense_tc`'s layout tree term for term, so every column is bitwise equal to the T=1 result. #2141 does the same for the HC8 weights in `hc_fused_read`: w_down weights and fp16 scales are held in registers and loaded before `pdl_wait` (constant weights ahead of the producer), tokens are swept in sub-tiles of 8 staged in shared memory, and the up projection is fused with the mix epilogue; the arithmetic order matches the existing tile kernels bit for bit.

| technique | where | applies to int8-row `k_mid` at T=1..8? | applies at wide windows (9 rows, DFlash2 depth 8)? |
|---|---|---|---|
| Odd stride in 16 B units for the smem weight rows (272 B = 17 units) | #2138 | **Yes, and already done**: candidate PAD (2064 B rows = 129 units) removes the 8-way bank conflict (1.38 M conflict wavefronts to 6 k). Independent confirmation of H7. | Same. |
| Weight tile reused by all tokens of the window through MMA N | #2138, #2141 | Already true: `k_mid` loads each weight tile once for T<=8 (`kMaxCols` = 8 columns per mma). Nothing to gain. | A 9th row cannot share the 8-column `gred` exchange of `k_mid` (sized by `kMaxCols`), so 9-row windows leave `k_mid`. The int8-row type already has its own wide path in `dense_tc.cu` (`wide_ok`, `launch_wide_one/pair`, restricted to `kNativeI8Row`). #2138's wide kernel is for Q8_0 only and does not replace it. |
| Multi-stage cp.async pipeline (ST >= 2) | #2138 | Not applicable: `k_mid` already runs a 2-slot TMA bulk ring (`bulk_w2s` with mbarriers) of 32 KB tiles. cp.async would add per-thread issue cost; the SM120 block limit of about 99 KB leaves no room for a third 32 KB slot (a deeper ring needs 16 KB half tiles, which is what HALF does). | The wide int8-row path is a separate kernel; a cp.async stage count study there is outside this step (no measured bottleneck). |
| Weights in registers / issued before `pdl_wait` | #2141 | Already done: `k_mid` issues the first `ns` tile fills before `pdl_wait` (`mid_chain.cu`, the fill loop ahead of `pdl_wait()`), so the first weight bytes are in flight while the producer finishes. | Not applicable to the shared-memory ring design. |
| Tiling the token dimension in sub-tiles of 8 | #2141 | Not applicable (T<=8 is one sub-tile). | Already how the wide int8-row path handles N>8. |
| Reproducing the layout tree for bitwise equality | #2138, #2141 | Same rule used here: per-warp chunk order and the 8-warp `gred` tree are unchanged by PAD/HALF, confirmed by byte-identical dumps. | n/a |

**Conclusion.** The one technique that transfers to int8-row `k_mid` (padding smem rows to an odd number of 16 B units) was found independently from the ncu data and is in candidate c2. The others are either already present in `k_mid` (single weight read for all tokens, TMA ring, weights ahead of `pdl_wait`) or belong to wide windows, which `k_mid` does not serve. No new candidate was built from #2138/#2141 because none was both applicable and not already done. Representation changes to reach the Q8_0/HC8 kernels were out of scope and not made.

## 9. Engine integration and evaluation (FEAT-003)
**Engine.** Patch dir `patches/overclock/as03e` (the `as03k` kernel patch with `MID_I8_CAND` default 3 = PAD|HALF; applies cleanly with `git apply` on v0.7.2 `c696074a` + `c072`, `c072d`, `c072w`, no HAWKEYE). Flake attrs `basalt-as03-eng` (c072w dirs + as03e) and `basalt-as03-eng-tests` (ctest build, succeeded on gremlin-3). Worktree commit `ab0ca4d` on branch `as03`.
| | store path | sha256 bin/basalt |
|---|---|---|
| control c072w | `/nix/store/gwhkwybh9kp07q4585b5fz79j5vg5lkg-basalt-qwen4-oc-c072w-0.7.2` | `9450ff8aceb5086230654e7d0724700e9d8cabdb9072bc9ac616744f052cd7e5` |
| as03e engine | `/nix/store/fg0jwpvbc6bccfgvd0zpmlla176s4sws-basalt-qwen4-as03-eng-0.7.2` | `e2e03f19f2bcea38f5964f0b6eb6d347983122c64f07bb4918d1a0b408d6c73e` |
| as03e tests build | `/nix/store/0j2qggnchy37f4xqmg4aw60y2qarz7gh-basalt-qwen4-as03-eng-tests-0.7.2` | not imported |

**gpuq jobs (all verdicts read).**
| job | state | verdict |
|---|---|---|
| 20261209-230609-as03-eq | succeeded | pass: for spec0 and dflash8, 5 kinds each, 2 repeats, the greedy output hash and completion token count of the as03e engine equal c072w's in every cell (e.g. text `b1c2c209a127` 256 tok, tool `935f5ab74272` 209 tok), and c072w is reproducible across repeats. All 10 throughput cells per mode ran without error. |
| 20261209-230609-as03-perf | unsuccessful | harness defect: `kernels.csv` has two nsys preamble lines before the header, so the k_mid parse failed (`'Name'`); throughput and graph checks in it passed. Fixed the parser, resubmitted. |
| 20261209-234150-as03-perf2 | succeeded | pass (40 checks, 0 FAIL): all runs loaded with `--max-context 149504 --vram-reserve-mib 1024 --health-loading 503`, all cells present, every capture has tokens, graphs and k_mid instances. |
Data: `docs/aftershock/as03_data/eng/` (`perf.json`, verdicts, binary hashes; `eq/`).

**Greedy equivalence:** identical to c072w (above). The kernel was already byte-identical on raw outputs in `as03-cand2`.

**Graph level (nsys `--cuda-graph-trace=graph`, 2 repeats each, 1024 tokens a capture), per token:**
| mode | graph time/token c072w | as03e | change | graph p50 c072w | as03e |
|---|---|---|---|---|---|
| native spec0 (1.52 graphs/token) | 4351.5, 4349.2 us | 4304.4, 4304.8 us | **-45.8 us (-1.05%)** (means 4350.35 to 4304.58) | 2862.8 / 2861.3 | 2831.9 / 2832.1 |
| dflash8 (0.65 graphs/token) | 1883.4, 1883.0 us | 1867.2, 1862.7 us | **-18.2 us (-0.97%)** (means 1883.20 to 1864.97) | 2897.6 / 2896.9 | 2872.7 / 2865.7 |
Graph p50 falls by about 30 us per graph at T=1 (about 1 us per GDN layer, matching the bench's 1.2 us/layer).

**Node-level k_mid time (nsys `--cuda-graph-trace=node`, per token, 30 k_mid launches/token at spec0):** c072w 900.7/905.0 us, as03e 944.9/960.5 us (avg per launch 30.1 vs 31.8 us); dflash8 233.9/236.1 vs 242.2/242.5. So with per-node tracing the kernel looks about 5% slower, as it did under ncu, while the whole graph is 1% faster. Per-node timing serializes and cold-starts each kernel, as the directive warned, so graph time and throughput are the decision measures. The kernel-alone slowdown is real in isolation (extra barrier and instructions, section 7.4); the engine gain comes from the shorter pair-phase tail overlapping the next phase, a reading consistent with the data, not proven by it.

**Unprofiled throughput (spec_probe2, deployed c072w flags, 3 interleaved runs each, median tok/s, 8 requests per cell):**
| mode, kind, conc | c072w | as03e | change |
|---|---|---|---|
| spec0 text c1 | 259.0 | 262.7 | +1.43% |
| spec0 code c1 | 263.5 | 267.2 | +1.40% |
| spec0 text c6 | 518.5 | 521.2 | +0.52% |
| spec0 code c6 | 527.3 | 529.2 | +0.36% |
| dflash8 text c1 | 369.5 | 377.0 | +2.03% |
| dflash8 code c1 | 502.3 | 504.8 | +0.50% |
| dflash8 text c6 | 672.4 | 671.4 | -0.15% |
| dflash8 code c6 | 844.0 | 845.1 | +0.13% |
Run-to-run spread within an engine is 1 to 6% for dflash8 c6 (code c6 c072w runs 791 to 856), so only the c1 and spec0 rows are above noise, and they are small.

## 10. Recommendation for AS-06
**Adopt `as03e` (MID_I8_CAND=3) as a low-risk, small, exact gain.** Measured: identical greedy output vs c072w in all 10 mode/kind cells (2 modes x 5 kinds, each compared over 2 repeats); graph time per token -46 us native (-1.05%) and -18 us under DFlash2 depth 8 (-0.97%); single-session throughput +0.4 to +2.0%; no measurable change at 6 sessions (within noise). The ~200 us estimate was not reached; the realised saving is about 46 us per native token and about 18 us per DFlash2 token. No extra flag: it is a compile-time default for int8-row pair loops only, with no change to weight representations or FP32 recurrent state. Caveats: the evidence is two nsys repeats and three throughput runs on one corpus; the c6 numbers cannot confirm or exclude a gain below about 1%. Combined evaluation in AS-06 should re-measure it with the matched agent corpus. The remaining pair-phase headroom (DRAM at 1.2 TB/s of 1.76 TB/s peak) is not addressed by this change; chain time still sits above the 16 to 17 us read-only ceiling.
