# LV-04: FlashInfer CAKE vs our QSA attention, and PLE lookup overlap

Status: **partial.** CAKE source study done; no captured-input comparison and no PLE measurement, because gpuq cannot be used from this session (see "Blockers"). No engine change, no flake attribute, no jobs. Date: 2026-12-10.

## CAKE

Source: `flashinfer-ai/flashinfer` tag `v0.7.7`, full SHA `7ac8e6a88583dbb9ca027ba25e1787a8305cfd08` (shallow clone at `~/work/fi/flashinfer`). Our side: Basalt worktree `/tmp/wt-lv03` (lv03, `fe4286dbeee7287888b7da59c1588473db78d37b`).

### What exists on SM120

- `flashinfer/experimental/cake_qsa_nvfp4/` (README.md, `cake_backend.py`, `csrc/`): **sparse paged GQA decode over an NVFP4 KV cache**, 256-dim heads, one query token per row, per-row selection of logical tokens, `bf16(attention) * sigmoid(output_gate)`. Built for sm_80, 9.0, 10.0, 10.3, 10.7 and **12.0 (`sm_120a`, "RTX PRO 6000 Blackwell")** with the `mma.sync` program (no tcgen05 on 12.0). Public entry: `flashinfer/sparse.py:2546` `qsa_sparse_paged_attention`. The README says "Experimental ... no compatibility guarantee", validated on an RTX PRO 6000 (12.0). RTX 5090 is also compute capability 12.0 (the README says 12.1 is excluded, 12.0 only). Auto-selection needs `FLASHINFER_ALLOW_EXPERIMENTAL_AUTO_BACKENDS=1`; `backend="cake"` selects it explicitly.
- `flashinfer/qsa.py` `qsa_forward` / `qsa_indexed_forward`: BF16 only, 12Q/1KV or 24Q/2KV, **SM100/103/107** through cuDNN. Not usable on SM120, not NVFP4.
- `flashinfer/qsa.py` `qsa_topk_indexer`: FP8 indexer, 4 heads x 128, block 4, top 512, **SM107 only** (raises `NotImplementedError` elsewhere). Not usable on SM120.
- `csrc/sparse_mla_sm120/`: sparse **MLA** (DeepSeek V4 NVFP4/FP8), a different attention. Not Qwen4's GQA.

The vLLM blog (2026-12-04) states SM12x QSA uses CAKE; the matching kernel is the cake_qsa_nvfp4 decode above.

### Contract comparison

| Aspect | Ours (cited) | FlashInfer CAKE (cited) | Match |
|---|---|---|---|
| Sparse GQA vs MLA | GQA, HD 256, G = heads/2 query heads per KV head (`qsa_dec_attn_body.inc:7-9`) | GQA, `HEAD_DIM = 256`, `num_qo_heads` multiple of KV heads up to 16x (README "Contract", `cake_backend.py:184`) | yes (16q/2kv fits) |
| Decode vs prefill | decode `qsa_dec_attn`, `qsa_decode_attn`; prefill `qsa_prompt_attn*`, `qsa_prompt_union.cu` | decode only (one query token per row); no sparse prefill for SM120 | decode only |
| Verifier window 1..8 | rows of one window share a block per (chunk, KV head, query) (`qsa_dec_attn.hpp:3-12`) | rows 1..128 supported (split table tuned for rows 1-128) | yes, each row has its own selection |
| KV storage | NVFP4: E4M3 scale per 16 values, E2M1 codes (`kv_fp4.cuh:1-3`); also FP16, Q4_0, INT8 pools | packed E2M1 uint8 `[blocks, page, kv_heads, 128]` + E4M3 scales `[..., 16]` | same element format (16-value scale groups) |
| Global scale | none visible in `kv_fp4.cuh` (per-16 E4M3 scale only) | `k_scale`, `v_scale` NVFP4 global scales (`sparse.py:2546` args) | open: set to 1.0 only if our scales are not pre-divided; needs captured data |
| **Rotation** | **Pools hold Hadamard-rotated K/V** (R0M-KV); the merge un-turns the output with the normalized 256-point FWHT before the gate (`qsa_dec_attn.hpp:23-25`, body `:437-447`) | no rotation anywhere (grep for hadamard/fwht/rotat in `cake_backend.py`, `sparse.py`, `qsa_sparse_paged.cuh` finds none); cache is whatever `nvfp4_quantize_append_paged_kv_cache_with_slot_mapping` wrote | **no.** CAKE would read our rotated cache as plain values: scores are the same only if q is rotated too, and the output needs our un-rotation before the gate, but CAKE applies the gate inside the merge to the rotated output. The gate would be applied to the wrong domain. |
| Partial rotary (RoPE) | `qwen4exp.rope.dimension_count` (`meta.hpp:62`); K stored post-RoPE | K must already be post-RoPE; no RoPE in the kernel | equal in principle; value of n_rot (DFly2 config says 0.25) not re-verified on engine |
| Query precision | `const float* q` (FP32) | BF16 `q` | **no** (rounding q to BF16 changes scores) |
| Selection order / width | chunks of 64 cells in the order of `ids`; the partial sums depend on it (`qsa_dec_attn_body.inc:14`) | tiles of 64 tokens over the row's `logical_indices`, count in last column | tile size equal, intra-tile and split-merge order differ |
| Probability / softmax | FP32 online softmax over 64-cell chunks, `warp_sum` pairings fixed | "same 64-token online softmax and rounding points" within CAKE; compiled `--use_fast_math` | numerically different from ours; CAKE says results are not bit-identical to its own default backend |
| Gate | applied in the merge from fp32 `q_full` gate half; also writes q8_1 blocks of the gated rows (`xq`) for the next GEMM | `bf16(bf16(merged) * sigmoid(gate))` in BF16 | **no** (BF16 gate rounding; no q8_1 emission, a separate quantization kernel would be needed) |
| Page / indexer block | cells 64 per chunk; indexer blocks 4 tokens | pages arbitrary (`page_size`), indexer separate | n/a |

