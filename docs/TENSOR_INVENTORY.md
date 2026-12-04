# Tensor inventory

All numbers in the generated section are **[V]/[C]**: computed from the safetensors headers of the three pinned revisions (`pins/PINS.md`) by `tools/recon/gen_inventory_md.py`. Headers were fetched by HTTP range request; no weight bytes were downloaded for this table. GiB = 2^30 bytes. Regenerate with `tools/recon/refresh.sh`.

Category rules (`tools/recon/inventory.py`): `routed_experts` = `*.mlp.experts.*` in the main stack; `shared_experts` = `*.mlp.shared_expert*` including its scalar gate; `qsa_attention` = `self_attn.*` excluding the indexer; `qsa_indexer` = `self_attn.indexer.*`; `gdn` = `linear_attn.*`; `ple.ngram_table` = the 128 shard tensors plus their scale; `ple.projections_conv_norm` = the PLE module's non-table tensors and I64 hash constants; `mtp.*` = every `mtp.` tensor; `vision` = `model.visual.*`. Quantization scales are counted in the tensor group they belong to.

## Bytes by component (GiB, from safetensors headers; includes quantization scales and scalars stored as separate tensors)

| component | tensors (base / radix / lil) | base BF16 | RadixArk | local-inference-lab |
|---|---|---:|---:|---:|
| routed_experts | 80/122880/122880 | 60.0000 | 16.8752 | 16.8752 |
| ple.ngram_table | 128/129/129 | 38.1478 | 19.0739 | 19.0739 |
| gdn | 270/270/360 | 1.8842 | 1.8842 | 0.9760 |
| mtp.routed_experts | 2/2/2 | 1.5000 | 1.5000 | 1.5000 |
| token_embedding | 1/1/1 | 0.9473 | 0.9473 | 0.9473 |
| output_head | 1/1/1 | 0.9473 | 0.9473 | 0.9473 |
| vision | 333/333/333 | 0.8318 | 0.8318 | 0.8318 |
| hyper_connections | 323/323/323 | 0.6389 | 0.6389 | 0.6389 |
| qsa_attention | 60/60/120 | 0.5078 | 0.5078 | 0.2619 |
| shared_experts | 160/160/160 | 0.2345 | 0.2345 | 0.2345 |
| mtp.other | 29/29/29 | 0.0993 | 0.0993 | 0.0993 |
| ple.projections_conv_norm | 9/9/9 | 0.0392 | 0.0392 | 0.0392 |
| router | 40/40/40 | 0.0391 | 0.0391 | 0.0391 |
| qsa_indexer | 30/30/30 | 0.0244 | 0.0244 | 0.0244 |
| **total** | 1466/124267/124417 | 105.842 | 43.643 | 42.489 |

## Dtype composition per pack (GiB)

- Qwen/Qwen4-35B-A3B: BF16 105.8416, I64 0.0000
- RadixArk NVFP4: F8_E4M3 20.9489, U8 15.0000, BF16 7.6937, F32 0.0002, I64 0.0000
- local-inference-lab NVFP4: F8_E4M3 22.1403, U8 15.0372, BF16 5.3109, F32 0.0002, I64 0.0000

## Routed-expert packing (RadixArk and local-inference-lab, identical)

| tensor suffix | count | example dtype/shape | GiB |
|---|---:|---|---:|
| input_scale | 30720 | F32 [] | 0.0001 |
| weight | 30720 | U8 [512, 1024] | 15.0000 |
| weight_scale | 30720 | F8_E4M3 [512, 128] | 1.8750 |
| weight_scale_2 | 30720 | F32 [] | 0.0001 |

Block-scale overhead = 0.1250 of packed FP4 bytes (FP8 E4M3 per 16 values; [C]). Per-tensor scalars (weight_scale_2, input_scale) are F32.

## Layer-structure facts derived from names

- layers with `self_attn` (QSA): [3, 7, 11, 15, 19, 23, 27, 31, 35, 39]
- layers with `linear_attn` (GDN): count 30
- layers with `ple`: [1]

## Reading the tables

