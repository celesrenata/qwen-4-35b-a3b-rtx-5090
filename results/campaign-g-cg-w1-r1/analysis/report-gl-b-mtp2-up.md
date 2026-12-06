# GRIDLOCK cell gl-b-mtp2-up

Cause is never inferred from throughput. `unobserved` means no trace exists at that level.

## Pattern: arrival

| L | done/req | tok/s wall | tok/s decode-active | eff (wall) | eff (decode-active) | per-session retention | TTFT x | execution | idle | host sync | graph | prefill share | supported by trace |
|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---|
| 1 | 2/2 | 47.3 | 1331.9 | 1.000 | 1.000 | 1.000 | 1.00 | unobserved | n/a | n/a | n/a | n/a | none |
| 2 | 4/4 | 152.0 | 509.8 | 1.606 | 0.191 | 0.599 | 0.77 | unobserved | n/a | n/a | n/a | n/a | none |
| 4 | 8/8 | 128.2 | 367.1 | 0.678 | 0.069 | 0.180 | 1.22 | unobserved | n/a | n/a | n/a | n/a | none |
| 6 | 12/12 | 105.7 | 289.4 | 0.372 | 0.036 | 0.130 | 2.36 | unobserved | n/a | n/a | n/a | n/a | none |

