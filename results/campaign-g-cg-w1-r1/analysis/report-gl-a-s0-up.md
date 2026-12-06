# GRIDLOCK cell gl-a-s0-up

Cause is never inferred from throughput. `unobserved` means no trace exists at that level.

## Pattern: decode

| L | done/req | tok/s wall | tok/s decode-active | eff (wall) | eff (decode-active) | per-session retention | TTFT x | execution | idle | host sync | graph | prefill share | supported by trace |
|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---|
| 1 | 2/2 | 84.5 | 624.0 | 1.000 | 1.000 | 1.000 | 1.00 | unobserved | n/a | n/a | n/a | n/a | none |
| 2 | 4/4 | 81.2 | 161.7 | 0.480 | 0.130 | 0.998 | 1.21 | unobserved | n/a | n/a | n/a | n/a | none |
| 4 | 8/8 | 81.7 | 160.5 | 0.242 | 0.064 | 0.564 | 2.39 | unobserved | n/a | n/a | n/a | n/a | none |
| 6 | 12/12 | 81.8 | 161.6 | 0.161 | 0.043 | 0.130 | 3.60 | unobserved | n/a | n/a | n/a | n/a | none |

