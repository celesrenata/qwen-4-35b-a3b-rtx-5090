# GRIDLOCK critical-path decomposition

Evidence label: **diagnostic_only**. Verdict: **no_removal_recommended**. no synchronization removal is recommended: a sync may wait on useful GPU work, and its correctness role is not established by a trace.

231 iterations, analyzed interval 4379.373 ms, GPU busy 4093.505 ms, host sync (union) 4072.467 ms (0.9299 of the interval); 0.9778 of the sync union overlaps GPU execution.

Method: interval intersections per iteration on the union of kernel intervals G and the union of sync spans S; no durations are added; extension is a bound. Lag 50.0 us; iterations: GPU busy periods split at 200.0 us idle.

| class | ms | share of analyzed interval | definition |
|---|---:|---:|---|
| overlap | 3982.246 | 0.9093 | host sync time while the GPU executes: S intersect G |
| exposed | 90.221 | 0.0206 | host sync time with no GPU work running: S minus G |
| dependency | 2231.811 | 0.5096 | sync spans that resolve a dependency (D2H copy in or just after the span, or same-stream consumer launch): union of those spans |
| blocked | 30.138 | 0.0069 | GPU idle inside a non-dependency sync span with a launch issued right after it returns |
| host_scheduling | 63.213 | 0.0144 | GPU idle outside syncs before a kernel whose launch call began after the GPU went idle |
| extension_upper | 153.434 | 0.0350 | exposed + host_scheduling: upper bound of critical-path extension |
| extension_lower | 93.350 | 0.0213 | blocked + host_scheduling: lower bound of critical-path extension |

Classes overlap, by design, only as stated: overlap + exposed = the sync union; blocked is inside exposed; host_scheduling is outside every sync span.

| call | spans | union ms | overlapping GPU ms | exposed ms |
|---|---:|---:|---:|---:|
| cudaDeviceSynchronize_v3020 | 6 | 0.060 | 0.000 | 0.060 |
| cudaEventSynchronize_v3020 | 15 | 2.692 | 2.668 | 0.024 |
| cudaStreamSynchronize_v3020 | 1368 | 4064.661 | 3977.864 | 86.797 |
| sync1 | 1249 | 3.804 | 2.665 | 1.138 |
| sync2 | 5134 | 4067.486 | 3979.307 | 88.179 |
| sync4 | 6 | 0.047 | 0.000 | 0.047 |

Candidates for the causal on/off test (thresholds {'extension_upper_share': 0.05, 'blocked_share': 0.02}): none.

Why not quantitative: server.stdout has no `[server] stopped` line; no matched unprofiled and profiled rates: the slowdown is unknown.

