# STARFIRE shared N64 wide specialization

[wide.patch](wide.patch) implements the W16 N64 fast path for both projections in the same SM120 four-warp CUDA kernel. The change is an experimental overlay. The 45% cumulative-confidence baseline remains the default for comparisons.

## 16-client coding results

| Build | Output tokens/s | Fresh-code first token p95 | Fresh-code completion p95 | All completion p95 |
|---|---:|---:|---:|---:|
| Baseline | 2744.3 | 1.532 s | 4.093 s | 4.162 s |
| Shared N64 | 2748.3 | 1.488 s | 4.068 s | 4.168 s |

The combined gain was 0.146%. The two balanced blocks gave +0.335% and −0.043%. The final wide run was the slowest at 2725.4 tokens/s. Its sampled SM clock averaged 2716 MHz, similar to the second wide run at 2756.9 tokens/s. Clocks alone do not explain the difference. All eight queues had identical per-request counts for accepted tokens, offered tokens and verification windows. Fresh-code p95 from dispatch rose from 2.887 to 2.927 s despite the lower arrival-based p95. Keep all samples and treat the throughput improvement as inconclusive.

## Live projection timing

Across two profiles per arm, gate/up fell from 117.12 to 115.92 µs per launch (−1.02%) and down fell from 91.75 to 91.37 µs (−0.42%). The median gap between uses of the same code stayed near 6.6 µs. The earlier split-kernel down slowdown did not recur. The candidate SM clock averaged 2750.6 MHz versus 2735.8 MHz, a 0.54% difference, so the traces alone cannot attribute these small savings entirely to the patch. All 1,664 requests outside warmup matched the frozen greedy outputs. No deployment changes.

## Fixed replay

At 199 groups, 71 wide groups accounted for 502 of 768 rows. At 154 groups, 43 accounted for 297 of 512. With programmatic dependent launch enabled, the full expert sequence took 0.86% and 0.79% less time respectively. All four runs produced byte-identical output buffers. The instruction section grew 2.2%, with the same register and reported spill counts as the previous baseline-equivalent compilation.

[Method](METHOD.md) · [Throughput and latency](RESULTS.md) · [Order comparison](BLOCKS.md) · [Kernel and replay data](GPU.md) · [Binary verification](sections.txt) · [FOXFIRE restoration](after.json)
