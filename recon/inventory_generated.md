## Bytes by component (GiB, from safetensors headers; includes quantization scales and scalars stored as separate tensors)

| component | tensors (base / radix / lil) | base BF16 | RadixArk | local-inference-lab |
|---|---|---:|---:|---:|
| routed_experts | 80/122880/122880 | 60.0000 | 16.8752 | 16.8752 |
| ple.ngram_table | 128/129/129 | 38.1478 | 19.0739 | 19.0739 |
| gdn | 270/270/360 | 1.8842 | 1.8842 | 0.9760 |
| mtp.routed_experts | 2/2/2 | 1.5000 | 1.5000 | 1.5000 |
| output_head | 1/1/1 | 0.9473 | 0.9473 | 0.9473 |
| token_embedding | 1/1/1 | 0.9473 | 0.9473 | 0.9473 |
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
