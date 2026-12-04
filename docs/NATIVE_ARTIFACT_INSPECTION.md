# Native artifact inspection: `work/packs/qwen4-radixark-nvfp4-text.basalt`
Tool: `tools/recon/inspect_pack.py` (reads the pack with the pinned Basalt `ModelFile`), tables rendered by `tools/recon/gen_inspection_md.py` from `results/ignition_pack/inspection.json`. Nothing was deleted, overwritten or modified. Evidence labels: **[V]** verified by recomputation here, **[S]** read from pinned source, **[U]** unverified (needs a GPU or is unrecoverable).

## Verdict
The artifact is **verified by reproduction**, not by its own record. Its converter invocation was not logged, so provenance is established by rebuilding it from known inputs: the same file (SHA-256 `6dd4272a…`) came out byte for byte three times, from three runs (two manual, one through the new export adapter). It is a valid, complete text-only R0 pack. It has not been loaded by the engine.

## Identity [V]
| Field | Value |
|---|---|
| Filename | `qwen4-radixark-nvfp4-text.basalt` (and an adapter-built twin `work/packs/r0/qwen4-radixark-nvfp4-text.r0.basalt`, identical content) |
| Size | 44,442,523,556 bytes (41.390 GiB). The section sizes sum to 41.373 GiB; the file is larger by the alignment gaps |
| SHA-256 | `6dd4272abd94d718be6436c9ebd5400fd3cc23f45afe9d4b64b940a0303f45aa` |
| mtime | 2026-12-03 20:19 |
| Format | magic `BASALTMF`, version 2, 14 sections, header `file_bytes` equals the file size |
| Name in `meta` | `qwen4-35b-a3b-radixark-nvfp4` |

## Provenance [V]
- **Source checkpoint.** `RadixArk/Qwen4-35B-A3B-NVFP4@7d83fac3…`. All 11 shards were hashed locally and equal the Hugging Face LFS SHA-256 of that revision (`pins/manifests/radixark.manifest`, `tools/quantize/lockfiles.py verify --hash`). `config.json` SHA-256 equals the pack's `meta.checkpoint.config_sha256`; shard sizes equal `meta.sources`.
- **Converter.** `third_party/basalt` at `53aa09a6` plus `patches/basalt/0001-convert-read-an-F32-PLE-scale-PR1257.patch` (SHA-256 `182a23ce…`), which equals the working tree `third_party/basalt-patched`. The pack's own `meta.conversions` says "per-tensor F32 scale", which only the patched converter writes. The unpatched converter stops on this checkpoint with `the PLE scale is not one BF16 value`.
- **Invocation, as reproduced.** `python3 tools/convert/convert.py --checkpoint work/models/radixark-nvfp4 --out PACK --name qwen4-35b-a3b-radixark-nvfp4 --no-vision --workers 16`. Without `--no-vision` the converter also writes `vision/mmproj` (902,821,632 B) and `vision/text_vocab`, giving a 45.36 GB file with every other section identical. The original command line is **not recoverable** (`logs/convert-radix-text.log` holds timings only); `--workers` does not change the output.
- **Reproduction.** Run 1 (with vision) matched the pack on 13 of the 14 shared sections; only `meta` differed, by its vision record. Run 2 and the adapter run reproduced the whole file. Converter wall time 53 to 65 s, peak RSS 3.4 GB, on this Mac.

## Sections [V]
Every section's stored SHA-256 was recomputed from its bytes; all match. Section offsets are 2 MiB aligned and do not overlap.

Pack `qwen4-radixark-nvfp4-text.basalt`, 44,442,523,556 bytes (41.390 GiB). Header: magic `BASALTMF`, version 2, 14 sections.

