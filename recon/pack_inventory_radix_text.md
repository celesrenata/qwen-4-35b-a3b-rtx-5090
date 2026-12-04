## Sections of qwen4-radixark-nvfp4-text.basalt
| section | GiB |
|---|---:|
| tokenizer/merges.txt | 0.0031 |
| tokenizer/token_type.json | 0.0007 |
| tokenizer/tokenizer.json | 0.0000 |
| tokenizer/vocab.json | 0.0053 |
| dense | 0.7540 |
| dense.index | 0.0001 |
| experts | 16.8752 |
| experts.layout | 0.0000 |
| gguf | 23.1005 |
| mtp/dense | 0.0644 |
| mtp/dense.index | 0.0000 |
| mtp/experts | 0.2109 |
| hc8 | 0.3513 |
| meta | 0.0075 |
| **file total** | 41.373 |

## Tensors recorded in `meta` (the main stack, `dense` and `gguf` sections), by category and storage type
| category | storage types (GiB) | total GiB |
|---|---|---:|
| ple.ngram_table | Q8_0 20.2660 | 20.2660 |
| gdn | Q6_K 0.7690, BF16 0.0073, F32 0.0037 | 0.7801 |
| hyper_connections | BF16 0.6377, F32 0.0025 | 0.6402 |
| token_embedding | Q8_0 0.5032 | 0.5032 |
| output_head | Q8_0 0.5032 | 0.5032 |
| qsa_attention | Q6_K 0.2083 | 0.2083 |
| shared_expert_and_router | Q6_K 0.0961, BF16 0.0392 | 0.1353 |
| ple.projections | BF16 0.0391, F32 0.0001, F16 0.0001 | 0.0392 |
| qsa_indexer | BF16 0.0244, F32 0.0000 | 0.0244 |
| other:blk.N.attn_k_norm.weight | F32 0.0000 | 0.0000 |
| other:blk.N.attn_q_norm.weight | F32 0.0000 | 0.0000 |

GPU-resident text weights in this pack [C from section sizes]: tensors 2.834 + experts 16.875 + hc8 0.351 = **20.060 GiB**; MTP sections add 0.275 GiB; PLE table (host) 20.266 GiB.

## Decode-step bytes implied by this pack's storage formats (every dense tensor read once; hc8 read instead of BF16 HC) [C]
| B | experts GB | dense GB | GDN state r/w GB | GB per step | roofline tok/s at 1.5 TB/s |
|---:|---:|---:|---:|---:|---:|
| 1 | 0.566 | 2.192 | 0.126 | 2.885 | 520 |
| 2 | 1.115 | 2.192 | 0.252 | 3.559 | 843 |
| 3 | 1.646 | 2.192 | 0.377 | 4.216 | 1,067 |
| 4 | 2.161 | 2.192 | 0.503 | 4.857 | 1,235 |
| 6 | 3.143 | 2.192 | 0.755 | 6.090 | 1,478 |
| 8 | 4.064 | 2.192 | 1.007 | 7.263 | 1,652 |

| dense component | GB |
|---|---:|
| gdn | 0.838 |
| output_head | 0.540 |
| hc8 (INT8 copy read by decode) | 0.377 |
| qsa_attention | 0.224 |
| shared_expert_and_router | 0.145 |
| ple.projections | 0.042 |
| qsa_indexer | 0.026 |

Checkpoint record: {"dir": "radixark-nvfp4", "config_sha256": "a8ef46632c62dbc4a69372d806da844df0a7add1da899a8c9d4b973666f684e7", "experts": {"format": "nvfp4", "source": "weight (E2M1 pairs), weight_scale (UE4M3 per 16), weight_scale_2 (FP32); input_scale unused", "repack": "codes and scales unchanged, nibbles moved into 64-value blocks", "tail": "fp32 {s_gate, s_up, s_down, 0} per expert"}, "dense": {"projections": "Q6_K where rows are whole 256-value blocks, else Q8_0", "q6_k_method": "least-squares 16-value group scales, 8-bit group scales, fp16 super-scale", "q8_0_method": "ggml reference rounding", "from": {"bf16": 901}, "transforms": {"conv": "[C, 1, K] -> [C, K]", "gconv": "[C, 1, K] -> [C, K], value channels in the GGUF head order", "heads": "value-head rows in the GGUF order", "id": "as stored", "negexp": "-exp(A_log), computed in f64 and rounded once to f32, value heads in the GGUF order", "norm
MTP record: {"source_sha256": "1a78e31d35f510d08a5c1b4861f278b12a32ad24a5ff5d8d551ac14b1f9c951e", "expert_format": "q2_0", "draft_vocab": false, "dense": {"tuning": null}, "from": "checkpoint mtp.*"}
