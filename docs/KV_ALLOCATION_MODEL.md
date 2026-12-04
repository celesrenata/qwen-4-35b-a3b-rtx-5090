# KV allocation model (IGNITION section 4)
Code: `tools/quantize/kv_alloc.py`. Tests: `tests/quantize/test_kv_alloc.py`. Engine: Basalt `53aa09a6` (third_party/basalt), read, not run.
Evidence labels: **[T]** idealised payload, **[D]** derived from the pinned engine source, **[M]** measured on a GPU. There is no [M] yet.
The 1.25M to 1.48M position estimate in `docs/KV_PROFILES.md` used [T] payload plus an FP8 pooled indexer. It is superseded by the [D] numbers below.

## What the engine really stores (qwen4exp, `--kv` values)
| `--kv` | stored per layer and position (K+V, 2 KV heads) | source |
|---|---:|---|
| fp16 (default) | 2,048 B | `decode/layer.cpp` `kv_pool_bytes` |
| int8 | 1,056 B (codes + fp16 scale per 64) | `kernels/kv_q8.hpp` |
| k8v5 | 928 B | `kernels/kv_k8v5.hpp` |
| k8v4 | 816 B | `decode/layer.cpp` hybrid, help text |
| **nvfp4** | **576 B** = 2 heads x 2 arrays x 144 B | `kernels/kv_q4.hpp`, `kv_q4.cu` `fp4_group`, `kv_fp4.cuh` |

`--kv fp8` in the engine is for other models' compressed-attention caches. KV-1 (FP8, no scale) has no native qwen4exp allocation, so the matrix uses the engine's own five values. The engine's `nvfp4` is two 16-value groups per 18-byte slot, one E4M3 scale byte per group, E2M1 codes, no second-level scale. K, V and Q go through a 256-point Hadamard first, and the attention output is rotated back.

## The directive's arithmetic, reproduced [T]
144 B per head row (16 groups x (8 B codes + 1 B scale)); 576 B per layer-position; 5,760 B per position over the 10 backbone attention layers; 6,336 B with an equivalent MTP layer. These are exact for the nvfp4 slot layout. They are not the allocation.

