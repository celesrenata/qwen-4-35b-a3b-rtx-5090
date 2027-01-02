# STARFIRE SM120 down projection

**Keep the 45% cumulative-confidence baseline.** The slowdown follows execution of the separate gate/up kernel in the live mixed workload. The fixed-plan experiment did not reproduce it. Loading the specialization alone made little difference in the single-binary control.

| 16-client live ABBA, mean of two process means | Baseline | Isolated |
|---|---:|---:|
| Gate/up | 116.65 µs | 113.22 µs |
| Down | 90.96 µs | 93.09 µs |
| Down excluding overlap with middle | 88.07 µs | 90.34 µs |
| SM clock | 2755.9 MHz | 2769.1 MHz |
| Memory clock | 13801 MHz | 13801 MHz |

The 2.35% increase in down duration survives subtracting overlap. The SM clock averaged slightly higher on the isolated arm. Sustained clock throttling and increased overlap with the preceding stage are poor explanations.

## Fixed expert groups

| Groups | Routed rows | Down L2 read misses per launch, both arms | Base down with PDL | Isolated down with PDL |
|---|---:|---:|---:|---:|
| 199 | 768 | 3,260,416 sectors | 106.506 µs | 106.294 µs |
| 154 | 512 | 2,523,136 sectors | 76.445 µs | 76.106 µs |

The L2 miss counts measured with PDL disabled were identical across arms. Down hit rate changed by +0.24 and −0.255 percentage points respectively. Gate/up recorded fewer hits with unchanged misses. Neither fixed plan slowed down with PDL on or off. This weakens a simple L2 eviction explanation but does not rule out cache effects in a full graph.

In the mirrored same-binary test, mean down duration was 90.94 µs on the original path, 91.00 µs after loading the specialized kernel without using it, and 93.12 µs when executing it. All 1,408 measured requests across both jobs matched the frozen greedy outputs. These profiled runs diagnose kernels and do not establish an end-to-end speedup.

## Decision

The next discriminating test is to run the generic gate/up math under a separate kernel identity versus the original shared gate/up and down kernel. That would test whether instruction reuse matters before changing the math again. Fixed replay repacked weights and omitted other layers, so the cause inside live decode remains open.

[Timing and L2 counters](RESULTS.md) · [Same-executable control](PLACEMENT.md) · [Method](METHOD.md) · [Binary checks](sections.txt) · [FOXFIRE after the final job](placement/after.json)
