# GRIDLOCK cell gl-a-mtp4-up

Cause is never inferred from throughput. `unobserved` means no trace exists at that level.

## Pattern: decode

| L | done/req | tok/s wall | tok/s decode-active | eff (wall) | eff (decode-active) | per-session retention | TTFT x | execution | idle | host sync | graph | prefill share | supported by trace |
|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---|
| 1 | 2/2 | 95.9 | 690.9 | 1.000 | 1.000 | 1.000 | 1.00 | unobserved | n/a | n/a | n/a | n/a | none |
| 2 | 4/4 | 128.6 | 241.6 | 0.671 | 0.175 | 0.973 | 0.84 | unobserved | n/a | n/a | n/a | n/a | none |
| 4 | 8/8 | 125.3 | 230.6 | 0.327 | 0.083 | 0.560 | 1.68 | unobserved | n/a | n/a | n/a | n/a | none |
| 6 | 12/12 | 125.6 | 228.3 | 0.218 | 0.055 | 0.171 | 2.51 | unobserved | n/a | n/a | n/a | n/a | none |

