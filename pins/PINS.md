# Pins (every external input, by immutable identifier)
Captured 2026-12-04 (host `stabulous`). Re-verify before any build; upstream is moving hourly.

| Input | Identifier | Status at capture |
|---|---|---|
| jesdga95/basalt `main` | `53aa09a656f1d754ac9bdcc9ed01a174c100c1ac` | contains PR #1242 (merge `16f92be45711c44076f46e86e43707903792739b`, 2026-12-04T01:17:57Z) |
| basalt PR #1257 (F32 PLE scale) | head `378b60aa5962bbc01d092641959018cb6d7216de` | open, mergeable=true, +14/-5, 2 files |
| basalt PR #1258 (qwen4exp GGUF) | head `5772b8e84038064f86d54643faea5e9a91197cc3` | open, mergeable=true, +37/-4, 7 files; GGUF path only, not on the safetensors path |
| basalt issue #1256 | open | third-party run reports, see docs/UPSTREAM_STATUS.md |
| Qwen/Qwen4-35B-A3B | `c06f0c19d9411aba77f8d5948f69ae825c7161cb` | 33 shards, 105.87 GiB |
| RadixArk/Qwen4-35B-A3B-NVFP4 | `7d83fac3c8f038eebf69d6373e332853fb5001a7` | 11 shards, 43.70 GiB |
| local-inference-lab/Qwen4-35B-A3B-NVFP4 | `42496ec4a707b56858943534cf3cd5b5aab93f15` | 7 shards, 42.54 GiB |
| inkling-2-mini-rtx-5090 | `d69eaae` (branch `ratfire3-dspark-nvfp4`) | RATFIRE series source |
| NVIDIA/Model-Optimizer | `3ef84ecd95b4ffa8fa8f972b2dde8231ca0fe8e2` | Source_Registry 2026-12-04: exists |
| ModelCloud/GPTQModel | `1c34e2fbbf75739a19fb7921544370897431c0ff` | Source_Registry 2026-12-04: exists |
| vllm-project/llm-compressor | `258560ba1a598d9e2bb6f6dcaedd46adea8b6d4c` | Source_Registry 2026-12-04: exists |
| jesdga95/basalt | `59183ab50d5614fcc93497a2f79a9947c10e573e` | Source_Registry 2026-12-04: differs (live revision 59183ab50d5614fcc93497a2f79a9947c10e573e differs from pinned 53aa09a656f1d754ac9bdcc9ed01a174c100c1ac (ups) |
| jesdga95/basalt PR #1257 | `4e83ad1209f842b27fa96d50b8e3a1e53d4819dd` | Source_Registry 2026-12-04: differs (live revision 4e83ad1209f842b27fa96d50b8e3a1e53d4819dd differs from pinned 378b60aa5962bbc01d092641959018cb6d7216de (ups) |
| li-yifei/gguf-to-nvfp4 | `9a9b33f328c61bf4256a14c49ca2198d8acf91c2` | Source_Registry 2026-12-04: exists |
| IteraCompute/qwen4-27b-nvfp4 | `9a118da85382d53b4527e688e56d0e75c9277e5f` | Source_Registry 2026-12-04: differs (hf_model IteraCompute/qwen4-27b-nvfp4: not found (HTTP 401 for https://huggingface.co/api/models/IteraCompute/qwen4-27b-) |
| Qwen/Qwen4-35B-A3B | `849378c8db0d4537b7c6731738147378729d8920` | Source_Registry 2026-12-04: differs (live revision 849378c8db0d4537b7c6731738147378729d8920 differs from pinned c06f0c19d9411aba77f8d5948f69ae825c7161cb (ups) |
| Qwen/Qwen4-35B-A3B-FP8 | `4d35041fcd017a5608bd83bb65388757919d029c` | Source_Registry 2026-12-04: exists |
| nvidia/Qwen3.8-Flash-Next-NVFP4 | `fc694b54fb0174e0913e6adf86691ef85a4ead47` | Source_Registry 2026-12-04: exists |
| NVIDIA Qwen3.6-35B-A3B W4A4 QAD experiments | `1355db6a052410cfd62085d94b58866fd0f2c3c5` | Source_Registry 2026-12-04: differs (description expects ['qad'] but source metadata does not mention them; no nvidia Qwen3.6-35B-A3B QAD repo found; closest) |
