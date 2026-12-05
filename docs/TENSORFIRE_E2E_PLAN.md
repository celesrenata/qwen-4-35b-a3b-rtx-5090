# TENSORFIRE: end-to-end FP4 expert benchmark (design only, OVERDRIVE FEAT-004)

Status: **design, not built, not run.** The isolated MMA tile microbenchmark (`tools/wildfire/microbench/fp4_microbench.cu`, SASS in `results/wildfire/fp4-microbench-sass.txt`) is not sufficient for the directive; this document specifies what replaces it. Campaign O has no O-06 plan because nothing here exists as a binary (`omitted` in `results/wildfire/campaign-o/frozen-plans.json`).

## Arms (same expert blobs, same routed tokens)
1. Grouped DP4A decode path (`dec_moe*.cu`, `native_moe.cu`): decode default.
2. INT8 MMQ prompt path (chunks below 1,024).
3. Native NVFP4 OMMA prompt path (`prefill::fp4`, chunks of 1,024 and more, Campaign R).
4. Small-batch native FP4 candidate: a new kernel, the only new CUDA in this feature set.

## Full path per arm
Activation quantization, scale preparation, routing, padding, weight gather or rebase, GEMM/GEMV, SwiGLU, down projection, weighted accumulation. Latency is measured over the whole path, never the MMA alone.

## Inputs
Real calibrated expert blobs read from the R0-Basalt pack (`6dd4272a`, read-only; geometry gate_up 1024 x 2048, down 2048 x 512 per `tools/wildfire/fp4_microbench_spec.json`). Routing: realistic per-expert occupancy distributions, not total verifier width divided by experts. M = 1, 2, 4, 8, 16, 32, 64 routed rows per launch.

## Outputs
Measured dispatch crossover curve (M versus complete latency per arm), numerical comparison against the float64 reference of the NVFP4 format (`docs/NVFP4_REFERENCE_FORMAT.md`), and the decode share the winner could recover (decode experts are about 26% of the verify window with router and shared expert, Campaign R).

## Prefill routing-occupancy instrumentation (optional patch 0007)
An env opt-in report line of per-expert row counts per prefill chunk. **Not written** (reduced scope): the data it would give (occupancy distribution at c256 to c8192) is a prerequisite of the M sweep above. Until it exists the occupancy distribution is an assumption.

## Gate
Needs a GPU window under its own authorization after Campaign O. It must not block O-01 to O-04.

# Phase 2 (OVERDRIVE FEAT-008): harness built, not run
Status: **compiled on gremlin-1, never run on a GPU.** Priority 4 of the amended order (AMENDMENT-01); it did not delay FEAT-001 to FEAT-003. The design text above is unchanged; this section records what now exists. Evidence classes are kept apart: *source-derived* (the entry-point reading below), *compiled* (the builds, identities in `results/wildfire/overdrive2/identities.json` engine `E2E` and `OCC`), nothing is *runtime dispatch*, *measured numerical correctness* or *qualified performance* until a window runs the cell.

