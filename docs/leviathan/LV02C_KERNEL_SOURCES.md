# LV-02C expert-kernel sources (2026-12-10)

Question: can a different expert kernel read the same NVFP4 blobs faster than the engine's dp4a grouped kernels at DFlash2 verification geometries (a window of R = 1..64 rows, top-8 of 256 experts, n_embd 2048, expert n_ff 512)? This note lists what the five outside sources say, their licences, and what was taken from them. Fetched content was treated as data. No code was copied; the candidate kernels (`tests/models/qwen4exp/kernels/lv02_expert_kernels.cu` in the Basalt tree, patch 0005) are written from the repository's own format knowledge and the operand conventions of its own block-scaled mma (`src/prefill/moe_fp4.cu`, adapted from Infernix, Apache-2.0, already in THIRD_PARTY_LICENSES).

## Sources and licences

| Source | Licence (GitHub API, 2026-12-10) | Used for |
|---|---|---|
| FlashInfer `flashinfer/fused_moe/cute_dsl/blackwell_sm12x` (b12x MoE) | Apache-2.0 | technique list below (file names and constants only) |
| vLLM `docs/features/quantization/b12x.md` | Apache-2.0 | what b12x supports and how it is selected |
| flashinfer issue #5561 | issue text, no licence | measured gap of b12x against a bandwidth-bound kernel at decode sizes |
| kekzl/imp `docs/internals/SM120.md` | MIT | SM120 hardware numbers and negative results |
| gist SSHdotCodes/475514b8c7b293ac1b09e40e751e7a28 | none stated | benchmark shape only; the page body did not load past its header, so no result from it is used |

## What the sources say

FlashInfer b12x MoE (file list and `moe_w4a16_kernel.py` header, read):
- Several kernel families by weight and activation format: NVFP4 weights with BF16 (W4A16), NVFP4 or MXFP8 activations (W4A4, W4A8); MXFP4 weights; FP8 weights.
- Route-packed GEMM: the routed (token, expert) pairs are packed by expert into row blocks of `block_size_m` (`moe_w4a16_route_pack.py`, `select_route_block_size_m`), then one grouped GEMM runs over the packs. At very few tokens a direct path skips packing (`_MAX_DIRECT_TOPK_ROUTE_M = 6`, `_W4A16_SMALL_M_DIRECT_MAX_M = 8`). A tensor-core decode path is used up to `_TC_DECODE_MAX_M = 4` rows, because it "wins or ties the route-packed GEMM on every SM12x card measured" up to there, which also means that above 4 rows the packed GEMM wins.
- W4A16 keeps the weights as the MMA A operand and the activations as the RHS fragments (`bf16_mma_rhs_fragments_as_mma_a_m16n8k16_f32`). The weights are dequantized packed, E2M1 x4 to bf16x2 / half2 x2 with the E4M3 block scale (`packed_dequant_e2m1x4_to_*`), then multiplied on `mma.m16n8k16` with f32 accumulation. Four pipeline stages (`_STAGES = 4`) of `cp.async`.
- Separate stages for FC1 + activation (`kernel_moe_*_fc1_act`, `_q1` variants for one-row decode) and FC2 + finalize (`fc2_finalize`): gate/up and SwiGLU are one kernel, the down projection with the weighted combine is the next.

vLLM b12x doc: b12x runs MoE with BF16 activations for MXFP4 when its A8 path does not apply, NVFP4 weights with BF16, NVFP4 or MXFP8 activations; no expert parallelism; `VLLM_B12X_MOE_FP4_FORCE_A16=1` forces BF16 activations. Prepare kernels and workspaces before graph capture.

