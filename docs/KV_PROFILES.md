# KV profiles (IGNITION strategy amendment)

Source of truth in code: `tools/quantize/kv_profiles.py`. Tests: `tests/quantize/test_kv_profiles.py`.
Evidence labels: **[T]** theoretical bound, **[S]** synthetic CPU result, **[D]** derived from source, **[M]** measured
on real weights/GPU. Nothing below is [M] yet.

## Profiles
| ID | Format | Scale rule | Role | State | B per head-row | B per position per attention layer (K+V, 2 heads) |
|---|---|---|---|---|---:|---:|
| KV-0 | BF16 | none | numerical oracle, never a memory target | implemented | 512 | 2048 |
| KV-1 | FP8 E4M3, no scale | none | numerical reference and fallback | implemented | 256 | 1024 |
| KV-2 | Qwen4-native NVFP4 | engine-defined (modelled as legacy amax/6) | candidate | **designed** | 144 | 576 |
| KV-3 | RATFIRE NVFP4 f6 adapted to Qwen4 | best of amax/6, amax/4 per 16-block by SSE | preferred candidate if it beats KV-2 | implemented (CPU writer) | 144 | 576 |
| KV-4 | per-layer KV-2/KV-3 mix | per layer | only if justified | designed | 144 | 576 |

KV-2 stays `designed` because its real layout (tensor-level scale, scale swizzle, padding) has not been derived from the
pinned engine. The 144 B figure is the idealised row, 128 B codes + 16 B E4M3 scales.

## What f6 is, from the RATFIRE source (inkling-2-mini-rtx-5090 @ d69eaae, read-only)
- Patch 0011 `kv4_scale_search` and `tools/nvfp4-accuracy/nvfp4_eval.py::search_blocks`. f6 means "Four Over Six".
- It is a **writer-side scale selection**, not a different packed format. Per block of 16 it evaluates scale code c0
  (E4M3 of amax/6, the legacy rule) and c4 (E4M3 of amax/4), keeps c0 unless c4 gives a strictly smaller block SSE,
  clamps codes to [1,126], floors the scale at 2^-9. Rows keep the same E2M1 codes and E4M3 scale bytes, so the reader
  is unchanged ("the d1 reader and every other reader are not touched").
- Consequence: KV-2 and KV-3 have identical bytes per token and identical reader kernels. The comparison between them is
  purely about writer quality and writer cost. There is no memory argument for KV-4.
- Inkling's KV rows have no tensor-level scale (scale = E4M3(amax/6) directly). That is not the weight format
  (weights use a per-tensor FP32 `weight_scale_2`), so weight and KV NVFP4 must not share code paths.

## What is reused and what is not ported
| Item | Decision |
|---|---|
| f6 candidate rule, c0 tie-break, code range, 2^-9 floor, E2M1 saturation | reused (mathematically head-dim independent). Cross-checked against RATFIRE's own NumPy reference: scale codes agree on >99.9% of 4,000 random blocks and values are identical wherever codes agree. |
| 80 B row (64 B codes + 8 B scales + 8 B pad) | not ported. Qwen4 head_dim is 256: 144 B row, no padding. |
| r128 key rotation | not ported as-is. Qwen4 rows are 256 channels, so rotation is a separate axis: r0, r16, r128 (per half), r256. |
| "keys carry no RoPE, so channel statistics are stationary" | does not hold. Qwen4 uses partial RoPE (factor 0.25, MRoPE). Whether rotation helps is a measurement, not an assumption. Rotating Q and K with the same orthonormal transform preserves q.k exactly (tested), so correctness does not depend on RoPE order, only fidelity does. |
| `BASALT_NVFP4_WRITER` env semantics, `BASALT_DSPARK_*` | not used. Drafter KV is a separate decision (MTP section below). |
| CUDA kernels (`kv_fp4.cuh`, `prep.cuh`, `attn.cu`, `attn_nvfp4_d.hpp`) | reuse candidates for IGNITION-03 only after adaptation to head_dim 256 and 2 KV heads. Their qualification is [M] on SM120 and has not been rerun for Qwen4. |

