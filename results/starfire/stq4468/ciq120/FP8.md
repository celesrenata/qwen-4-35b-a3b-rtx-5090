# FP8 indexer validation on the RTX 5090

**Keep FP32 as the reference.** The migrated engine preserved the disabled path. FP8 passed the arithmetic, snapshot and selection-width tests. The enabled modes changed full-model predictions substantially enough to require independent quality evaluation before rollout.

## Kernel and state checks

The GPU [parity suite](20270101-191715-starfire-ciq120/parity.txt) passed all ten FP8 score cases, including tails and 131K synthetic contexts. Generic and decode kernels agreed bitwise with each other and with an FP32 reader given the decoded E4M3 values. Worst reported relative error against CPU double on those ten cases was 3.66e-6. Six segmented rows across two slots matched bitwise. The suite's reference top-k checks matched 504/504. The [GPU snapshot test](20270101-191715-starfire-ciq120/snapshot.txt) passed 4,627 checks. These validate specific operations and layouts. They cannot establish equivalence to original unrounded keys.

## Model comparison

Tested the [isolated 0008 build](../recovery-20270101/README.md) on the kaushikvira 3d7ac372 NVFP4 pack, NVFP4 KV, 20,480 context, 4,096 prefill, one session, 10,240 resident experts and prompt caching disabled. The score comparison changes only the pooled-key mode and multiplier. Each run teacher-forced the same next 64 tokens at five starting positions from the Basalt prefill fixture. The positions are zero-based. Rows each contain 248,320 log probabilities. Every position, target and distribution was validated before scoring.

The pre-migration 0007 engine, 0008 with FP8 disabled and an independent 0008 FP32 repeat produced byte-identical files. Explicit x1 and the FP8 default also agreed byte for byte. See [file hashes](scores.sha256).

| Start | x1 top-1 matches | x2 top-1 matches | x1 mean KL | x2 mean KL |
|---:|---:|---:|---:|---:|
|1,024|64|64|0|0|
|2,051|59|57|0.17546|0.28491|
|4,099|50|49|0.91012|0.86942|
|8,193|52|49|1.08236|1.41409|
|16,384|42|48|2.17908|2.13568|
|All 320|267|267|0.86940|0.94082|

KL is full-vocabulary KL(FP32 ‖ candidate) in nats. The median was 0.03310 for x1 and 0.04011 for x2. Large outliers raised the means. The mode x2 also changes the verification budget, so its differences include both rounding and additional selected keys.

Top-1 agreement measures fidelity to FP32. When scored against the actual next token, FP32 had 136 hits, x1 had 145 and x2 had 144. Perplexity ratios to FP32 were 0.9168 and 0.8727 respectively. These rows are correlated segments from one fixture. They cannot justify claiming better or worse general accuracy. No holdout noninferiority margin was supplied. No production promotion.

## Boundary diagnostics

The separate watch runs checked 70 prefill rows and 880 verification rows per mode against the expected block-rounded selection width plus the open tail. Every width passed. The prefill budget remained 2,048. At position 2,051, the first 513 complete blocks provide 2,052 cells. The FP32 and x1 verification paths selected 512 blocks, and x2 selected 513. On streams starting at 2,016 and 2,047, x2 first differed from FP32 at position 2,051 in both cases. The corresponding x1 divergences appeared at 2,054 and 2,052. Watch instrumentation changes fast paths. Its 256 rows are reported separately in [boundary results](boundary.txt) and [watch scores](watch.txt).

## Reproduction

Use accuracy.py with NumPy, the original run directory under /tmp/opencode/starfire/stq4468/runs and port/data/bench/prefill.ids. Pass watch as the third argument for the controls job. Full score matrices remain under that scratch root. Compact JSON rows here contain position, target, FP32 pick, tested pick, KL, target negative log likelihood difference and exact equality. The scoring commands, logs, hardware, engine hashes and test harnesses are preserved alongside this file. No sanitizer or independent long-context recall study was run.