## Entry-point feasibility: Option A (the harness links the engine's kernel translation units)
Rule from the task: choose A only if arms 1 to 3 can be launched from plain device buffers plus descriptors without constructing the Verifier. Read in upstream `bd262913` (source-derived):
- **Arm 1, DP4A decode.** `native_expert_grouped(const NativeExpertLayout&, grp_ptr, grp_start, n_groups, ent_dst, ent_tok, cap_groups, cap_entries, x_q8_1, scratch, out, stream, grid_groups)` (`include/basalt/kernels/iq_kernels.hpp`). Inputs are device pointers and a layout value (`native_expert_layout(40, 40, 2048, 512)`); `tests/models/qwen4exp/kernels/native_grouped_parity.cpp` already launches it on synthetic blobs without a model. The activation is `quantize_q8_1_rows`. `dec_moe_glue` (the verify window's T <= 8 plan inside the graph) is not launched: the parity test `--glue` holds it bitwise equal to `native_expert_grouped`, so arm 1 is the grouped path it is checked against. Weighted accumulation is the harness's (the fused combine of `native_moe.cu` is not used, see below).
- **Arm 2, INT8 MMQ.** `prefill::mmq::{quantize, Product, Context::run, swiglu}` (`include/basalt/prefill/moe_mmq.hpp`): `Product.w_ptrs` takes one weight pointer per expert, so the blobs are read in place. The engine gathers each 16-expert group into a group buffer first (`gather_native_group`); the harness skips that copy (a recorded difference: arm 2 omits one gather per group, so its latency is a lower bound for the engine's chunk path).
- **Arm 3, native NVFP4.** `prefill::fp4::{quantize_tokens, plan_blocks, run_batch}` and `prefill::fused::group` (`include/basalt/prefill/moe_fp4.hpp`, `.../moe_fused.hpp`) take device buffers and a `Batch` descriptor; `expert_fp4.cpp` shows the call sequence the harness repeats (batches of 128 experts, no host sync).
- **Arm 4, small-batch native FP4 (the only new tensor-core CUDA).** `small_gu_kernel` and `small_dn_kernel` in the harness: the engine's `mma.m16n8k64 kind::mxf4nvf4.block_scale` tile (same operands as `prefill/moe_fp4.cu`), 16-row tiles instead of 64-row tiles with no tile padding, gate and up fused with the tail-scaled SwiGLU of `swiglu_tail`. It reads the same blobs and the same token planes as arm 3. Not a port of a kernel: it is new, and unvalidated on a GPU.
- **Not engine code, in every arm's path:** the plan kernel for arms 1, 2 and 4 (a one-block counting sort of the routed pairs by expert; arm 3 uses the engine's `fused::group`) and the weighted accumulation (`out[t] = w0 p0` then `fmaf` in k order, with an optional row indirection for arm 3). The per-arm paths are listed in every report (`results.ARM_PATHS`). Option B (standalone ports labelled port-not-engine-kernel) was not needed.
Patch `0008-qwen4exp-expert-e2e-bench` adds `tests/models/qwen4exp/prefill/expert_e2e_bench.cu` (the same file as `tools/wildfire/microbench/expert_e2e/expert_e2e_bench.cu`, a test asserts it) and one CMake target `qwen4exp_expert_e2e_bench`; no engine source changes and no ctest. Flake output `basalt-expert-e2e` (series `series.upstream-e2e` = 0004 + 0008, UP source with tests, no check phase) ships it as `bin/qwen4exp_expert_e2e_bench`.

## Routing occupancy (patch 0007)
`0007-qwen4exp-routing-occupancy`: `BASALT_QWEN4_ROUTE_OCC=1` prints per layer and prefill chunk one line (`rows`, `experts_hit`, `max_rows`, a 10-bin histogram of rows per expert, the top 8 experts); `=2` adds `route occupancy counts: layer L p0 P c0,...,c255`. Unset or any other value: nothing is read back (the only code that runs is a cached `getenv`); set, the chunk copies its routed ids to the host and waits for the stream, so a chunk's timing changes while it is on (a diagnostic, not for a timed run). It is inserted after `route(...)` in `Chunk::moe`, so it covers every prefill expert path, including the GPU-grouped one that never builds host counts. Flake output `basalt-upstream-occupancy` (series `series.upstream-occupancy` = 0004 + 0007); applies on `bd262913` alone, after 0004, with 0008 stacked, and on the control `53aa09a6`.

## Realistic occupancy: what exists
`results/firstlight/expert-profile-qwen4exp-40x256.prof` was named as holding measured per-expert routing frequency. It does not: the format (`src/core/expert_cache.cpp`) is a header, a ranked list of (layer, expert) pairs and a rank table, with no counts, and this file's ranking is the plain index order (rank = expert * 40 + layer for all 10,240 pairs; `routing.profile_info` reports `identity_order: true`). It carries no routing information. The generator therefore offers four sources, each recorded per case with its evidence: `uniform` (control), `zipf` (an assumed skew, exponent 1.0), `profile_rank` (the same law over the profile's within-layer order; because that order is the index order it is a second Zipf with a different permutation, flagged non-informative) and `occupancy_log` (empirical counts parsed from patch 0007's `=2` lines: the only measured source, available after an engine run). No conclusion about real occupancy may rest on the first three.

## CPU side (`tools/wildfire/expert_e2e/`, `tests/wildfire/test_expert_e2e.py`)
`nvfp4.py` (Basalt block decode, float64 expert reference `g = s_gate Wg x, u = s_up Wu x, h = s_down silu(g) u, y = Wd h`), `pack.py` (read-only BASALTMF `experts` / `experts.layout` reader), `routing.py` (profile reader, sources above, Gumbel top-k sampling of M rows x k = 8 distinct experts, occupancy histogram, routing file), `results.py` (schema `foxfire.expert_e2e.v1` validation, error against float64, crossover curve, `recoverable_share = 0.26 (1 - t_winner / t_arm1)` as arithmetic only). `python -m expert_e2e gen-routing|report` from `tools/wildfire`.

## The cell
`results/wildfire/overdrive2/expert-cells.json`: one cell `o2-expert-e2e` (engine key `E2E`, mode `bench`, 21 cases = 7 M x 3 sources of `expert-routing.txt`, layer 20, 100 timed runs, `--graph`). est_s 150 and worst_s 600 are assumptions. The harness opens the pack read-only. Output: the JSON, plus per case `<label>_x.f32` and `<label>_arm<N>.f32` (outputs for the float64 comparison). Runs only in a window under its own authorization.
