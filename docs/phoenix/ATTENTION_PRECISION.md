# PHOENIX III section 1: NVFP4 decode attention precision (631600e40)

Date 2026-12-13. Upstream main `cd902c8` + the PROMPT_WHOLE port (W). R0M-KV, production line, `--kv nvfp4`.

## What changed in 631600e40
NVFP4 decode windows (solo `qsa_dec_attn` and segmented `qsa_dec_attn_seg`) moved from the scalar FP32 chunk kernel `attn_chunk_v2<6>` + `attn_merge_v2` (64-cell chunks) to the tensor-core `verify_attn<FP4>` + `verify_attn_merge` (128-cell spans). Read from source, the tensor-core path:
- decodes each NVFP4 block (E2M1 x E4M3) into FP16 tiles: exact (at most 6 significant bits, inside FP16's range);
- rounds q (FP32, rotated domain) to FP16 as the MMA's B operand for K.q;
- accumulates K.q in FP32 (mma.m16n8k16, four independent accumulators added pairwise);
- runs the online softmax in FP32 in the log2 domain (`ex2.approx`);
- rounds the probabilities to FP16 as the B operand of V^T.P, while the running sum l adds the unrounded FP32 probabilities;
- accumulates V^T.P in FP32, merges the two warps' partials and the spans in FP32, and turns the rotated output back with `fwht256_regs` in FP32.
The scalar kernel keeps q, K, V, scores, probabilities and P.V in FP32.

## Capture
Engine `basalt-phx-main-wdf` = W + `patches/phoenix/main-attn-dump` + `patches/phoenix/main-attn-fix` (`/nix/store/i5ncxdk5rbydjdg8cxa5b2drqjamcckn-…`, `bin/basalt` `5120f631…5a7b`). Every NVFP4 decode attention call (also inside CUDA graphs) records into a 64-slot device ring: a device counter picks the slot at run time, the first four rows' q, ids and steps and their selected K/V rows (gathered through the page table, with a valid byte per cell) are copied there, and both implementations run on exactly those inputs (ungated, the call's `rotate_out`) into the slot. After the request the job touches a trigger file and a helper thread writes the ring out. The real call runs afterwards unchanged. Capture job `job_attn_capture.sh`: one greedy request over a 29,388-token prompt, 64 decoded tokens; 170 executions, 64 slots kept; selection width 2,051 cells per row; the solo path (`seg` 0) on every slot.

## Decomposition (`tools/phoenix/attn_analyze.py`, 24 slots, 96 rows; `results/phoenix/III/attn_fix0.json`)
An independent reference decodes the pools in Python and computes the attention in float64 (decode, K.q, softmax, P.V, inverse Hadamard). A float32 emulation then adds one rounding at a time. Relative L2 error of the merged, un-rotated output against FP64, median (max) over slots:

| stage | error vs FP64 |
|---|---|
| GPU scalar `attn_chunk_v2<6>` | 2.1e-7 (3.0e-7) |
| emulation, all FP32 | 3.5e-7 (6.8e-7) |
| + q rounded to FP16 | **6.9e-5** (1.5e-4) |
| + P rounded to FP16 (l from unrounded P) | 4.5e-5 (5.9e-5) |
| + P rounded to FP16, l from rounded P | 2.7e-5 (5.3e-5) |
| + q and P rounded to FP16 | 8.4e-5 (1.7e-4) |
| GPU tensor-core `verify_attn<FP4>` | **7.7e-5** (1.5e-4) |

The emulation agrees with each GPU kernel at its own level (scalar vs FP32 emulation 3.9e-7; tensor core vs q16+P16 emulation 3.8e-5, half the error itself), so the stages are attributed correctly. The NVFP4 decode is exact (both kernels decode to the same values). The first meaningful difference is **the FP16 rounding of q before K.q**: score errors up to 2.0e-3 (log2 domain, after the 1/16 scale) shift the softmax weights. **The FP16 rounding of the probabilities** is the second, smaller contribution; the inconsistency between the rounded numerator and the unrounded sum accounts for about 40 % of that part. Accumulators, softmax, segmented merge and the inverse rotation are FP32 in both kernels and do not contribute at this level. The primary hypothesis (FP16 P.V) is confirmed as a contributor, but it is not the largest one.

## Corrections (each GPU kernel measured on its own capture, 16 slots, 64 rows)
`BASALT_PHX_ATTN_FIX` selects, at load, bounded changes inside `verify_attn<FP4>` only:
- bit 1, **q high/low**: q = fp16(q) + fp16(q - fp16(q)); a second MMA per K tile accumulates K.q_low into the same FP32 accumulators (16 more MMAs a tile);
- bit 2, **P high/low**: the residual p - fp16(p), exchanged like p, as a second B operand of V^T.P (16 more MMAs a tile);
- bit 4, l summed from the FP16 probabilities (a probability-consistency variant, screened only).

| FIX | error vs FP64, median (max) | per-head max, median |
|---|---|---|
| 0 (631600e40) | 7.7e-5 (1.5e-4) | 1.8e-4 |
| 1 q high/low | 2.3e-5 (3.9e-5) | 8.3e-5 |
| 2 P high/low | 6.7e-5 (1.4e-4) | 1.8e-4 |
| 4 l from rounded P | 7.0e-5 (1.4e-4) | 2.0e-4 |
| **3 q and P high/low** | **3.6e-7 (4.5e-7)** | 6.7e-7 |
| 7 (3 + 4) | 3.6e-7 (4.5e-7) | 6.7e-7 |
| scalar FP32 (same captures) | 2.0e-7 (3.1e-7) | |

FIX 3 brings the tensor-core kernel to FP32 level (1.8x the scalar kernel's error, 210x below 631600e40's). It is the candidate; bit 4 adds nothing on top of it.
## Candidate U+W+f (pre-registered before its runs)
Engine `basalt-phx-main-wf` = upstream main `cd902c8` + W + `patches/phoenix/main-attn-fix`, run with `BASALT_PHX_ATTN_FIX=3`. Jobs: six-request A/B against rc2 (reported: equality with the scalar kernel's bits is not required), corpus x3, stream. Rule: the unchanged A3 entry rule for the upstream port: median tasks/GPU-h > 1.02 x 1,582.6 = 1,614.3, validated >= 146 in every run, McNemar p >= 0.05 against Rp r1 in every run. If U+W+f validates like rc2 but misses the productivity bar, PR #2606 (direct-decode NVFP4 verify attention, reported 31 to 39 % faster kernels) is the one upstream optimization that could pay for the correction; it is screened only then, with the same correction ported onto its kernel.