1. **Resident text weights, GPU** [C]: routed + shared experts + router + HC + QSA + indexer + GDN + token embedding + `lm_head` + PLE projections. RadixArk **22.138 GiB**, local-inference-lab **20.984 GiB**. Neither includes MTP (+1.599 GiB, BF16 in both packs), vision (0.832), or the PLE table (19.074, host-resident by design).
2. **The routed experts are 76% of resident bytes** in RadixArk (16.875 of 22.138). Attention-side BF16 tensors (GDN 1.884 + QSA 0.508 + embedding 0.947 + head 0.947 + HC 0.639) total 4.93 GiB and are untouched by RadixArk. local-inference-lab converts GDN and QSA projections to MXFP8 and saves 1.154 GiB.
3. **Embedding and head are each 0.947 GiB BF16** (248,320 × 2048). An FP8 head would save about 0.47 GiB; an NVFP4 head about 0.68 GiB [C]. Neither is applied (OPTIMIZATION_BACKLOG #4).
4. **Block-scale overhead** of the NVFP4 experts is 12.5% of the packed FP4 bytes (1.875 GiB of E4M3 scales on 15.0 GiB of codes) [C]. Per-expert F32 `weight_scale_2` and `input_scale` are 30,720 tensors each, negligible in bytes, large in count: 122,880 expert tensors per pack. The loader must handle this tensor count (the BF16 checkpoint has 80 fused expert tensors).
5. **Layout in the packs is per-expert, not fused**: `gate_proj`/`up_proj`/`down_proj` separately per expert [V], with `weight` U8 `[512, 1024]` (= 512 × 2048 FP4 packed two per byte) for gate/up. `down_proj` is `[2048, 256]` bytes with `[2048, 32]` E4M3 scales [V]. Basalt's `gate_up` fusion happens at pack time.
6. **PLE table** is FP8 E4M3 in both packs with one scalar scale: RadixArk **F32**, local-inference-lab **BF16** (checked by dtype in the header). The BF16 reference stores it as BF16 and 38.15 GiB. [V]
7. **Packed layout overhead in Basalt's own pack** is not derivable from checkpoint metadata. [U] It is measured by converting (`work/` conversion run; see EXECUTION_LEDGER) and reading the pack's section table.

## PLE module tensors on layer 1 [V]
`ple.key_proj` 8192×2048, `ple.value_proj` 2048×2048, `ple.norm_query` 8192, `ple.norm_key` 8192, `ple.norm_conv` 8192, `ple.conv1d` 8192×1×4, and under `ple.ple_embedding`: `layer_multipliers` I64[3], `ngram_heads_offsets` I64[16], `ngram_heads_vocab_sizes` I64[16] and the 128 `ngram_embedding.shard_N.weight` tables (1,250,028 × 128 each). The I64 constants read from the BF16 checkpoint (`recon/raw/ple_consts.json`) equal what Basalt's converter derives from the config (verified).

## MTP tensors [V]
Both NVFP4 packs keep all 31 MTP tensors at BF16: 256 routed experts (1.5 GiB as two fused tensors in the BF16 checkpoint and in both packs), shared expert, router, QSA block with indexer, `fc_embedding`/`fc_hidden`, HC mixers and norms. Quantizing the MTP experts to NVFP4 would reduce 1.5 GiB to about 0.42 GiB [C]; this changes draft acceptance and is an experiment, not a default.

## Measured: what Basalt's converter makes of RadixArk (first CPU-only conversion) [M]

Command: `convert.py --checkpoint work/models/radixark-nvfp4 --no-vision --workers 8` from the pinned tree plus PR #1257, on `stabulous` (CPU only). Result: 14 sections, **41.373 GiB**, 64 s, peak RSS 3.0 GiB (`logs/convert-radix-text.log`). Full tables: `recon/pack_inventory_radix_text.md`. Source shards were verified against Hugging Face's SHA-256 digests first (14 of 14 match).

**The converter does not carry the checkpoint's BF16 dense tensors through. By default it requantizes them**, which the mission asked us not to do prematurely. What it does, by the pack's own metadata:

| Tensor group | Checkpoint | Pack | Effect |
|---|---|---|---|
| Routed experts | NVFP4 codes + E4M3 scales + F32 `weight_scale_2` | codes and scales **unchanged**, nibbles regrouped into 64-value blocks; per-expert F32 tail `{s_gate, s_up, s_down}` | bit-exact weights (16.875 GiB, identical to the header sum). **`input_scale` is recorded as unused** |
| GDN projections (`attn_qkv`, `attn_gate`, `ssm_out`) | BF16 1.884 GiB | **Q6_K** 0.769 GiB (least-squares per 16 values; Q8_0 where rows are not whole 256-blocks) | requantized |
| QSA projections | BF16 0.508 GiB | **Q6_K** 0.208 GiB | requantized |
| Shared experts | BF16 0.234 GiB | **Q6_K** 0.096 GiB | requantized |
| Token embedding / `lm_head` | BF16 0.947 GiB each | **Q8_0** 0.503 GiB each | requantized |
| PLE n-gram table | FP8 E4M3 + F32 scale, 19.074 GiB | **Q8_0** 20.266 GiB ("the FP8 source is re-rounded") | re-rounded, larger |
| Hyper-connections | BF16 0.639 GiB | BF16 0.640 GiB **plus an INT8 copy, `hc8`, 0.351 GiB** (per-32 FP16 scales) that decode reads | an 8-bit approximation on the decode path |
| Router, indexer, PLE key/value | BF16 | BF16 | unchanged |
| MTP experts (256) | BF16 1.5 GiB | **Q2_0** 0.211 GiB (2.25 bits per weight) | drafter only; the target model's output is unaffected, acceptance is |
| MTP dense | BF16 0.099 GiB | 0.064 GiB (some Q8_0) | drafter only |

Consequences:
1. **GPU-resident text weights of this pack: 20.060 GiB** (tensors 2.834, of which 0.640 BF16 hyper-connections, + experts 16.875 + hc8 0.351) [C from section sizes]. MTP adds 0.275 GiB. That is below the 21 GiB objective, **but it is reached by requantization that has no quality evidence yet.** Whether the engine keeps both the BF16 hyper-connection matrices and `hc8` resident is [U]; if only `hc8`, the figure falls to about 19.4 GiB.
2. The converter exposes no option here to keep the BF16 attention tensors (`--dense-q8-0` selects Q8_0 instead of Q6_K for the `--sections-from` path; applicability to a bare Qwen4 checkpoint is [U]). A BF16-dense pack needs a converter change or a patch.
3. The checkpoint's calibrated static activation scales (`input_scale`) are discarded. Expert activations are therefore quantized by the engine's own rule, not the calibration's. Whether that matches ModelOpt's W4A4 numerics is [U] and is exactly what Gate Q3/Q4 must measure.
4. Gates Q5 (quantization ablation) now covers a **default** configuration, not only optional ablations: Q6_K attention, Q8_0 head and embedding, Q8_0 PLE, INT8 hyper-connections, and the unused input scale must each be compared with the BF16 reference before the pack is called qualified.

<!-- BEGIN GENERATED: tensor-records -->

## TensorRecord fields per pack (generated)

Generated by `tools/recon/gen_inventory_md.py --update-doc` from the same headers as the tables above, using `tools/checkpoint-inspect/inspect.py` (`TensorRecord`) and `anomalies.py`. Regenerate with `tools/recon/refresh.sh`. Do not edit between the markers. Labels: V verified, C computed, M measured, U unverified.

### Totals

| pack | Disk_Bytes [C] | GPU_Resident_Bytes [C] | host-resident [C] | unused at runtime [C] | temp: load mmap [C] | temp: conversion peak [C] |
|---|---:|---:|---:|---:|---:|---:|
| Qwen/Qwen4-35B-A3B | 113646523896 (105.842 GiB) | 71792463896 (66.862 GiB) | 38.148 GiB | 0.832 GiB | 1.000 GiB | 3.000 GiB |
| RadixArk NVFP4 | 46861194748 (43.643 GiB) | 25487470616 (23.737 GiB) | 19.074 GiB | 0.832 GiB | 1.000 GiB | 3.000 GiB |
| local-inference-lab NVFP4 | 45621909066 (42.489 GiB) | 24248184936 (22.583 GiB) | 19.074 GiB | 0.832 GiB | 1.000 GiB | 3.000 GiB |

Residency rules: vision and `input_scale` tensors are `unused`, the PLE n-gram table is `host`, everything else is `gpu`. Header data has no shard offsets here, so storage bytes are computed from dtype and shape (label C); the full-shard temp estimate needs shard headers and is omitted.

### Qwen/Qwen4-35B-A3B: fields by group

| group | tensors | quant format [C] | block size [C] | weight_scale / weight_scale_2 / input_scale tensors [C] | source_tensor mapped [C] | tied [C] | residency [C] | engine format [U] | sensitivity [U] |
|---|---:|---|---|---|---:|---:|---|---|---|
| routed_experts | 80 | - | - | 0 / 0 / 0 | 80 | 0 | gpu | bf16 | assumed |
| ple.ngram_table | 128 | - | - | 0 / 0 / 0 | 128 | 0 | host | bf16 | assumed |
| gdn | 270 | - | - | 0 / 0 / 0 | 270 | 0 | gpu | bf16 | assumed |
| mtp.routed_experts | 2 | - | - | 0 / 0 / 0 | 2 | 0 | gpu | bf16 | assumed |
| output_head | 1 | - | - | 0 / 0 / 0 | 1 | 0 | gpu | bf16 | assumed |
| token_embedding | 1 | - | - | 0 / 0 / 0 | 1 | 0 | gpu | bf16 | assumed |
| vision | 333 | - | - | 0 / 0 / 0 | 333 | 0 | unused | bf16 | assumed |
| hyper_connections | 323 | - | - | 0 / 0 / 0 | 323 | 0 | gpu | bf16 | assumed |
| qsa_attention | 60 | - | - | 0 / 0 / 0 | 60 | 0 | gpu | bf16 | assumed |
| shared_experts | 160 | - | - | 0 / 0 / 0 | 160 | 0 | gpu | bf16 | assumed |
| mtp.other | 29 | - | - | 0 / 0 / 0 | 29 | 0 | gpu | bf16 | assumed |
| ple.projections_conv_norm | 9 | - | - | 0 / 0 / 0 | 9 | 0 | gpu | bf16, i64 | assumed |
| router | 40 | - | - | 0 / 0 / 0 | 40 | 0 | gpu | bf16 | assumed |
| qsa_indexer | 30 | - | - | 0 / 0 / 0 | 30 | 0 | gpu | bf16 | assumed |

### RadixArk NVFP4: fields by group

| group | tensors | quant format [C] | block size [C] | weight_scale / weight_scale_2 / input_scale tensors [C] | source_tensor mapped [C] | tied [C] | residency [C] | engine format [U] | sensitivity [U] |
|---|---:|---|---|---|---:|---:|---|---|---|
| ple.ngram_table | 129 | - | - | 0 / 0 / 0 | 128 | 0 | host | f32, f8_e4m3 | assumed |
| routed_experts | 122880 | -, nvfp4 | -, 16 | 30720 / 30720 / 30720 | 0 | 0 | gpu, unused | f32, f8_e4m3, nvfp4 | assumed |
| gdn | 270 | - | - | 0 / 0 / 0 | 270 | 0 | gpu | bf16 | assumed |
| mtp.routed_experts | 2 | - | - | 0 / 0 / 0 | 2 | 0 | gpu | bf16 | assumed |
| output_head | 1 | - | - | 0 / 0 / 0 | 1 | 0 | gpu | bf16 | assumed |
| token_embedding | 1 | - | - | 0 / 0 / 0 | 1 | 0 | gpu | bf16 | assumed |
| vision | 333 | - | - | 0 / 0 / 0 | 333 | 0 | unused | bf16 | assumed |
| hyper_connections | 323 | - | - | 0 / 0 / 0 | 323 | 0 | gpu | bf16 | assumed |
| qsa_attention | 60 | - | - | 0 / 0 / 0 | 60 | 0 | gpu | bf16 | assumed |
| shared_experts | 160 | - | - | 0 / 0 / 0 | 160 | 0 | gpu | bf16 | assumed |
| mtp.other | 29 | - | - | 0 / 0 / 0 | 29 | 0 | gpu | bf16 | assumed |
| ple.projections_conv_norm | 9 | - | - | 0 / 0 / 0 | 9 | 0 | gpu | bf16, i64 | assumed |
| router | 40 | - | - | 0 / 0 / 0 | 40 | 0 | gpu | bf16 | assumed |
| qsa_indexer | 30 | - | - | 0 / 0 / 0 | 30 | 0 | gpu | bf16 | assumed |

### local-inference-lab NVFP4: fields by group

| group | tensors | quant format [C] | block size [C] | weight_scale / weight_scale_2 / input_scale tensors [C] | source_tensor mapped [C] | tied [C] | residency [C] | engine format [U] | sensitivity [U] |
|---|---:|---|---|---|---:|---:|---|---|---|
| ple.ngram_table | 129 | - | - | 0 / 0 / 0 | 128 | 0 | host | bf16, f8_e4m3 | assumed |
| routed_experts | 122880 | -, nvfp4 | -, 16 | 30720 / 30720 / 30720 | 0 | 0 | gpu, unused | f32, f8_e4m3, nvfp4 | assumed |
| mtp.routed_experts | 2 | - | - | 0 / 0 / 0 | 2 | 0 | gpu | bf16 | assumed |
| gdn | 360 | -, fp8_e4m3 | - | 90 / 0 / 0 | 360 | 0 | gpu | bf16, fp8_e4m3, u8 | assumed |
| output_head | 1 | - | - | 0 / 0 / 0 | 1 | 0 | gpu | bf16 | assumed |
| token_embedding | 1 | - | - | 0 / 0 / 0 | 1 | 0 | gpu | bf16 | assumed |
| vision | 333 | - | - | 0 / 0 / 0 | 333 | 0 | unused | bf16 | assumed |
| hyper_connections | 323 | - | - | 0 / 0 / 0 | 323 | 0 | gpu | bf16 | assumed |
| qsa_attention | 120 | -, fp8_e4m3 | - | 40 / 0 / 0 | 100 | 0 | gpu | bf16, f32, fp8_e4m3, u8 | assumed |
| shared_experts | 160 | - | - | 0 / 0 / 0 | 160 | 0 | gpu | bf16 | assumed |
| mtp.other | 29 | - | - | 0 / 0 / 0 | 29 | 0 | gpu | bf16 | assumed |
| ple.projections_conv_norm | 9 | - | - | 0 / 0 / 0 | 9 | 0 | gpu | bf16, i64 | assumed |
| router | 40 | - | - | 0 / 0 / 0 | 40 | 0 | gpu | bf16 | assumed |
| qsa_indexer | 30 | - | - | 0 / 0 / 0 | 30 | 0 | gpu | bf16 | assumed |

`engine_format` and `engine_supported` are placeholders until Basalt support is checked (label U). `sensitivity` is `assumed` everywhere: no sensitivity measurement exists yet. Routed experts have no `source_tensor` because the BF16 base stores them fused (80 tensors) and the packs store them per expert.

### Anomaly flags against the BF16 base [C]

Detectors: `silent_expansion` (candidate wider than source, no documented reason), `duplicate_packed_weight` (extra copy of one weight in another encoding), `re_encoding` (encoding differs from source; byte_delta = candidate minus source). They run on checkpoint headers only. The Q6_K, Q8_0 and `hc8` findings in the measured section below come from Basalt's converted pack, not from these checkpoints.

**RadixArk NVFP4**: 128 flags

| kind | group | count | byte_delta sum | example tensor |
|---|---|---:|---:|---|
| re_encoding | ple.ngram_table | 128 | -20480458752 | `model.language_model.layers.1.ple.ple_embedding.ngram_embedding.shard_0.weight` |

**local-inference-lab NVFP4**: 258 flags

| kind | group | count | byte_delta sum | example tensor |
|---|---|---:|---:|---|
| re_encoding | gdn | 90 | -1006632960 | `model.language_model.layers.0.linear_attn.in_proj_qkv.weight` |
| re_encoding | ple.ngram_table | 128 | -20480458752 | `model.language_model.layers.1.ple.ple_embedding.ngram_embedding.shard_0.weight` |
| re_encoding | qsa_attention | 40 | -272629760 | `model.language_model.layers.11.self_attn.k_proj.weight` |

<!-- END GENERATED: tensor-records -->
