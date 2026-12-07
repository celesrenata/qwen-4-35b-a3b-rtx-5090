# GRIDLOCK critical-path decomposition

Evidence label: **diagnostic_only**. Verdict: **no_removal_recommended**. no synchronization removal is recommended: a sync may wait on useful GPU work, and its correctness role is not established by a trace.

6 iterations, analyzed interval 1.088 ms, GPU busy 1.088 ms, host sync (union) 0.864 ms (0.7941 of the interval); 1.0000 of the sync union overlaps GPU execution.

Method: interval intersections per iteration on the union of kernel intervals G and the union of sync spans S; no durations are added; extension is a bound. Lag 50.0 us; iterations: GPU busy periods split at 200.0 us idle.

| class | ms | share of analyzed interval | definition |
|---|---:|---:|---|
| overlap | 0.864 | 0.7941 | host sync time while the GPU executes: S intersect G |
| exposed | 0.000 | 0.0000 | host sync time with no GPU work running: S minus G |
| dependency | 0.221 | 0.2036 | sync spans that resolve a dependency (D2H copy in or just after the span, or same-stream consumer launch): union of those spans |
| blocked | 0.000 | 0.0000 | GPU idle inside a non-dependency sync span with a launch issued right after it returns |
| host_scheduling | 0.000 | 0.0000 | GPU idle outside syncs before a kernel whose launch call began after the GPU went idle |
| extension_upper | 0.000 | 0.0000 | exposed + host_scheduling: upper bound of critical-path extension |
| extension_lower | 0.000 | 0.0000 | blocked + host_scheduling: lower bound of critical-path extension |

Classes overlap, by design, only as stated: overlap + exposed = the sync union; blocked is inside exposed; host_scheduling is outside every sync span.

| call | spans | union ms | overlapping GPU ms | exposed ms |
|---|---:|---:|---:|---:|
| cudaEventSynchronize_v3020 | 2 | 0.221 | 0.221 | 0.000 |
| cudaStreamSynchronize_v3020 | 3 | 0.640 | 0.640 | 0.000 |
| sync1 | 2 | 0.221 | 0.221 | 0.000 |
| sync2 | 6 | 0.642 | 0.642 | 0.000 |

Candidates for the causal on/off test (thresholds {'extension_upper_share': 0.05, 'blocked_share': 0.02}): none.

Why not quantitative: no matched unprofiled and profiled rates: the slowdown is unknown.

