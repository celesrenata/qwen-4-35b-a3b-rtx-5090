# GRIDLOCK cell gl-a-mtp2-up

Cause is never inferred from throughput. `unobserved` means no trace exists at that level.

## Pattern: decode

| L | done/req | tok/s wall | tok/s decode-active | eff (wall) | eff (decode-active) | per-session retention | TTFT x | execution | idle | host sync | graph | prefill share | supported by trace |
|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---|
| 1 | 2/2 | 92.3 | 726.7 | 1.000 | 1.000 | 1.000 | 1.00 | unobserved | n/a | n/a | n/a | n/a | none |
| 2 | 4/4 | 126.9 | 238.1 | 0.688 | 0.164 | 0.982 | 0.80 | unobserved | n/a | n/a | n/a | n/a | none |
| 4 | 8/8 | 124.4 | 228.6 | 0.337 | 0.079 | 0.564 | 1.60 | unobserved | n/a | n/a | n/a | n/a | none |
| 6 | 12/12 | 124.1 | 225.4 | 0.224 | 0.052 | 0.163 | 2.42 | unobserved | n/a | n/a | n/a | n/a | none |

