# S0.45 · Direct NVFP4 gate/up tuning

December 29, 2026. Screening gain, no promotion. CLOCK baseline and experimental modes used the same isolated executable, unchanged KV policy, 12 slots, 40960 resident positions, all 10240 experts resident, no prompt caching and 4096 prefill. Production was never replaced. No 128K x4 after the prior Xid.

The direct path below 256 routed pairs uses four consumer warps, eight entries, FP32 input and 256-wide K stages. The control uses four stages and four producer warps. The three alternatives use two stages with two or four producers, and three stages with two producers. Wider windows use the original dispatch. See tile.patch and test.patch.

The direct kernels matched the generic reference bitwise for all tested gate/up intermediates on 15 row counts and two assignment patterns. Separate standard MoE and KV checks passed. Microbenchmarks timed 100 calls per mode twice in opposite orders. By geometric mean of relative times across both patterns for 3–8 and 9–24 measured row ranges, the two-stage options won with two producers for up to eight rows (-0.19%) and four producers above eight (-5.00%). Microbenchmarks are synthetic. Small-row gains are marginal.

End-to-end A1 B1 B2 A2 ran two prompt mixes per cell, two warmups per concurrency. All 176 sequences matched the saved CLOCK reference, 136 measured. Pooled decode improved from 780.951 to 786.450 tokens/s (+0.704%, +0.386% and +1.023% separately). Total measured wall time fell 133.262 to 131.965 seconds. Four-stream gains were +0.924% and +1.298%. Solo mixed, including -0.72% at 256K in aggregate with both comparisons negative. See paired.csv and order.txt. A follow-up should keep the original solo path and isolate the multi-stream change before broader testing.

Queue succeeded once. Minimum free VRAM 1737 MiB and peak 81.09 C across 327 samples. No kernel Xids. Restored original wrapper and engine argv hashes, 16 x 262144 contexts, 35260 resident, 8192 prefill, NVFP4 and DFlash2. Readiness and streaming 200 OK normal stop and DONE verified.