### Verdict

**Supported in a narrow sense, not the exact Qwen4 operation we run.** CAKE's SM120 kernel is a real GQA 256-dim NVFP4 decode with matching storage element format, but our numerical contract differs in four places: rotated K/V pools with an un-rotation before the gate, FP32 q versus BF16 q, the gate and q8_1 emission fused into our merge, and the global scale. Using CAKE would mean changing the cache to the unrotated NVFP4 layout (a quality change, since R0M-KV's rotation is part of its accepted quality) or adding rotation and gate handling outside the kernel. Neither is a drop-in. CAKE's sparse prefill and indexer are not available on SM120.

**Decision: replace nothing.** No evidence of a real decode, long-context attention or verifier time improvement exists, and the preconditions for a fair comparison (unrotated cache from the same weights) are a change of numerics we have not been asked to make. The standalone captured-input comparison (max abs/rel error and time of CAKE vs our `qsa_dec_attn` on identical unrotated NVFP4 inputs) was **not run**: no GPU access (Blockers). If someone runs it, the harness needs: q, K/V NVFP4 codes and scales, `ids` and gate half captured from `BASALT_QWEN4_QSA_TRACE`; call `qsa_sparse_paged_attention(backend="cake")`; and our kernel on the same bytes with `rotate_out=false`.

## PLE overlap

**Not measured.** Static reading only (`src/models/qwen4exp/decode/verify/execution.cpp`, `Verifier::run_begin`, lines 118-250):

- With `ple_dev` unset, `do_ple` is true; the host computes `ngram_rows` for all T tokens and calls `table->prefetch_batch` (lines ~123-140) before the window's graph is launched, so the row-hash and prefetch are on the critical path of launch, not overlapped with preceding GPU work.
- `gather_batch` runs on the launching thread: before `ar_handoff()` (the `ar_on()` branch, line ~224) or, in the `ple_early` branch (~245), followed by `*(volatile uint32_t*)(h_flag_ + 8) = 1`. Whether GPU layers 0..1 run during this depends on whether the graph launch happens before `run_begin` returns; this was not established by reading, and `ms_host` (accumulated around `gather_batch`) is the existing counter that would show it.
- With `--exp ple_dev=1` the device gather (`kernels/ple_dev.cu`) replaces the host gather; `ple_dev=2` runs both and compares (line 125).
- vLLM overlaps its gather on a side stream during the layer before the N-gram layer (vLLM blog). Whether ours already does is the open question; no nsys capture was taken, so the stall in ms/token and its share of decode, and the effect of DRAM bandwidth sharing, are unknown.

No async prefetch was implemented (the plan conditions it on a measured critical-path stall), no `ple_async` flag exists, no `basalt-lv03` flake attribute was built.

## Jobs, hashes

No gpuq job submitted. No engine built, no pack written. Baseline engine reference: `basalt-as06-f` (not rebuilt).

## Blockers

On esnixi, my ssh user (`celes`, uid 1000, groups include wheel but not `vllm`) cannot read `/var/lib/foxfire` (root:vllm 0750). `gpuq` needs `/var/lib/foxfire/gpuq` and fails with `mkdir: cannot create directory '/var/lib/foxfire': Permission denied` and `ls: cannot access '/var/lib/foxfire/gpuq/jobs'`. `sudo -n` requires a password. So I cannot submit or read any gpuq job, create `/var/lib/foxfire/packs-candidates/lv03-*`, or read the `a06-*` states. I did not try to work around it. Needed: add `celes` to group `vllm` (or a documented wrapper for gpuq), which is a NixOS config change I was told not to make.