| section | offset | bytes | GiB | SHA-256 (header) | recomputed |
|---|---:|---:|---:|---|---|
| tokenizer/merges.txt | 2,097,152 | 3,353,258 | 0.0031 | `4ba698529766c7a2…` | True |
| tokenizer/token_type.json | 6,291,456 | 744,960 | 0.0007 | `4b6efcb161206684…` | True |
| tokenizer/tokenizer.json | 8,388,608 | 530 | 0.0000 | `1da5d46ce2821745…` | True |
| tokenizer/vocab.json | 10,485,760 | 5,737,005 | 0.0053 | `4ba64f0332abcfb0…` | True |
| dense | 16,777,216 | 809,652,736 | 0.7540 | `6210f922c295ca91…` | True |
| dense.index | 828,375,040 | 77,035 | 0.0001 | `26c24db40a09769e…` | True |
| experts | 830,472,192 | 18,119,557,120 | 16.8752 | `36bf0e63e417e572…` | True |
| experts.layout | 18,951,962,624 | 1,257 | 0.0000 | `af5cefc911f8d12f…` | True |
| gguf | 18,954,059,776 | 24,803,921,920 | 23.1005 | `2dc7b790446380c7…` | True |
| mtp/dense | 43,759,173,632 | 69,106,688 | 0.0644 | `8df884ef39ea5f50…` | True |
| mtp/dense.index | 43,828,379,648 | 1,831 | 0.0000 | `db53b6db9698cf1e…` | True |
| mtp/experts | 43,830,476,800 | 226,492,416 | 0.2109 | `8ab77a1808f11639…` | True |
| hc8 | 44,056,969,216 | 377,236,736 | 0.3513 | `1f8ea29e85ec5249…` | True |
| meta | 44,434,456,576 | 8,066,980 | 0.0075 | `67796fe265c565e6…` | True |

| check | status |
|---|---|
| container | passed |
| source_files_match_meta | passed |
| duplicate_tensor_representations | passed |
| hc8_matches_own_bf16 | passed |
| mtp_complete | passed |
| ple_mapping | passed |
| ple_rows_independent_recompute | passed |
| routed_experts_preserved_bit_exact | passed |

| category | storage type | tensors | bytes | GiB |
|---|---|---:|---:|---:|
| ple.ngram_table | Q8_0 | 1 | 21,760,487,424 | 20.2660 |
| gdn | Q6_K | 90 | 825,753,600 | 0.7690 |
| gdn | BF16 | 60 | 7,864,320 | 0.0073 |
| gdn | F32 | 120 | 3,955,200 | 0.0037 |
| hyper_connections | BF16 | 242 | 684,720,128 | 0.6377 |
| hyper_connections | F32 | 81 | 2,654,208 | 0.0025 |
| token_embedding | Q8_0 | 1 | 540,344,320 | 0.5032 |
| output_head | Q8_0 | 1 | 540,344,320 | 0.5032 |
| qsa_attention | Q6_K | 40 | 223,641,600 | 0.2083 |
| shared_expert_and_router | Q6_K | 120 | 103,219,200 | 0.0961 |
| shared_expert_and_router | BF16 | 80 | 42,106,880 | 0.0392 |
| ple.projections | BF16 | 2 | 41,943,040 | 0.0391 |
| ple.projections | F32 | 3 | 98,304 | 0.0001 |
| ple.projections | F16 | 1 | 65,536 | 0.0001 |
| qsa_indexer | BF16 | 20 | 26,214,400 | 0.0244 |
| qsa_indexer | F32 | 20 | 10,240 | 0.0000 |
| norms | F32 | 20 | 20,480 | 0.0000 |


