# GRIDLOCK cell gl-b-mtp4-up

Cause is never inferred from throughput. `unobserved` means no trace exists at that level.

## Pattern: arrival

| L | done/req | tok/s wall | tok/s decode-active | eff (wall) | eff (decode-active) | per-session retention | TTFT x | execution | idle | host sync | graph | prefill share | supported by trace |
|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---|
| 1 | 2/2 | 46.7 | 1289.1 | 1.000 | 1.000 | 1.000 | 1.00 | unobserved | n/a | n/a | n/a | n/a | none |
| 2 | 4/4 | 157.3 | 548.4 | 1.683 | 0.213 | 0.613 | 0.74 | unobserved | n/a | n/a | n/a | n/a | none |
| 4 | 8/8 | 135.9 | 394.7 | 0.727 | 0.077 | 0.206 | 1.18 | unobserved | n/a | n/a | n/a | n/a | none |
| 6 | 12/12 | 111.1 | 304.0 | 0.396 | 0.039 | 0.149 | 2.28 | unobserved | n/a | n/a | n/a | n/a | none |

