# FOXFIRE 47 · SM120 router screen

December 29, 2026. Reject the router change. Matched 0.7.2 builds used the S0.46 tree with its concurrent experiment disabled in both arms. The candidate adapted the register key and warp reduction idea in https://github.com/jesdga95/basalt/pull/5325 to the existing softmax and expert sum order. Only native_router.cu changed. No second draft choice was added.

ABBA timed 12,648 post-admission tokens per arm in 136 measured sequences. All 176 outputs including warmups matched saved CLOCK IDs. Pooled 774.751 to 772.828 tok/s (-0.248%). Pair deltas +0.009% and -0.505%. Total wall 134.218 to 134.243 s. The 128K solo cell rose 0.752%, but 1K solo fell 1.217%. See paired.csv. No promotion. The 12-slot geometry used 40960 resident cells, 4096 prefill and disabled prompt cache. Solo through 256K, four streams through 64K. The previous 128K x4 Xid was excluded.

GPU queue 20261229-193813-foxfire47-router succeeded on attempt one. Router, 2000 plan windows, route-window, KV and MoE tests passed. In 332 samples the peak was 81.18 C and minimum free memory 1450 MiB. Verified original process arguments, 16x262144, 35260 resident, NVFP4, DFlash2 and streaming 200 OK stop DONE.

Upstream screening: #5132 fused attention requires at least two waves of row-by-KV-head blocks. The four-stream capture averaged 12.565–18.197 rows with two KV heads. The current mode 6 path directly uses attn_chunk_v2 instead of the newer verify kernel. #5418 requires the sibling graph and compaction work in #5325. #5405 alone cannot overcome the rotated cache guard in qfn_solo.cpp. Re-evaluate on rebase.

## Remaining upstream paths

The current dflash2.cpp already caches the solo mask embeddings at initialization of the first draft and gathers only its anchor. This part of #5325 is redundant here. NVFP4 sets qsa_set_kv_q4 in qfn_run.cpp. The qsa_kv_rotated check in qfn_solo.cpp therefore blocks the overlap proposed by #5405 even if its event hook is backported. The most relevant earlier direct-attention work is https://github.com/jesdga95/basalt/pull/2606. Our verify_attn_merge lacks the output rotation used by the current mode 6 merge, and the verify parity fixture only builds INT8 pools. A port would require the rotated merge and NVFP4 fixture alongside the kernel. Recheck with the newer Basalt baseline before attempting the spare-row and multi-span changes. No claim that those changes were benchmarked.
