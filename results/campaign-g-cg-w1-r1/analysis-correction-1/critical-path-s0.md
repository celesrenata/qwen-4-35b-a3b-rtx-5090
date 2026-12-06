# Campaign G gl-trace-s0-up critical-path decomposition (diagnostic_only)

Evidence label: **diagnostic_only**. Verdict: **no_removal_recommended**. no synchronization removal is recommended: a sync may wait on useful GPU work, and its correctness role is not established by a trace.

5123 iterations, analyzed interval 30527.327 ms, GPU busy 28352.257 ms, host sync (union) 9004.757 ms (0.2950 of the interval); 0.9827 of the sync union overlaps GPU execution.

Method: interval intersections per iteration on the union of kernel intervals G and the union of sync spans S; no durations are added; extension is a bound. Lag 50.0 us; iterations: GPU busy periods split at 200.0 us idle.

| class | ms | share of analyzed interval | definition |
|---|---:|---:|---|
| overlap | 8848.966 | 0.2899 | host sync time while the GPU executes: S intersect G |
| exposed | 155.792 | 0.0051 | host sync time with no GPU work running: S minus G |
| dependency | 2081.947 | 0.0682 | sync spans that resolve a dependency (D2H copy in or just after the span, or same-stream consumer launch): union of those spans |
| blocked | 88.762 | 0.0029 | GPU idle inside a non-dependency sync span with a launch issued right after it returns |
| host_scheduling | 781.702 | 0.0256 | GPU idle outside syncs before a kernel whose launch call began after the GPU went idle |
| extension_upper | 937.494 | 0.0307 | exposed + host_scheduling: upper bound of critical-path extension |
| extension_lower | 870.464 | 0.0285 | blocked + host_scheduling: lower bound of critical-path extension |

Classes overlap, by design, only as stated: overlap + exposed = the sync union; blocked is inside exposed; host_scheduling is outside every sync span.

| call | spans | union ms | overlapping GPU ms | exposed ms |
|---|---:|---:|---:|---:|
| cudaDeviceSynchronize_v3020 | 6 | 0.076 | 0.000 | 0.076 |
| cudaEventSynchronize_v3020 | 2214 | 441.078 | 417.189 | 23.889 |
| cudaStreamSynchronize_v3020 | 8700 | 8526.162 | 8404.634 | 121.529 |
| sync1 | 2374 | 439.649 | 415.919 | 23.730 |
| sync2 | 63334 | 8557.029 | 8429.522 | 127.506 |
| sync4 | 6 | 0.066 | 0.000 | 0.066 |

Candidates for the causal on/off test (thresholds {'extension_upper_share': 0.05, 'blocked_share': 0.02}): none.

Why not quantitative: server returncode -9 (not 0); server was killed after the stop grace; no matched unprofiled and profiled rates: the slowdown is unknown.

