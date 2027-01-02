# STARFIRE isolated SM120 gate/up

**Keep the 45% cumulative-confidence baseline.** Isolating the N64 specialization preserved the original down kernel and yielded a small positive result in both timing blocks. The measured gain is too small relative to run variation to justify switching.

| 16-client mixed coding | Output tokens/s | Fresh-code first token p95 | Fresh-code completion p95 | Gate/up µs | Down µs |
|---|---:|---:|---:|---:|---:|
| Joint 0.45 | 2761.5 | 1.473 s | 4.043 s | 116.65 | 91.21 |
| Isolated | 2767.0 | 1.444 s | 4.011 s | 113.14 | 93.25 |

[ABBA and BAAB](BLOCKS.md) yielded +0.093% and +0.306% respectively, +0.200% combined. The baseline ranged from 2754.0 to 2777.6 tokens/s. All 1,024 timed and 512 diagnostic completions matched the frozen tokens. Per-request speculation varied even within the baseline. This comparison tests a repeated mixed queue under contention and cannot establish a production improvement.

[Binary checks](identity.txt) verified the full original four-warp module inside both executables. [SM120 instruction checks](sections.txt) also show the prior static64 down instructions were already identical. The two profiles per arm had the same aggregate gate/up and down call counts. Mean gate/up duration fell 3.01% and down rose 2.23%. The latter effect survived isolation. These observations rule out altered down instructions but leave cache effects, overlap, clock behavior and variations in work per launch unresolved. A useful follow-up would replay fixed expert groups with and without the preceding gate/up launch, tracking L2 misses and clocks before changing another kernel.

[Implementation](isolated.cu) · [Method](METHOD.md) · [Results](RESULTS.md) · [GPU traces](GPU.md) · [FOXFIRE after restoration](after.json)
