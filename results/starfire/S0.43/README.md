# STARFIRE S0.43 · December 29, 2026

Reject selective eviction for promotion. Keep production unchanged. The test build changes second chances on insertion at 65536 positions for segmented requests and 196608 for solo. See select.patch for the exact predicate.

The isolated 12-slot test used 40960 resident positions and 4096 prefill. A1, B1, B2, A2 compared CLOCK and selective eviction in both orders, solo through 256K and four streams through 64K. The prior Xid workload at 128K x4 was excluded. CPU and GPU parity passed. All 176 sequences including warmups matched reference tokens. The 136 timed sequences yielded 12648 tokens per arm.

Pooled throughput fell from 774.413 to 766.594 tokens/s (-1.010%). The two orderings disagree (+0.819%, -2.847%). Wall time increased from 134.030 to 135.604 seconds. See paired.csv for each cell. This provides no reliable gain.

Ap and Bp are separate profiled passes with six validated sequences each. The first mixed interval was excluded. Across 48 remaining batch windows per arm at 64K x4, KV resolution fell from 0.580 to 0.547 ms/window while total GPU time rose from 9.300 to 9.387. This small diagnostic sample does not establish causality. No isolated solo GPU stage estimate.

The queue succeeded on attempt one. Across 382 samples the minimum free memory was 2080 MiB and peak temperature was 81.53 C. Zero kernel Xids observed this boot. Production restored with matching wrapper and engine command hashes, 16 x 262144 context, NVFP4, 35260 resident, 8192 prefill and DFlash2. Ready and live stream passed. See queue.txt, verify.py and restored.txt.
