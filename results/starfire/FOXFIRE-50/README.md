# FOXFIRE 50 · December 29, 2026

Keep the 23-shape warm list as a one- and four-stream memory option only. No production changes. Basalt 0.7.2 from FOXFIRE 49 with FF49 disabled in both arms. Replace the shapes above 32 with the additional four captured in FOXFIRE 49 (22,18,26,19). The same mixes were used for evaluation, so the coverage result is in-sample. No evidence for 8–16 streams.

ABBA on 12 slots with all experts, 40960 effective resident, NVFP4, DFlash2, 4096 prefill, prompt cache off, solo 1–256K, four streams 1–64K. Both controls captured 30 batch graphs at warmup and 4 later. Candidates captured 23 and 0 later. Mean graph warmup 286.1 → 223.7 ms. Graph warmup memory averaged 154 → 118 MiB. Process loading averaged 6.231 → 6.123 s. This is not a peak VRAM claim.

MoE and GPU KV checks passed, 176/176 output sequences matched CLOCK including warmups. 12648 timed post-admission tokens per arm. Pooled decode 779.163 → 777.090 tok/s (-0.266%, paired -0.243% and -0.290%). Wall 133.911 → 134.362 s. No throughput win.

Queue succeeded on first attempt. 329 samples, 81.64 C peak, minimum free 1411 MiB. Verified original process arguments, 16 × 262144, NVFP4, DFlash2, 8192 prefill, front ready and HTTP 200 streaming through DONE. See graphs.txt, summary.txt and restored.txt.