## Fixed while KV varies
Sparse indexer cache FP8 and GDN recurrent state FP32. `validate_kv_policy` rejects any other value for production use.
KV-0 is rejected as a production target.

> **Superseded in part (IGNITION, engine-derived).** The capacity figures below use idealised payload bytes and an FP8 pooled indexer. The pinned engine stores FP32 indexer keys (128 B per position and layer), keeps the MTP layer's K/V persistent, and allocates rope tables and per-session regions. Use `docs/KV_ALLOCATION_MODEL.md` for capacity; this file's [T] numbers are kept as the idealised bound only.

## Calculated capacity [T] (R4 weights 20.881 GiB, 32,607 MiB device, GDN state per slot 62.8 MiB, indexer FP8 pooled /4)
Positions that fit after weights, reserve and GDN state (excludes page metadata, fragmentation, MTP state, rollback
snapshots, prefill workspace; those are in the reserve):
| reserve | slots | KV-0 BF16 | KV-1 FP8 | KV-2/KV-3 NVFP4 |
|---|---:|---:|---:|---:|
| 2.5 GiB | 1 | 433,648 | 854,156 | 1,483,535 |
| 2.5 GiB | 6 | 417,816 | 822,971 | 1,429,371 |
| 3.5 GiB | 1 | 382,026 | 752,476 | 1,306,933 |
| 3.5 GiB | 6 | 366,194 | 721,291 | 1,252,769 |

The target pool is 1,081,296 positions. Only NVFP4-class KV reaches it at R4. Whole-pool attention-KV plus indexer bytes at
1,048,576 positions: KV-0 20.31 GiB, KV-1 10.31 GiB, KV-2/3 5.94 GiB.

## Context-length plan
| Context | KV-0 live on R4 | KV-1 live on R4 | KV-2/KV-3 live on R4 |
|---|---|---|---|
| 16K, 32K, 128K, 256K | fits | fits | fits |
| 512K | does not fit at either reserve | fits | fits |
| 1M | does not fit | does not fit | fits |
At lengths where the oracle does not fit, use capture-and-replay: capture Q/K/V of the attention layers from a run at a
length that fits, or from a layer-streaming CPU forward, and compute the oracle attention offline. A statement about
1M quality from KV-3 alone, with no oracle, is not an equivalence claim. Short-context results do not establish long-context
quality.

## Synthetic result [S] (`results/ignition_kv/synthetic_fidelity.json`)
Channel-outlier Gaussian keys, 5 seeds, 1,024 tokens. Output relative L2 against the BF16 oracle:
KV-1 0.075; KV-2 0.245 (r0); KV-3 0.222 (r0), 0.212 (r16). f6 lowers output error about 9% at r0 on this data. Rotation
differences are within seed spread (sd 0.007 to 0.049), so the rotation question is open. These numbers order the writers under
a stated model and say nothing about Qwen4 activations.

## Qualification matrix (all pending; commands in docs/SM120_EXPERIMENT_PROPOSAL.md)
Dimensions: packed representation (byte-level diff of KV-2 vs KV-3 rows from the same inputs), scaling convention, numerical
fidelity on captured Q/K/V, attention latency, indexer interaction (FP8 top-k agreement under each KV profile), MTP
acceptance, speculative rollback correctness, long-context retrieval at 16K to 1M.

Promotion rule: KV-3 becomes the production KV if, against KV-2 on paired prompts, retrieval and tool-call accuracy show no
material regression (margin and sample count set before the run) and decode latency is not worse. Otherwise KV-2 if it passes, else
KV-1 as fallback, which cannot meet the 1,081,296-position target with R4 weights.

## MTP and rollback
- Speculative verification writes draft positions into the KV before acceptance. Rollback must restore the exact bytes, including
  scale bytes, of any block that straddled the rollback point. f6 makes this more delicate than legacy because a block's scale can
  depend on all 16 channels of the row written; since rows are written whole, per-row writes do not couple positions. Verify, do not assume.
- The MTP layer has its own attention and indexer weights; its KV precision is a separate setting and defaults to the main-model
  profile under test. Drafter acceptance versus KV-0 is an acceptance-rate experiment [pending].
