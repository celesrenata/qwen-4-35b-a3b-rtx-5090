# GRIDLOCK cell gl-trace-s0-up

Cause is never inferred from throughput. `unobserved` means no trace exists at that level.

## Pattern: arrival

| L | done/req | tok/s wall | tok/s decode-active | eff (wall) | eff (decode-active) | per-session retention | TTFT x | execution | idle | host sync | graph | prefill share | supported by trace |
|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---|
| 6 | 6/6 | 25.1 | 68.8 | n/a | n/a | n/a | n/a | packed cross-sequence | 0.017 | 0.295 | 1.000 | 0.191 | host_sync |

## Pattern: decode

| L | done/req | tok/s wall | tok/s decode-active | eff (wall) | eff (decode-active) | per-session retention | TTFT x | execution | idle | host sync | graph | prefill share | supported by trace |
|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---|
| 6 | 6/6 | 29.5 | 53.9 | n/a | n/a | n/a | n/a | packed cross-sequence | 0.017 | 0.295 | 1.000 | 0.191 | host_sync |