## What else the engine allocates per position [D]
- **Indexer keys.** FP32 pooled rows of 128 values, one row per `idx_block` = 4 cells (`layer.cpp:495`): 128 B per cell and layer, 1,280 B per position over 10 layers. They are not FP8 and not compressed. At nvfp4 this is 22% on top of the KV payload.
- **RoPE tables.** FP32 cos and sin for n_rot/2 = 32 pairs: 256 B per position, once per session (the drafter state shares its session's table, `mtp/load.cpp:166`).
- **Cell scores.** `max_cells x 4` B per session (`qsa_buffers_bytes`), allocated for the whole session context.
- **Page size** is 4 cells (`qsa_real_shapes`), so rounding inside a page is at most 3 cells per array.
- **Mapping.** Elastic arrays are reserved for the full context and mapped in steps of 4 allocation granules (`elastic_array.hpp`). The model assumes a 2 MiB granule (8 MiB step) and charges the worst case, one unused step per range: one grouped K/V range, one indexer range per layer and the rope pair, per session. The granule is an assumption until the driver is queried.

## MTP, verified rather than assumed
The drafter state is built from the same `ModelGeometry` and `qsa_shapes(g)`: 2 KV heads, head_dim 256, same rows as the backbone. Tensor shapes agree (`mtp.layers.0.self_attn.k_proj` is [512, 2048], `q_proj` [8192, 2048], `o_proj` [2048, 4096]). Its K/V is **persistent** for the whole `max_cells` (`ring = -1`, fully resident). It becomes a ring only under `--kv-resident` streaming, which `--kv nvfp4` forbids. Under `k8v4` and `k8v5` the drafter falls back to plain INT8 (`mtp/load.cpp:154-156`). The state-size formula also allocates pooled indexer rows that the drafter never reads (`qsa_state_bytes`): 128 B per position, [D] pending GPU confirmation that those pages are mapped.

## Fixed per session [D]
GDN recurrence 2 MiB + convolution 96 KiB per GDN layer, 30 layers: **62.8125 MiB** (`conversation_state_sizes`). PLE history 9 x 8192 x 4 B (the width 8192 comes from tensor shapes). Indexer tail, dead row and block position: about 20 KiB.

## Engine planner constants, not allocations [D]
Verify windows 96 MiB. Batch window rows (64 - 8) x 6 MiB = 336 MiB with 2 or more slots. Slot windows 24 MiB. Lazy kernel modules 96 MiB. One GDN snapshot (62.8 MiB) for a rolled-back guess when the prompt cache is on. Prompt-path workspace 160 MiB + 680 KiB per chunk token only when the prompt path does not borrow expert slots (borrowing is the default with an expert profile). Default `--vram-reserve` 700 MiB, floor 128 MiB (256 MiB with GPU memory pages).

## Not derivable from source (unknown until measured)
CUDA context, cuBLAS workspace, CUDA graph memory, decode scratch (`qsa_decode_attn_scratch_floats`), hyper-connection workspace (`gr_workspace_bytes`, small), allocator fragmentation. The `reserve` column of the matrix is the margin for these. FIRST LIGHT records `cudaMemGetInfo` before and after each load stage to turn them into [M].

## Allocation by category at the production target (nvfp4, 1,081,296 positions, 6 slots)
<!-- BEGIN GENERATED: kv-alloc-categories -->
| category | evidence | bytes | MiB |
|---|---|---:|---:|
| backbone_kv_payload | [T] payload | 6,228,264,960 | 5,939.7 |
| mtp_kv_payload | [T] payload | 622,826,496 | 594.0 |
| backbone_kv_payload | [D] derived | 6,228,264,960 | 5,939.7 |
| backbone_indexer_keys | [D] derived | 1,384,058,880 | 1,319.9 |
| rope_tables | [D] derived | 276,811,776 | 264.0 |
| session_cell_scores | [D] derived | 4,325,184 | 4.1 |
| mtp_kv_payload | [D] derived | 622,826,496 | 594.0 |
| mtp_indexer_keys_unused | [D] derived | 138,405,888 | 132.0 |
| gdn_recurrent_and_conv | [D] derived | 395,182,080 | 376.9 |
| ple_history | [D] derived | 1,769,472 | 1.7 |
| qsa_indexer_tail_dead | [D] derived | 185,280 | 0.2 |
| granule_waste_max | [D] derived | 528,482,304 | 504.0 |
| verify_windows | [D] derived | 100,663,296 | 96.0 |
| lazy_kernels | [D] derived | 100,663,296 | 96.0 |
| batch_window_rows | [D] derived | 352,321,536 | 336.0 |
| slot_windows | [D] derived | 25,165,824 | 24.0 |
| rollback_gdn_snapshot | [D] derived | 65,863,680 | 62.8 |
| **payload total** | [T] | 6,851,091,456 | 6,533.7 |
| **derived total** | [D] | 10,224,989,952 | 9,751.3 |
| measured residency | [M] | none | none |
<!-- END GENERATED: kv-alloc-categories -->

## Recalculated 60-pack matrix (6 slots, persistent MTP)
`weights GiB` is the GPU-resident weight budget, `reserve` the margin beyond every category above. The R0 pack's GPU weights are 20.060 GiB (+0.275 GiB MTP).
<!-- BEGIN GENERATED: kv-alloc-matrix -->
| weights GiB | KV | reserve GiB | payload-only positions [T] | engine-derived positions [D] | derived meets 1,081,296 | payload-only would have met |
|---:|---|---:|---:|---:|---|---|
| 24 | fp16 | 1.5 | 302,312 | 216,573 | no | no |
| 24 | fp16 | 2.5 | 254,650 | 172,196 | no | no |
| 24 | fp16 | 3.5 | 206,987 | 127,819 | no | no |
| 24 | int8 | 1.5 | 586,303 | 394,474 | no | no |
| 24 | int8 | 2.5 | 493,867 | 313,645 | no | no |
| 24 | int8 | 3.5 | 401,430 | 232,815 | no | no |
| 24 | k8v5 | 1.5 | 658,910 | 436,538 | no | no |
| 24 | k8v5 | 2.5 | 555,027 | 347,089 | no | no |
| 24 | k8v5 | 3.5 | 451,143 | 257,640 | no | no |
| 24 | k8v4 | 1.5 | 738,986 | 481,459 | no | no |
| 24 | k8v4 | 2.5 | 622,478 | 382,806 | no | no |
| 24 | k8v4 | 3.5 | 505,969 | 284,152 | no | no |
| 24 | nvfp4 | 1.5 | 1,074,889 | 654,698 | no | no |
| 24 | nvfp4 | 2.5 | 905,422 | 520,547 | no | no |
| 24 | nvfp4 | 3.5 | 735,956 | 386,396 | no | no |
| 22 | fp16 | 1.5 | 397,637 | 305,326 | no | no |
| 22 | fp16 | 2.5 | 349,975 | 260,949 | no | no |
| 22 | fp16 | 3.5 | 302,312 | 216,573 | no | no |
| 22 | int8 | 1.5 | 771,176 | 556,134 | no | no |
| 22 | int8 | 2.5 | 678,739 | 475,304 | no | no |
| 22 | int8 | 3.5 | 586,303 | 394,474 | no | no |
| 22 | k8v5 | 1.5 | 866,678 | 615,435 | no | no |
| 22 | k8v5 | 2.5 | 762,794 | 525,986 | no | no |
| 22 | k8v5 | 3.5 | 658,910 | 436,538 | no | no |
| 22 | k8v4 | 1.5 | 972,003 | 678,765 | no | no |
| 22 | k8v4 | 2.5 | 855,495 | 580,112 | no | no |
| 22 | k8v4 | 3.5 | 738,986 | 481,459 | no | no |
| 22 | nvfp4 | 1.5 | 1,413,823 | 922,999 | no | yes |
| 22 | nvfp4 | 2.5 | 1,244,356 | 788,848 | no | yes |
| 22 | nvfp4 | 3.5 | 1,074,889 | 654,698 | no | no |
| 21 | fp16 | 1.5 | 445,300 | 349,703 | no | no |
| 21 | fp16 | 2.5 | 397,637 | 305,326 | no | no |
| 21 | fp16 | 3.5 | 349,975 | 260,949 | no | no |
| 21 | int8 | 1.5 | 863,612 | 636,964 | no | no |
| 21 | int8 | 2.5 | 771,176 | 556,134 | no | no |
| 21 | int8 | 3.5 | 678,739 | 475,304 | no | no |
| 21 | k8v5 | 1.5 | 970,561 | 704,884 | no | no |
| 21 | k8v5 | 2.5 | 866,678 | 615,435 | no | no |
| 21 | k8v5 | 3.5 | 762,794 | 525,986 | no | no |
| 21 | k8v4 | 1.5 | 1,088,512 | 777,419 | no | yes |
| 21 | k8v4 | 2.5 | 972,003 | 678,765 | no | no |
| 21 | k8v4 | 3.5 | 855,495 | 580,112 | no | no |
| 21 | nvfp4 | 1.5 | 1,583,290 | 1,057,150 | no | yes |
| 21 | nvfp4 | 2.5 | 1,413,823 | 922,999 | no | yes |
| 21 | nvfp4 | 3.5 | 1,244,356 | 788,848 | no | yes |
| 20 | fp16 | 1.5 | 492,962 | 394,080 | no | no |
| 20 | fp16 | 2.5 | 445,300 | 349,703 | no | no |
| 20 | fp16 | 3.5 | 397,637 | 305,326 | no | no |
| 20 | int8 | 1.5 | 956,049 | 717,793 | no | no |
| 20 | int8 | 2.5 | 863,612 | 636,964 | no | no |
| 20 | int8 | 3.5 | 771,176 | 556,134 | no | no |
| 20 | k8v5 | 1.5 | 1,074,445 | 794,332 | no | no |
| 20 | k8v5 | 2.5 | 970,561 | 704,884 | no | no |
| 20 | k8v5 | 3.5 | 866,678 | 615,435 | no | no |
| 20 | k8v4 | 1.5 | 1,205,020 | 876,072 | no | yes |
| 20 | k8v4 | 2.5 | 1,088,512 | 777,419 | no | yes |
| 20 | k8v4 | 3.5 | 972,003 | 678,765 | no | no |
| 20 | nvfp4 | 1.5 | 1,752,757 | 1,191,300 | yes | yes |
| 20 | nvfp4 | 2.5 | 1,583,290 | 1,057,150 | no | yes |
| 20 | nvfp4 | 3.5 | 1,413,823 | 922,999 | no | yes |
<!-- END GENERATED: kv-alloc-matrix -->

## Consequences
1. The [T] matrix overstated nvfp4 capacity because it omitted the FP32 indexer keys (22% of the payload), the persistent MTP KV and its unused indexer rows, rope tables, per-session fixed regions and the window planner constants.
2. At 21 GiB of weights and above, no pack reaches 1,081,296 positions at 6 slots. A 20 GiB weight budget with a 1.5 GiB reserve does (R0's 20.34 GiB is within a few percent of that line).
3. The indexer keys are now the second-largest KV cost. Storing them in FP8 or pooling them more coarsely is an engine change, not a writer-policy change, and is outside this directive.
