# GRIDLOCK cell gl-trace-mtp2-up

Cause is never inferred from throughput. `unobserved` means no trace exists at that level.

## Pattern: arrival

| L | done/req | tok/s wall | tok/s decode-active | eff (wall) | eff (decode-active) | per-session retention | TTFT x | execution | idle | host sync | graph | prefill share | supported by trace |
|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---|
| 6 | 6/6 | 33.9 | 147.0 | n/a | n/a | n/a | n/a | packed cross-sequence | 0.012 | 0.720 | 1.000 | 0.080 | host_sync |

## Pattern: decode

| L | done/req | tok/s wall | tok/s decode-active | eff (wall) | eff (decode-active) | per-session retention | TTFT x | execution | idle | host sync | graph | prefill share | supported by trace |
|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---|
| 6 | 6/6 | 50.5 | 103.8 | n/a | n/a | n/a | n/a | packed cross-sequence | 0.012 | 0.720 | 1.000 | 0.080 | host_sync |