## What is in it
**Routed experts** [V]: section `experts`, type 40 (NVFP4 planes), 40 layers x 256 experts, 1,769,488 B per expert (gate, up, down, then FP32 `{s_gate, s_up, s_down, 0}`), 18,119,557,120 B. Each 64-value block is 4 UE4M3 scale bytes then 32 code bytes.
**Preservation of RadixArk's calibrated codes** [V]: all 30,720 expert matrices (40 x 256 x 3) were decoded back from the pack's block layout with an independent decoder written from the layout rule, and compared with the source shards: E2M1 code nibbles, UE4M3 scale bytes and `weight_scale_2` are **bit-identical**; the FP32 tail padding is zero. Nothing in the path recomputes a value, so no RTN requantization is possible. Layout transformation: nibbles regrouped into 64-value blocks, scales moved inline, three tensor scales packed per expert.
**Shared experts and router** [V]: gate, up and down projections Q6_K (120 tensors); router `ffn_gate_inp` and the shared-expert gate BF16 (80 tensors). These are **converter requantizations of BF16**, not RadixArk-calibrated values (the RadixArk checkpoint stores them BF16).
**Attention, GDN, head, embedding** [V]: QSA projections and GDN projections Q6_K (least-squares 16-value group scales); output head and token embedding Q8_0 from BF16; indexer projections, hyper-connection matrices, norms and gates BF16 or F32. Every one of these dense tensors is a converter requantization of the checkpoint's BF16, so the R0 pack is not "RadixArk weights unchanged" outside the experts.
**MTP** [V]: complete. The checkpoint has 31 `mtp.*` tensors, all BF16: 29 dense rows (`mtp/dense`: projections Q8_0, norms F32, gates and hyper-connection matrices BF16) and the 2 fused expert tensors. The drafter's routed experts are **re-encoded from BF16 to Q2_0 at 2.25 bits per weight** (`mtp/experts` 226,492,416 B). Draft quality will be lower than BF16 drafter weights; correctness is protected by target verification, acceptance rate is not. Attention shapes equal the backbone's (2 KV heads, head_dim 256).
**PLE** [V]: the n-gram table is the checkpoint's 128 FP8 shards of 1,250,028 x 128 values times one F32 scale (0.005126953125 = 21/4096, exactly representable in BF16, so the patch changes the converter's acceptance but not the value), re-blocked to Q8_0: 21,760,487,424 B, shape [128, 160,003,584]. 20,000 randomly chosen rows (the first and the last included) were recomputed independently (FP8 decode x scale, ggml reference Q8_0 rounding) and are **byte-identical**.
**PLE mapping, resolved** [V][S]: `config.ple_layer_ids = [2]` is 1-based; the converter maps it with `i - 1` (`qwen4moe_spec.py:206`) to layer index 1, which is where the checkpoint keeps `layers.1.ple.*` and where the pack's `qwen4exp.ple.layers = [1]` points. The table has 160,003,584 rows, the 16 heads' vocabulary sizes sum to 160,003,086, head offsets are their running sums, so the last **498 rows are divisibility padding** that no head indexes (160,003,086 rounded up to a multiple of the config's `make_ngram_vocab_size_divisible_by` 512 is 160,003,584). The source `ngram_heads_offsets` and `ngram_heads_vocab_sizes` equal the pack's `ple.head_offsets` and `ple.head_vocab_sizes`.
**Hyper-connections and hc8** [V]: `hc8` holds 250 int8 matrices (40 layers x 6, the output head's 2, the drafter's 8) with FP16 scales per 32 values. Every one equals the documented quantizer applied to the pack's own BF16 matrix. Whether the engine's `hc8_quant_kernel` agrees is [U] until a GPU run. The BF16 originals stay in `dense` (0.64 GiB) as well. Layout `[hc_dim = 8192, hc_lr = 256]`; `hc_count` 4.
**Vision** [V]: absent by construction (`--no-vision`, `meta.vision = null`). The checkpoint has 333 BF16 `model.visual.*` tensors; a projector sidecar would add 902,821,632 B.
**Output head** [V]: `output.weight` Q8_0, [2048, 248320], 540,344,320 B. Separate from `token_embd.weight` (also Q8_0, untied).
**Chat template** [V]: **the pack carries none** (`gguf_kv` has no `tokenizer.chat_template` and there is no `tokenizer/chat_template.jinja` section). The checkpoint's root has none either; only `tokenizer-compat/chat_template.jinja`, which declares itself "for compatibility only" and needs the Hugging Face `generation` Jinja extension, and Basalt's `serve/chat_template.jinja`, which renders a different prompt from the authoritative `encoding_qwen4.py` (see `docs/FIRST_LIGHT_AUTHORIZATION_PROPOSAL.md`).

## Duplicate packed representations [V]
- All 902 tensors are in the `gguf` section (24,803,921,920 B; sum of 4 KiB-aligned tensor sizes equals the section size). The 649 BF16, F32 and F16 ones are **also** in the `dense` pool (809,652,736 B), byte-identical copies, by the format's design. The 252 quantized tensors in the dense index point at the `gguf` copy.
- `hc8` is a derived INT8 copy of the BF16 hyper-connection matrices (377,236,736 B).
- No tensor overlaps another; no name is listed both as pool and as served.
- GPU residency estimate from sections: tensors 2.834 + experts 16.875 + hc8 0.351 = **20.060 GiB**; MTP adds 0.275 GiB; the PLE table (20.27 GiB) is host-side. Whether the engine keeps both copies of the duplicated float tensors in VRAM is [U]; it is a question for the first load.

## Not established
Engine acceptance of the pack, actual GPU residency, whether the engine's hc8 and native kernels agree with these CPU checks, and the 498 pad rows' content (they are never indexed). The original conversion command line.
