# Campaign G gl-trace-mtp2-up critical-path decomposition (diagnostic_only)

Evidence label: **diagnostic_only**. Verdict: **no_removal_recommended**. no synchronization removal is recommended: a sync may wait on useful GPU work, and its correctness role is not established by a trace.

1707 iterations, analyzed interval 4311.153 ms, GPU busy 4070.334 ms, host sync (union) 3107.941 ms (0.7209 of the interval); 0.9890 of the sync union overlaps GPU execution.

Method: interval intersections per iteration on the union of kernel intervals G and the union of sync spans S; no durations are added; extension is a bound. Lag 50.0 us; iterations: GPU busy periods split at 200.0 us idle.

| class | ms | share of analyzed interval | definition |
|---|---:|---:|---|
| overlap | 3073.776 | 0.7130 | host sync time while the GPU executes: S intersect G |
| exposed | 34.165 | 0.0079 | host sync time with no GPU work running: S minus G |
| dependency | 98.147 | 0.0228 | sync spans that resolve a dependency (D2H copy in or just after the span, or same-stream consumer launch): union of those spans |
| blocked | 30.455 | 0.0071 | GPU idle inside a non-dependency sync span with a launch issued right after it returns |
| host_scheduling | 121.229 | 0.0281 | GPU idle outside syncs before a kernel whose launch call began after the GPU went idle |
| extension_upper | 155.394 | 0.0360 | exposed + host_scheduling: upper bound of critical-path extension |
| extension_lower | 151.685 | 0.0352 | blocked + host_scheduling: lower bound of critical-path extension |

Classes overlap, by design, only as stated: overlap + exposed = the sync union; blocked is inside exposed; host_scheduling is outside every sync span.

| call | spans | union ms | overlapping GPU ms | exposed ms |
|---|---:|---:|---:|---:|
| cudaDeviceSynchronize_v3020 | 1 | 0.019 | 0.000 | 0.019 |
| cudaEventSynchronize_v3020 | 22 | 4.345 | 3.946 | 0.399 |
| cudaStreamSynchronize_v3020 | 1369 | 3090.179 | 3057.849 | 32.330 |
| sync1 | 102 | 4.434 | 3.935 | 0.500 |
| sync2 | 23016 | 3098.895 | 3066.316 | 32.579 |
| sync4 | 1 | 0.016 | 0.000 | 0.016 |

Candidates for the causal on/off test (thresholds {'extension_upper_share': 0.05, 'blocked_share': 0.02}): none.

Why not quantitative: server returncode -9 (not 0); server was killed after the stop grace; no matched unprofiled and profiled rates: the slowdown is unknown.

