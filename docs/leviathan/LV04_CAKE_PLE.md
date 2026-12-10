# LV-04: FlashInfer CAKE vs our QSA attention, and PLE lookup overlap

Status: **complete for the CAKE and PLE-overlap questions; ple_async not implemented (closed, see below).** Access was resolved by using `ssh root@192.168.133.3` (gpuq at `/var/lib/foxfire/gpuq/bin/gpuq`). Date: 2026-12-10.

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

**Decision: replace nothing.** No evidence of a real decode, long-context attention or verifier time improvement exists, and the preconditions for a fair comparison (unrotated cache from the same weights) are a change of numerics we have not been asked to make. ### Standalone CAKE run (gpuq `20261210-045205-lv04-cake2`, state **succeeded**, verdict `pass`)

First attempt `20261210-011857-lv04-cake` was **unsuccessful** (harness environment defect: the JIT found no `cuda_runtime.h`/`-lcudart`; fixed with `tools/leviathan/cakeenv.sh`, modules prebuilt once off-queue, resubmitted). Harness `tools/leviathan/lv04_cake_probe.py` in a venv with FlashInfer 0.7.7 built from the tag (`/var/lib/foxfire/leviathan/venv`). RTX 5090, capability (12, 0), 16q/2kv/256, selection 512 blocks x 4 + 3 tail tokens (2051), contexts 32,768 and 262,144, rows 1,2,4,8, `backend="cake"`. **Inputs are synthetic Gaussian, not captured from the engine**: the engine has no q/K/V dump and adding one would need an engine patch; the contract mismatches above are structural and do not depend on data values. Raw: `docs/leviathan/lv04_data/cake_{32768,262144}.json`.

| quantity (rows 1..8, both contexts) | result |
|---|---|
| CAKE runs on SM120, GQA 16/2/256, NVFP4 | yes, no error |
| CAKE vs FP32 attention over the dequantized cache bytes (kernel error alone) | max abs 3.5e-4 to 7.4e-4 (0.4-0.7% of max output), mean abs 3.4e-5 to 3.5e-5 |
| CAKE vs exact FP32 attention on the original BF16 K/V | max abs 0.013-0.019, mean abs 1.9e-3 (NVFP4 quantization noise) |
| attention over K/V quantized the way our pool does (per-16 E4M3 scale, no global scale) vs exact | max abs 0.013-0.023, mean abs 1.9e-3 to 2.0e-3 (same noise level) |
| CAKE (its quantizer) vs our-style quantization | max abs 0.014-0.019, mean abs 1.6e-3 to 2.2e-3 (two different quantizers; not a kernel error) |
| gate applied to a Hadamard-rotated output vs un-rotate-then-gate | max abs 0.125-0.174, mean abs 0.020, max rel of max 1.2-1.65: **wrong by O(1)**; CAKE cannot serve our rotated pools without a separate un-rotation before the gate |
| time per call (eager, 100 back-to-back calls, min of 3) | 37.1-38.6 us, independent of rows 1..8 and of context |

Time comparison. Ten QSA layers at 37-38 us eager is 370-385 us per token of attention-only wall time with launch overhead included. The whole attention group (QSA, merge, scores, top-k) in our engine is 304 us of kernel time per token and 58 us exclusive (ASCEND-02 table, R0M-KV), out of 2,980 us busy per token. A faster QSA kernel could therefore save at most about 2% of a token even if it were free. CAKE's measured eager time does not beat our attention group, graph-replay time was not measured, and replacing it would also change numerics. **Closed: CAKE is supported at the kernel level on SM120 and numerically sound, but is not the exact Qwen4 operation we run, and not an improvement. Nothing replaced.**

## PLE overlap

Engine `basalt-lv03` (flake attribute in `.worktrees/lv03`, commit `7445618`): arm F plus an opt-in probe (Basalt branch `lv03` commit `bcd1459f6fee62ceb2c01bd313bb6d2a2879001e`, patch `patches/leviathan/lv03/0001-qwen4exp-LV-04-opt-in-PLE-overlap-probe-exp-ple_trac.patch`). Store path `/nix/store/i3pb1ixza0rvc5c2ladsvkhlcf96wpyw-basalt-qwen4-lv03-0.7.2`, `bin/basalt` sha256 `88070ba94715e37cd336733af68cbf94bc01fb3f5860b7b3813667c77537a14e` (built on gremlin-4, shipped to esnixi by nix-store export/import). Probe flags, both default off: `--exp ple_trace=1` prints host PLE counters at exit; `--exp ple_skip=1` skips the host PLE work (invalid outputs, native only: an upper bound for a perfect prefetch). `--exp ple_dev=1` was not used: this pack's PLE table is IQ4_NL in RAM with no device gather, so it is the control's code path (AS-02 found the same).

