# SPEC: FP8 sparse-indexer key cache (WILDFIRE W2)
Status: specification only. No engine code, no GPU run. Source basis: `docs/WILDFIRE_CAMPAIGN.md` W2, `docs/KV_ALLOCATION_MODEL.md` [D], `docs/KV_SIX_AGENT_POOL.md`. Engine reading: Basalt `53aa09a6`.
## Mechanism
The sparse-attention indexer scores every pooled block of 4 cells against the query and keeps the top 2,048 blocks (`idx_block` 4, `idx_top_k` 2048, `idx_dim` 128, 4 indexer heads).
Today each pooled key is an FP32 row of 128 values (512 B per block, 128 B per position and layer, `decode/layer.cpp:495`), scored by `block_scores_kernel`, `block_scores_tc_kernel` (tensor-core) and `block_scores_seg_kernel` in `kernels/qsa_select.cu`, selected by `block_topk_reg_kernel` and variants; the append path is `native_qsa_indexer_body.inc` (`pooled[b*D+d] = y`).
Change: store each pooled row as E4M3 codes (128 B) plus one FP32 scale per row (4 B), 132 B per block, 33 B per position and layer. The append kernel quantizes the finished block's pooled key (`amax/448` scale, saturating cast). Scoring dequantizes in registers (FP32 accumulate) in a first variant, or runs the query in E4M3 against the E4M3 keys on the FP8 tensor-core path in a second variant. The same layout is needed for the drafter's indexer rows only if they are kept (they are allocated and never read, 128 B per position; removing them is a separate, larger saving).
## SM120 capability
- E4M3 conversion (`cvt.rn.satfinite.e4m3x2.f32`) and warp-level FP8 MMA (`mma.sync ... m16n8k32 ... e4m3`) are available from sm_89; the block-scaled `kind::f8f6f4` forms are sm_120a. The pinned engine already compiles `sm_120a` (E2M1 `OMMA` found by the FIRST LIGHT SASS audit, `results/firstlight/sm120/sass-audit.json.gz`). Before implementation, confirm by compiling the scoring kernel with `nvcc -arch=sm_120a` and reading the SASS (`QMMA`/`OMMA` families); no GPU is needed for that.
- Scoring is memory-bound at long context (the whole pooled cache is read per decode step per layer), so the 3.9x byte reduction is the main speed argument, not the instruction mix.
## Numerical risk
- The indexer only ranks blocks; an error matters when it changes membership of the top 2,048 (or near the cut) and then drops a block the attention needed. E4M3 has 3 mantissa bits: relative error up to 6.25% per value, partly cancelling in a 128-term dot product, but ties and near-ties at the cut move.
- Risk is long-context retrieval (needle, multi-hop), not short-context perplexity. Under the NVFP4 KV, the indexer keys come from pre-quantization K, so FP8 indexer error and KV error compound; measure the pair.
- Per-row scale hides a single outlier channel behind the row amax: rows with a large outlier lose resolution on the rest. Per-group-of-32 scales (4 scales, 16 B per row, 144 B total) are the fallback.
## Memory impact (derived arithmetic, `kv_alloc`)
Per position over the 10 attention layers: 1,280 B now, 330 B with FP8 (saves 950 B). At NVFP4 KV (`docs/KV_SIX_AGENT_POOL.md`, drafter by pool use): marginal 7,744 B to 6,794 B per position, pooled positions 1,200,290 to 1,368,125 (+14.0%); six agents at 262,144 need 9.95 GiB instead of 11.34 GiB, still above the 8.66 GiB free (derived), so FP8 indexing alone does not close that gap. Removing the unused drafter indexer rows too gives 6,666 B and 1,394,396 positions. At FP16 KV the saving is 4.4% of the marginal bytes.
## Measurement method
1. CPU first: reproduce the indexer on captured Q/K from real prompts (capture-and-replay, `docs/KV_PROFILES.md`), compute top-2,048 block-set agreement (Jaccard and recall of the FP32 set) per layer at 8K, 32K, 128K, 256K, for E4M3 per-row and per-32 scales.
2. Kernel level (GPU window, separate authorization): scoring plus selection latency and temporary storage for FP32 versus FP8 at 32K, 128K, 256K from Nsight Systems (`docs/NSIGHT_STAGING.md`); `dram__bytes` and `sm__inst_executed_pipe_tensor` from Nsight Compute on the selected kernels only.
3. End to end: decode tok/s and MTP acceptance (`docs/SPECTRE_COUNTERS.md`) at 32K and above, long-context retrieval and tool-call accuracy against the FP32 indexer on paired prompts.
4. Capacity: the allocation fit from `tools/wildfire/kv_measure.py` (wf-01-fl04-v2) must show the marginal bytes drop by the predicted 950 B per position.
## Promotion criteria (set before any run)
- Gate (admission, from W2): indexer scoring plus selection exceed a stated share of decode step time at 32K and above, or the indexer cache is what limits capacity.
- Block-set recall against FP32 at least 0.99 on average and no layer below 0.97 at 32K; retrieval and tool-call accuracy within the margin and sample count fixed beforehand; MTP acceptance not lower by more than the pre-set margin.
- Decode latency at 32K and above not worse than the FP32 indexer, unprofiled.
- Control engine (CUDA 13.3 `2a4a5a79`) unchanged; candidate behind an opt-in flag, new flake output and experiment id.
