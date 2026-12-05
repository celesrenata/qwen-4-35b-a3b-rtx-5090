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