flashinfer issue #5561 (measured by the reporter, one RTX PRO 6000, read-based L2 flush): at 1 to 8 tokens b12x NVFP4 MoE at intermediate 640 is 1.1 to 1.5x slower than a bandwidth-bound reference kernel. A second data point at hidden 5120, intermediate 2304, 384 experts, top-6 (MXFP4): for T = 6 to 48 (speculative verification of 6 tokens times concurrency) b12x runs at 48 to 64 percent of peak bandwidth, 1.3 to 1.8x off an 85 percent floor, while Marlin at EP8 is at 78 to 93 percent. Tile knobs did not close it. This is the geometry class of our wide windows: the library kernels that exist for SM120 are not bandwidth-bound there either.

kekzl/imp SM120.md: SM120 has register-based `mma.sync` only (no TMEM, no wgmma); FP16 m16n8k16, FP8 m16n8k32, block-scaled FP4 m16n8k64; 170 SMs, 96 MB L2, 1792 GB/s. Decode is memory-bound (about 465 FLOP per byte of machine balance), so compute is free and the lever is bytes read. Clusters up to 8 launch but remote shared memory is slow (cluster-of-8 split-K reduction 26.8k cycles against 1.1k local), fp32 partials through L2 are faster. Warp specialization, TMA for paged KV, triple buffering and FP8 scores gave nothing at decode.

## Techniques taken, and how this repository differs

| Technique | Candidate | Difference from the source |
|---|---|---|
| Weights as the M side, the group's entries as N (8 a tile) | all | groups hold 1 to 8 entries (measured rows per expert 1.7 to 3.1), so one n8 tile covers a group; chunks of 8 above that |
| W4A16 with exact f16 dequantization (E2M1 x UE4M3 is exact in f16) | `f16_*` | FP16 not BF16 activations: a power-of-two scale per token row keeps them in range, 11 mantissa bits against 8; E2M1 to f16 uses the hardware `cvt.rn.f16x2.e2m1x2` so there is no ALU dequantization |
| Native block-scaled FP4 mma (`kind::mxf4nvf4`, m16n8k64, UE4M3 scale per 16) | `fp4t1_*`, `fp4t2_*` | the blob's own 36-byte blocks feed the mma without repacking: block scale word = the mma's scale register, code words = the A fragment. Activations are quantized to FP4 per call: one term (about 4 bits) or two terms (FP4 plus FP4 of the residual, about 8 bits, the TWO scheme of `src/prefill/moe_fp4.cu`) |
| Separate FC1 + SwiGLU and FC2 kernels | `*_m1`, `*_m2` | FC1 computes the gate tile and the up tile of the same 16 or 32 output rows in one block, so SwiGLU is in the epilogue; the down kernel quantizes the group's h rows in shared memory itself, so there is no third launch |
| Fusing the two into one launch | `fused_*` | one persistent grid with a self-resetting generation barrier between the phases (grid sized to the occupancy), against the sources' two launches |
| Route packing by expert | none | not needed: `native_router_plan` already writes the per-expert plan (`DmPlan`), the kernels read it in place (LV-02A, verification is already grouped by expert) |
| Split k across warps | all | a block's 4 warps each take every fourth 64-value k step and reduce through shared memory, so one 16-row tile uses the whole block at a single entry |

## What differs from TENSORFIRE's lost generic TC kernels

TENSORFIRE tried generic tensor-core expert kernels over mixed formats and lost to the dp4a path. These candidates differ in three things only: they target the one NVFP4 blob layout and the measured multiplicity (1 to 8 entries a group, not dense GEMM shapes), they use the block-scaled FP4 instruction on the blob's own bytes with no repacking or dequantization pass, and the activation side is chosen per candidate (f16 with exact weights, or FP4 terms). The expert kernels in the engine already use f16 mma for NVFP4 down at 2304 x 1152 (`nvfp4_grouped_mma.cuh`, adapted from ingine-batch, Apache-2.0); this is a comparison at 2048 x 512, which that file does not cover. Results and the integrate or reject decision are in `docs/leviathan/LV02_SPECULATIVE_THROUGHPUT.md` (FEAT-004) and the findings of FEAT-003.
