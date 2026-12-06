# GRIDLOCK cell gl-b-s0-up

Cause is never inferred from throughput. `unobserved` means no trace exists at that level.

## Pattern: arrival

| L | done/req | tok/s wall | tok/s decode-active | eff (wall) | eff (decode-active) | per-session retention | TTFT x | execution | idle | host sync | graph | prefill share | supported by trace |
|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---|
| 1 | 2/2 | 44.3 | 816.4 | 1.000 | 1.000 | 1.000 | 1.00 | unobserved | n/a | n/a | n/a | n/a | none |
| 2 | 4/4 | 97.3 | 267.6 | 1.098 | 0.164 | 0.585 | 1.06 | unobserved | n/a | n/a | n/a | n/a | none |
| 4 | 8/8 | 77.8 | 179.7 | 0.439 | 0.055 | 0.137 | 1.66 | unobserved | n/a | n/a | n/a | n/a | none |
| 6 | 12/12 | 68.0 | 155.6 | 0.256 | 0.032 | 0.104 | 3.01 | unobserved | n/a | n/a | n/a | n/a | none |

