# NVFP4 KV writers: numerical characterization and writer policies (IGNITION section 5)
Code: `tools/quantize/kv_profiles.py` (writers, `SSE_MODES`, `WRITER_POLICIES`), `tools/quantize/f6_investigation.py` (this study), tests `tests/quantize/test_f6_contract.py`, `test_kv_profiles.py`. Data: `results/ignition_kv/f6_characterization.json`. CPU only; every number is [S] (synthetic blocks), nothing is [M].

## Reader semantics: native and RATFIRE are one reader [S]
The pinned engine's `include/basalt/kernels/kv_fp4.cuh` is **byte-identical** (SHA-256 `13e03ae0…`) to the copies in Inkling's `.agents/tasks/*/basalt-up/`. The qwen4exp path (`kernels/kv_q4.cu`) uses it for both writing (`fp4_group`) and reading (`kv4_decode8`, `kv4_e2m1_value14 * kv4_e4m3_value * 16384`). So F0 to F3 are writer-policy variants over one wire format and one reader, as the directive requires; interchangeability of bytes is a fact of the source, not an assumption. The pinned engine contains only the legacy writer (`kv4_group_scale`). F1 to F3 need the `kv4_scale_search` function from RATFIRE patch 0011 adapted to head_dim 256 (F5).

## The earlier "mismatch"
The status note said scale codes agreed on ">99.9% of 4,000 blocks". That was the tolerance of the test, not an observed rate. Re-run on **3,300,000 blocks** (11 families, 300,000 each: Gaussian x log-normal scale, Student-t, E2M1 midpoint ties, small integers, dyadic grid, tiny, huge/saturating, 80% sparse, single outlier, negative-zero mix, all-zero) against RATFIRE's NumPy reference, both rules:
- Scale-code mismatches: **0**. Dequantized-value mismatches: **0**.
- One byte-level mismatch existed: **the sign of zero**. This writer set the code's sign bit from `t < 0`; the GPU writer takes it from the sign bit (`__float_as_uint(v) >> 31`), so `-0.0` and negatives that underflow to magnitude 0 are code 8, not 0. It affected 41.7% of the tie-heavy blocks and changed no value (`-0.0 == 0.0`) but did change bytes. Fixed (`np.signbit`); bytes now agree exactly, tested.

## Contracts, one by one
| Item | Contract | Status |
|---|---|---|
| E2M1 rounding ties | round half to even at 0.25, 0.75, 1.25, 1.75, 2.5, 3.5, 5.0 giving 0, 1, 1, 2, 2, 4, 4 | exact agreement with the CUDA thresholds (`kv_fp4.cuh:22-34`), tested |
| E4M3 scale rounding | nearest, ties to even, saturate at 448 (code 126), floor 2^-9 (code 1) | 0 mismatches against `ml_dtypes.float8_e4m3fn` on 400,251 values including all 125 midpoints between adjacent codes |
| Global scale | **none**. KV scale = E4M3(amax/6) used directly; weights use `weight_scale_2` and must not share this path | by source |
| Strict-less-than | f6 replaces the amax/6 scale only when the block error of the amax/4 scale is strictly smaller | 38,000+ exact ties across the 3.3M blocks all kept the legacy scale, same as RATFIRE |
| Equal error | tie keeps legacy | tested on constructed ties and on every tie that occurred |
| Float32 operation order | GPU: each lane sums `fma(e, e, p)` over its 4 channels in order, then `(p0+p1)+(p2+p3)` across the quad via two `shfl_xor` | `kv_profiles.block_sse(mode="f32fma")` reproduces it |
| FMA vs separate operations | three arithmetics compared: float64, float32 fma, float32 multiply-then-add | **zero decision differences** on 3.3M blocks, including the tie-heavy families |
| FMA emulation | float32 fma emulated through float64 rounds twice in rare cases | 0 of 100,000 realistic operand triples differ from the correctly rounded fma (exact rational reference) |
| Saturation, underflow | codes clamp at +-6 before rounding; tiny blocks use the 2^-9 floor scale | 0 mismatches in the tiny and huge families |
| Zero block | scale code 1, all codes 0, decoded 0 | tested |
| Non-finite | this writer raises; the GPU writer does not check (`fmaxf` ignores NaN in the amax) | **intentional difference**: non-finite K/V must be stopped upstream; the CPU contract does not claim to model what the GPU writes for them |
Byte identity is therefore required, and met, wherever the contracts are meant to be identical (finite inputs). It is not claimed for non-finite inputs.

## Writer policies
| ID | K | V | Status |
|---|---|---|---|
| F0 | native (legacy) | native | implemented, CPU-qualified |
| F1 | f6 | native | implemented, CPU-qualified |
| F2 | native | f6 | implemented, CPU-qualified |
| F3 | f6 | f6 | implemented, CPU-qualified (equals KV-3 for K and V) |
| F4 | per layer K and V rule | | implemented as a validated selector (needs all 10 layers assigned); selection evidence must come from captured Q/K/V (KVX-03/04), none exists |
| F5 | fused SM120 kernel of the chosen policy | | **designed**, see below; CUDA experiments prepared, not executed |
`quantize_kv_rows(k, v, policy, rotation=...)` applies the rotation to K and V as the engine's nvfp4 mode does. Tests show F1 changes only K, F2 only V, and F3 equals F1's K with F2's V. KV-0 to KV-4 are unchanged; the KV-2 profile now records that the engine applies r256 to K and V.

## F5: fusing both candidate scales
The writer today (`fp4_group`) does one warp shuffle reduction for amax, one E4M3 conversion, one code computation. f6 adds, per 16-value group and entirely in registers:
1. amax (existing reduction) -> `c0 = E4M3(max(amax, 6*2^-9)/6)`, `c4 = E4M3(max(amax, 4*2^-9)/4)`. If `c0 == c4` skip the search.
2. Two quantizations of the lane's value against `s0 = E4M3(c0)` and `s4 = E4M3(c4)`; each needs one division, one clamp, one `kv4_e2m1_code`.
3. Error per lane `e = v - fl32(code_value * s)` with separate multiply and subtract, `p = fma(e, e, 0)`; the 16 lanes of a group reduce in the **contract's order**: a quad owns 4 consecutive channels. In the 32-lane layout of `kv_q4.cu` each lane holds one channel, so lane `4q` must gather its three neighbours (`__shfl_down` by 1, 2, 3) and run the 4-step fma chain in channel order, then combine quads `(p0+p1)+(p2+p3)` with two `shfl_xor` (as patch 0011 does). A plain xor-butterfly sum is a different summation order and would flip rare near-ties; the CPU reference shows the choice is irrelevant on 3.3M blocks, but F5 should still use the contract order so that "exact agreement" is a statement about arithmetic, not about luck.
4. Pick `c4` iff `sse4 < sse0` (strict), write the scale byte and the codes of the winner.
No global-memory traffic is added: K/V are already in registers from the projection epilogue or the append kernel; the second quantization reuses them. Cost is about two extra E4M3 conversions, one extra division and code pass, two fma chains and two shuffle phases per group. The new instruction count, and whether the append kernel stays latency-bound, are [U].
Prepared experiments (not executed, each needs its own scoped authorization): `KVX-09` byte-exact F5 vs the CPU contract on dumped blocks; `KVX-10` writer cost at F0 vs F3 for 1 to 64 rows and 4K to 256K prefill; `KVX-11` capture of K/V for the F4 per-layer decision. They are listed in `docs/SM120_EXPERIMENT_PROPOSAL.md`.
