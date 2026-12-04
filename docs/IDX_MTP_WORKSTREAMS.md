# IDX and MTP optimization workstreams (prepared; nothing implemented in the engine, nothing run on a GPU)
Both start after FL-01 and are measured against the unchanged native reference (R0-Basalt, `--kv` as FL-01). Neither is a prerequisite for FIRST LIGHT. Labels: **[S]** read from the pinned source (`third_party/basalt@53aa09a6`), **[D]** derived, **[U]** unverified until a GPU or a build exists.

## IDX: the indexer key cache
### Layout and allocation, from the source
- Geometry: 10 of the 40 layers are QSA layers with an indexer. `idx_dim = 128`, 4 indexer query heads, one key head (`shape.hpp:18-23`); `idx_block = 4` cells per pooled key (`layer.cpp:461`, `meta.hpp:98-103`); `idx_top_k` must be a multiple of `idx_block` (`meta.hpp:133`) [S].
- Per layer and sequence (`decode/layer.hpp:248-253`, `layer.cpp:461,508,725-729`): `idx_pooled` = `(max_cells / idx_block + 2)` rows of 128 `float` (512 B per row, **128 B per cell**); `idx_tail` = `(idx_block - 1) x 128` floats = 1,536 B (raw keys of the block being filled); `idx_dead` = 128 floats (the spare slot's key, constant for the sequence); `idx_block_pos` = one int32 [S].
- A row is written once per block, at the block's first cell, after the pooling and rotation (`layer.hpp:412`) [S].
- Paging: when `page_size % idx_block == 0` the pooled rows page with the K/V (`layer.cpp:474-476`, `623-628`: `page_size / idx_block` rows per page); otherwise they are a separate array [S]. The KV allocation model assumes a 2 MiB granule [U].
- The drafter keeps persistent K/V "(dense attention: no indexer state is read)" (`decode/mtp/load.cpp`), but the state-size formula still allocates its pooled rows: 138,405,888 B (132.0 MiB) at 1,081,296 positions that nothing reads (`docs/KV_ALLOCATION_MODEL.md`) [S, D]. **Removing that allocation costs no precision and is separate from IDX-1..4.**
- Scoring (`kernels/qsa_select.cu`): `score(q, b) = sum over 4 heads of relu(q_h . k_b)`, K = 128; the open tail block uses `dead` and adds 1e9 when the block is not full; then block top-k (`block_topk_*`). Variants: a warp kernel (`block_scores_kernel`, `_rg_`, float4 loads), a batched-slot kernel (`_seg_`), and a tensor-core kernel (`block_scores_tc_kernel`) that splits each FP32 operand into TF32 hi and lo ("3xTF32", FP32-level accuracy, but the sum order differs, so near-ties can select differently) with key-norm bounds (`tp_keys_kernel`) [S].
- Everything that reads or copies the pooled rows would change with the storage type: the append and pooling kernel (`native_qsa_indexer*.cu`), all scoring entry points above, prefill (`prefill/qsa.cpp`), verify (`verify_kernels.cu`), rollback and the snapshot copy (`layer.cpp:994-999` copies `idx_pooled` rows, tail, dead row and block position), and the conversation snapshots and their on-disk cache (`conversation_snapshot.hpp`): a format version bump, and old snapshots must be refused [S].

### Profiles (independent; each is its own engine build and own authorization)
Bytes per pooled row, per cell and layer, and for the target pool (1,081,296 positions, 10 layers, 270,324 rows per layer) [D]:
| profile | storage | accumulation | B/row | B/cell | pool MiB | saved MiB | note |
|---|---|---|---:|---:|---:|---:|---|
| IDX-0 | FP32 | FP32 | 512 | 128 | 1,319.9 | 0 | the reference; as shipped |
| IDX-1 | BF16 | FP32 | 256 | 64 | 660.0 | 660.0 | converts in registers; no scale |
| IDX-2 | FP8 E4M3, one F32 scale per row | FP32 | 132 | 33 | 340.3 | 979.6 | scale needed: E4M3 saturates at 448 |
| IDX-3 | MXFP8: E4M3 plus E8M0 scale per 32 values (4 per row) | FP32 | 132 | 33 | 340.3 | 979.6 | scales match K = 128 = 4 x 32; same bytes as IDX-2 |
| IDX-4 | NVFP4 with Four Over Six scale choice (UE4M3 per 16, 8 per row) | FP32 | 72 | 18 | 185.6 | 1,134.3 | **experimental only**; adds a row-level F32 scale if the pooled range needs it |
At the FL-01 context (8,192) the whole pool is 10.0 MiB, so these save nothing there; the value is at 262,144 and 1M positions. Whether FP32 keys are even needed for correct selection is the question the qualification answers; it is not assumed.

### Native SM120 scoring with FP32 accumulation (design)
Storage precision does not force accumulation precision. All variants accumulate in FP32; the ReLU is applied per head on the FP32 dot product, exactly as in `block_scores_kernel`.
- IDX-1: load BF16 key fragments, `mma.sync ... m16n8k16 ... bf16 ... f32` against a BF16 query, or convert to TF32 and reuse the existing TF32 structure with a single (not 3x) pass; accumulate FP32. No split is needed because the key has only 8 bits of mantissa already.
- IDX-2: FP8 key in shared memory (halves the traffic again); two forms to compare: (a) convert E4M3 to BF16 in registers, BF16 query, `m16n8k16`; (b) quantize the query per (query, head) to E4M3 and use `m16n8k32 ... e4m3.e4m3.f32` (K = 128 is 4 k-steps). Apply `scale_k x scale_q` in FP32 after the accumulate, before the ReLU.
- IDX-3: block-scaled `mma ... kind::mxf8f6f4 ... block_scale` with E8M0 scales per 32 (K = 128 is 4 scale groups).
- IDX-4: block-scaled `kind::mxf4nvf4` with UE4M3 per 16 (K = 128 is 2 k64 steps); keys packed by the Four Over Six writer already verified on the CPU (`docs/F6_NUMERICAL_CHARACTERIZATION.md`).
- **[U] to check before writing code:** these instruction forms against the PTX ISA shipped with CUDA 13.3, and whether block-scaled MMA on SM120 needs the architecture-specific target `sm_120a`; the build uses `CMAKE_CUDA_ARCHITECTURES=120`.
- Pool write: quantize at the block's first cell in the existing pooling kernel; the tail block (`idx_tail`, `idx_dead`) stays FP32, it is 2 KiB per layer and exact tie-breaking (`+1e9`) depends on it.
- Keep the 3xTF32 FP32 path as IDX-0. Each profile is a separate compile-time mode, so the reference binary is unchanged.

### Qualification (each against IDX-0 on the same prompts and the same engine build)
| metric | how | accept when |
|---|---|---|
| score error | dump `block_scores` (FP32) for IDX-0 and the profile on real attention states from long prompts; relative error per block, plus error where `q.k` is within the profile's rounding of 0 (the ReLU boundary) | reported as distribution; no threshold fixed in advance |
| top-k block overlap, selected-block recall | `|top_k(profile) ∩ top_k(IDX-0)| / k`, per layer and per query | recall reported per layer; a layer with systematically lower recall is named |
| ranking-boundary stability | scores of ranks `k-8 .. k+8`; fraction of queries whose k-th and (k+1)-th blocks swap | reported |
| attention-output error | QSA output (before `o_proj`) relative L2 and cosine vs IDX-0, and final logits KL and top-1 agreement | reported; any top-1 disagreement on greedy ids is itself listed |
| long-context retrieval | needle retrieval at 32K, 128K, 262K (prompts from the encoder, fixed seeds) | success rate vs IDX-0 |
| agentic task accuracy | the tool-call and multi-turn sets of the calibration corpus, once it is complete | pass rate vs IDX-0 |
| indexer latency | per-layer `block_scores` + top-k time (events), at 8K, 64K, 262K, 1M | ms and bytes moved |
| measured VRAM savings | `nvidia-smi` and the engine's own allocation lines before and after, at fixed `--max-context` | compared with the table above |
Needs a GPU and a separate authorization for each profile. Nothing was run.

## MTP: the drafter
### What exists [S]
- The converter writes the drafter's routed experts as **Q2_0**, one blob per expert, from the BF16 fused tensors `mtp.layers.0.mlp.experts.*` (`tools/convert/checkpoint.py:1207`); size 226,492,416 B = 884,736 B per expert x 256 [V].
- The engine's MTP loader reads **only Q2_0 blobs** (`decode/mtp/load.cpp:102-103`: `q2_blob_bytes(n_embd, n_ff)`); there is no other branch. The Q2_0 expert kernels are shared with the main model (`s2_expert_grouped_body.inc`, group of 64 weights with an FP16 scale). Any other expert format needs a loader branch and a kernel route in the drafter; the main model's NVFP4 expert kernels are candidates for reuse [U].
- MTP cannot be disabled in `basalt` generate mode for this pack (the pack has MTP sections, `qfn_run.cpp:64`); `--spec 0` or `1` exists only under `--serve` (`options.cpp normalize_speculation_options`) [S]. The drafter's K/V is persistent and its indexer state is unused (above). Related flags: `--spec`, `--mtp-window`, `--mtp-max-t`, `--suffix-draft` (prompt lookup, default 3), `--relaxed-drafting` (lossy), `--draft-log`, `--spec-corrupt N` (forced rejection), `--spec-oracle` [S].

### Variants (independent builds of the `mtp/experts` section; the main model is unchanged)
Each is built from the **BF16 master**, `mtp.layers.0.mlp.experts.*` in the local RadixArk shards. A Q2_0 value is never an input to another variant.
| id | drafter experts | bytes for 256 experts [D] | needs |
|---|---|---:|---|
| M0 | disabled (server `--spec 0`) | 0 | exists (server only) |
| M1 | Q2_0 (R0-Basalt) | 216.0 MiB | exists |
| M2 | NVFP4, round-to-nearest from BF16 (same 64-value block layout as the main experts: 1,769,488 B per expert) | 432.0 MiB | converter branch, loader branch [U] |
| M3 | NVFP4, calibrated (scale search or GPTQ-style on the drafter's real input activations, taken from target hidden states) | 432.0 MiB | calibration activations (GPU), M2's engine work |
| M4 | FP8 E4M3, scale per 32 | 780.0 MiB | converter, loader and FP8 expert kernel [U] |
| M5 | BF16 | 1,536.0 MiB | converter, loader, BF16 expert kernel [U] |
Native SM120 NVFP4 execution of the drafter experts means routing the drafter through the main experts' NVFP4 kernels (`dec_moe_*`, `s2_expert_*` neighbours); whether their shapes (gate/up 2048 x 512, down 512 x 2048, 256 experts, 8 routed) fit unchanged is [U] until read against the NVFP4 kernel sources.

### Measure (per variant, same prompts, same engine, one sequence first)
resident drafter bytes (allocation lines); drafting latency per window; acceptance rate per draft position; committed tokens per window; verify time; **end-to-end verified throughput = committed tokens per GPU millisecond** (the objective; acceptance alone is not): `sum(committed) / sum(draft_ms + verify_ms)` over a fixed 512-token greedy completion, plus the server's sustained rate at 1 and 6 sequences once those runs are authorized.

### Correctness (must hold for every variant, against M0's greedy tokens)
Committed tokens equal M0's, or the first divergence is reported with its position (batch shape can fork greedy output, `docs/running.md:226`); forced draft rejection (`--spec-corrupt 3`) leaves text unchanged; after a rejection the **GDN recurrent state, convolution state, indexer state (tail, dead row, block position) and K/V cache** equal the state of a run that never drafted (snapshots compared byte for byte at the same position, using the rollback copy `layer.cpp:994-999`); acceptance is read from the engine's own counters, not from log text alone.
