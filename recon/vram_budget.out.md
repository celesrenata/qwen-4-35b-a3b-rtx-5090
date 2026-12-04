Device: 32607 MiB = 31.843 GiB. Pool target 1,081,296 positions; 6 slots x 262,144 cap.

### Resident weights (GiB, text-only, excludes the host-resident n-gram table and vision)
| pack | text weights | + MTP (BF16) | n-gram table (host) | vision (off) |
|---|---:|---:|---:|---:|
| RadixArk | 22.138 | 1.599 | 19.074 | 0.832 |
| local-inference-lab | 20.984 | 1.599 | 19.074 | 0.832 |

### KV pool at the target (GiB) = per-cell bytes x 10 QSA layers x 1,081,296 positions
| KV format | B/cell/layer | main KV | + index: basalt fp32 pooled /4 | fp8 pooled /4 (vllm indexer_kv_dtype fp8, scales ignored) | fp8 per-cell (no compression) |
|---|---:|---:|---:|---:|---:|
| bf16 (2 B/elem) | 2048 | 20.62 | 21.91 | 20.95 | 21.91 |
| fp8 e4m3, no scales | 1024 | 10.31 | 11.60 | 10.63 | 11.60 |
| basalt int8 (+1 fp16 scale/64) | 1056 | 10.63 | 11.92 | 10.96 | 11.92 |
| basalt nvfp4 rotated (144 B/head, kv_q4.hpp comment) | 576 | 5.80 | 7.09 | 6.12 | 7.09 |
| vllm native nvfp4 (3.6x smaller than bf16, vendor claim) | 569 | 5.73 | 7.02 | 6.05 | 7.02 |

GDN recurrent state per sequence: 60.0 MiB state + 2.81 MiB conv = 62.8 MiB; x6 = 377 MiB (excludes host checkpoints)

### Headroom: free GiB after weights + KV(main+fp8 pooled index) + GDN state, before CUDA context / graphs / prefill workspace
| weights | bf16 (2 B/elem) | fp8 e4m3, no scales | basalt int8 (+1 fp16 scale/64) | basalt nvfp4 rotated (144 B/head, kv_q4.hpp comment) | vllm native nvfp4 (3.6x smaller than bf16, vendor claim) |
|---|---:|---:|---:|---:|---:|
| radix (22.14) | -11.61 | -1.30 | -1.62 | +3.21 | +3.28 |
| radix +MTP (23.74) | -13.21 | -2.90 | -3.22 | +1.61 | +1.69 |
| lil (20.98) | -10.46 | -0.14 | -0.47 | +4.37 | +4.44 |
| lil +MTP (22.58) | -12.05 | -1.74 | -2.06 | +2.77 | +2.84 |

### Positions that fit for a given reserve (context+graphs+workspace), radix text-only, per KV format (fp8 pooled index)
reserve 1.5 GiB: bf16: 404,556; fp8 e4m3, no scales: 796,854; basalt int8: 773,417; basalt nvfp4 rotated: 1,384,009; vllm native nvfp4: 1,400,129
reserve 2.5 GiB: bf16: 352,934; fp8 e4m3, no scales: 695,173; basalt int8: 674,727; basalt nvfp4 rotated: 1,207,407; vllm native nvfp4: 1,221,470
reserve 3.5 GiB: bf16: 301,312; fp8 e4m3, no scales: 593,493; basalt int8: 576,038; basalt nvfp4 rotated: 1,030,805; vllm native nvfp4: 1,042,811
