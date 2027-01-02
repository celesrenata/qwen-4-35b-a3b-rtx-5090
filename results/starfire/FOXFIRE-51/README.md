# FOXFIRE 51 — 23-shape prewarm on new mixes

December 29, 2026. Keep the deployed configuration. The smaller list saved 34 MiB during prewarming (152 → 118 MiB) and 80 ms of mean graph warmup (299 → 219 ms). On the new workloads it needed six later captures (44,36,40,48,52,39) versus five (22,18,26,19,39). The first 4-stream wave completed in 1.293 → 1.256 s. At 8 streams the first wave took 1.826 → 1.886 s. No claim of a peak VRAM saving.

Same executable as FOXFIRE 50, ABBA. Two held-out mixes, 4 streams at 4/16/32K, 8 streams at 1/4/16K. 12 slots, NVFP4, 40960 effective resident, all experts on GPU, DFlash2 enabled and prompt caching disabled. GPU KV and MoE parity passed. Of 336 sequences across the four launches, A1 supplied the reference for unseen prompts. B1, B2 and A2 matched it for every token, including warmups. 27344 timed tokens per arm. Pooled decode 1163.23 → 1159.11 tok/s, -0.354% (-0.400%, -0.309%). Four streams 899.55 → 893.35 and eight streams 1364.36 → 1363.04. Whole wall +0.182%.

Queue succeeded on attempt one. 221 samples, peak 79.86 C, minimum free 1343 MiB. Original wrapper and engine arguments, readiness and HTTP 200 streaming through DONE verified. See graphs.txt, streams.txt, summary.txt, restored.txt.