Job `20261210-014906-lv04-ple`, state **succeeded** (verdict `pass`), arm F (Fbal env), `tools/leviathan/jobs/job_lv04_ple.sh`, `spec_probe2.py`, kinds text and code, 8 requests per cell, raw `docs/leviathan/lv04_data/`. Flag-off equivalence: fixed-prompt greedy hashes of ctl1, ctl2, trace1 and trace-ram are identical in spec0 and dflash8 (text `fe927bb4`, code `b1c2c209`); skip1 differs (`500c02ea`, `5fdc1d65`), so the grader can fail.

Host PLE time per window (engine's own `ple_trace:` lines, `ple_trace_lines.txt`; "lead" = graph launch to gather start):

| config | mode | windows | prefetch us/window | gather us (mean) | gather max us | lead us |
|---|---|---|---|---|---|---|
| direct (default) | spec0 | 5,729 | 3.5 | 97.6 | 2,562 | 6.1 |
| direct | dflash8 | 1,816 | 9.5 | 213.4 | 3,840 | 10.5 |
| `--ple-io ram` | spec0 | 5,729 | 0.2 | 6.5 | 125 | 6.1 |
| `--ple-io ram` | dflash8 | 1,857 | 0.6 | 24.8 | 152 | 12.3 |
| direct + 4-thread STREAM | spec0 | 5,728 | 13.4 | 157.8 | 2,859 | 33.2 |
| direct + 4-thread STREAM | dflash8 | 1,840 | 36.4 | 386.9 | 3,948 | 43.0 |

All gathers already start 6-43 us after the graph launch (none serial). Aggregate tok/s (min..max of the two runs, same engine):

| cell | ctl (ctl1, ctl2) | skip (skip1, skip2) | ram (trace-ram) | skip vs ctl |
|---|---|---|---|---|
| spec0 text c1 | 262.9, 265.2 | 266.8, 269.0 | 268.8 | +1.5% |
| spec0 code c1 | 267.4, 267.7 | 269.6, 271.3 | 270.3 | +0.9% |
| spec0 text c6 | 506.4, 507.9 | 538.3, 530.6 | 524.0 | +5.5% |
| spec0 code c6 | 526.9, 532.1 | 545.6, 545.9 | 543.4 | +3.2% |
| dflash8 text c1 | 368.3, 373.0 | not valid | 374.1 | ram +1.0% |
| dflash8 code c1 | 495.6, 510.2 | not valid | 508.9 | ram +1.2% |
| dflash8 text c6 | 620.9, 614.6 | not valid | 609.6 | ram -1.3% (noise) |
| dflash8 code c6 | 791.5, 804.2 | not valid | 795.8 | ram -0.2% |

Run-to-run spread of the control is 0.3-2%. Under STREAM (measured 27.8 GB/s alone, 4 threads) every cell slows (spec0 text c1 238.8 vs 264; dflash8 text c1 320.6 vs 370); skip still gains +2.5% (c1) and +8.8% (c6) over the stream control, so the PLE gather is a larger share when DRAM bandwidth is shared.

Reading. The PLE wait is real but small. Native batch serving (c6) loses 3-6% to the host gather, native c1 about 1%. For the deployed DFlash2 mode the gather averages 213 us against about 9.3 ms per window (370 tok/s / 3.43 tokens per window), a bound of 2.3% (4.2% under STREAM), and `--ple-io ram` measured +1.0-1.2% at c1 and nothing at c6. The existing `--ple-io ram` already removes about 60% of the native gap, at the cost of holding the table in RAM (competes with LV-01's host tier).

**ple_async: not implemented, closed negative.** The plan required a stall above noise on the deployed path. For DFlash2 the whole exposed cost is at most about 1-2%, inside the 0.3-2% run-to-run spread, and an async prefetch cannot recover more than that bound because the rows depend on tokens the previous window only just committed and the gather already starts 10 us after the launch. A native-batch-only gain of 3-6% remains possible and is available now with `--ple-io ram` where host RAM permits. No `ple_async` flag, no greedy-identity run for it.

## Jobs, hashes

| job | state | read verdict |
|---|---|---|
| `20261210-011857-lv04-cake` | unsuccessful | harness environment defect (no CUDA headers/libs for the JIT), fixed and resubmitted |
| `20261210-045205-lv04-cake2` | succeeded | `pass` |
| `20261210-014906-lv04-ple` | succeeded | `pass` |

A first `lv04-ple` job (`20261210-011526-lv04-ple`, old script using `ple_dev`, never run) was removed from the queue by me before it started. Engine: `basalt-lv03` as above; baseline engine `basalt-as06-f` `/nix/store/7yi0zzqvnbqyqcbnhn8z6hsjzn885gpq-basalt-qwen4-as06-f-0.7.2` sha `dcf154e8...3c3086`. Pack: `/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt` sha `713ac2fb...f646c`, unmodified. FlashInfer tag v0.7.7 `7ac8e6a88583dbb9ca027ba25e1787a8305cfd08`.
