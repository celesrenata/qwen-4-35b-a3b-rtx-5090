# Reference checkpoint identities: R0-HF, R0-Basalt, R0-Exact
Three names, never interchangeable. Evidence labels as in `docs/NATIVE_ARTIFACT_INSPECTION.md`: **[V]** recomputed here, **[S]** from pinned source.

| | R0-HF | R0-Basalt | R0-Exact |
|---|---|---|---|
| What | the original RadixArk checkpoint `RadixArk/Qwen4-35B-A3B-NVFP4@7d83fac3c8f038eebf69d6373e332853fb5001a7`, 11 safetensors shards | the existing native pack `qwen4-radixark-nvfp4-text.basalt`, SHA-256 `6dd4272abd94d718be6436c9ebd5400fd3cc23f45afe9d4b64b940a0303f45aa`, 44,442,523,556 B, produced by `third_party/basalt@53aa09a6` + patch 0001 | a future native representation that stores every tensor RadixArk stored without converting its precision, **where the engine can load it** |
| State | pinned; shards verified against the Hugging Face LFS SHA-256 [V] | exists, reproduced byte-identically three times [V], never loaded by the engine [U]. **Preserved: not modified, not renamed, not re-exported** (SHA-256 recomputed 2026-12-04) | does not exist |
| Claim allowed | it is RadixArk's checkpoint | it keeps RadixArk's routed-expert codes and scales; it converts the rest | none yet |
| Claim **not** allowed | | "byte-identical to RadixArk", "numerically equivalent to RadixArk", "RadixArk's weights unchanged" | |

## What the R0-Basalt converter does to each tensor class [V]
Source: `docs/NATIVE_ARTIFACT_INSPECTION.md` (section hashes, tensor table, independent decoders) and `third_party/basalt/tools/convert/checkpoint.py`.
| Tensor class | In R0-HF | In R0-Basalt | Precision transformation | Preserved bit-exact? |
|---|---|---|---|---|
| routed experts, 40 layers x 256 x 3 matrices (30,720) | NVFP4: E2M1 codes, UE4M3 block scales, `weight_scale_2` | NVFP4 planes, 64-value blocks with 4 UE4M3 scale bytes then 32 code bytes; three F32 tensor scales per expert | **layout only**: nibbles regrouped, scales moved inline; no value recomputed | **yes** (codes, scales, `weight_scale_2` compared on all 30,720 matrices) |
| QSA attention projections (40 tensors) | BF16 | Q6_K | requantized by the converter (least-squares 16-value group scales) | no |
| GDN projections (90 tensors) | BF16 | Q6_K | requantized | no |
| shared experts gate/up/down (120) | BF16 | Q6_K | requantized | no |
| router and shared-expert gate (80) | BF16 | BF16 | none | yes (copied) |
| token embedding, output head | BF16 | Q8_0 each (540,344,320 B) | requantized | no |
| per-layer-embedding n-gram table (128 shards, 160,003,584 rows) | FP8 E4M3 x one F32 scale (21/4096) | Q8_0 (21,760,487,424 B) | re-blocked and re-rounded: FP8 decode x scale -> Q8_0 | the Q8_0 bytes equal an independent FP8-decode-then-Q8_0 recomputation on 20,000 rows; it is **not** the FP8 values |
| PLE projections, indexer projections, hyper-connection matrices, norms, gates | BF16 / F32 | BF16 / F16 / F32 as stored | none | yes |
| hyper-connection matrices, int8 copy (`hc8`, 250 matrices) | (derived) | INT8 with FP16 scale per 32 values, **in addition to** the BF16 copies | derived quantization of the pack's own BF16 matrices | derived; matches the documented quantizer on all 250 |
| MTP dense: projections (`fc_*`, q/k/v/o, shared expert) | BF16 | Q8_0 | requantized | no |
| MTP dense: norms | BF16 | F32 with "+1" folded in | arithmetic fold | no |
| MTP dense: gates, hyper-connection matrices | BF16 | BF16 | none | yes |
| **MTP routed experts** (`mtp.layers.0.mlp.experts.*`, fused) | BF16 | **Q2_0**, one blob per expert (`mtp/experts`, 226,492,416 B) | **BF16 -> 2.25 bits per weight**, the largest precision loss in the pack | no |
| vision tower (333 tensors) | BF16 | absent (`--no-vision`) | removed | n/a |

## Consequences
- Any measured difference between the engine and a RadixArk reference (SGLang or vLLM) has these causes in R0-Basalt that are not the engine: Q6_K and Q8_0 for the dense tensors, Q8_0 for PLE, and the Q2_0 drafter.
- The drafter's Q2_0 experts lower acceptance only; verification by the target model keeps the committed tokens correct for the main model's weights.
- **R0-Exact** needs, per row above marked "no", a storage type the engine can read without converting the value: BF16 or FP8 dense tensors (the engine's tensor-core dense path lists Q4_K, Q5_K, Q6_K, IQ4_XS, IQ3_S, Q3_K, Q2_0 and Q8_0 [S: `kernels/dense_tc.cu:1121`]; whether a BF16 projection is accepted there is [U]), an FP8-with-scale PLE table, and a BF16 or NVFP4 MTP expert blob (the MTP loader accepts only Q2_0 blobs today, `decode/mtp/load.cpp:102`). Which of these the engine loads at an acceptable speed is **[U]** and is not part of FIRST LIGHT.
- Names to use in results: "R0-Basalt", the SHA-256 prefix `6dd4272a`, and, for experts only, "RadixArk routed-expert codes preserved".
