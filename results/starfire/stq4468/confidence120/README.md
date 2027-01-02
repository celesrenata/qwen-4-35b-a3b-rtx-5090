# STARFIRE confidence-aware stopping

**Keep joint 0.45 as an opt-in throughput candidate.** The previous 16-slot priority setup remains the latency control. The new rule stops before a neural proposal would push cumulative confidence below 45%. It improved throughput in both process orders and reduced fresh-code first-token p95 by 206 ms. Fresh-code completion p95 barely moved.

| Rule | Mixed output t/s | Fresh-code acceptance | First token p95 | Completion p95 |
|---|---:|---:|---:|---:|
| Adaptive 8–16 baseline | 2,719.1 | 66.46% | 1.660 s | 4.021 s |
| Joint 0.45 | 2,765.6 | 76.11% | 1.454 s | 4.016 s |
| Individual 0.60 after two | 2,727.3 | 70.01% | 1.652 s | 4.011 s |

The joint rule removed 39.5% of rejected fresh-code proposals and 10.4% of verified fresh-code rows. It also required 6.3% more fresh-code windows. Held-out Rust and Go acceptance increased from 58.98% to 69.52%, yet their p95 after dispatch increased from 3.201 to 3.329 seconds. The earlier target of two seconds after dispatch across all work remains open at 2.766 seconds. The next useful comparison is to protect early draft positions when predicted row savings would cost another verification round, using additional independent coding tasks to test generalization.

All 768 timed completions matched the frozen reference tokens. This experiment used four repeated coding templates, 4,096 context and two process orders. It tests greedy parity and performance, leaving live traffic and long-context behavior unqualified. No deployment changes.

[Results by task and order](RESULTS.md) · [Incremental patch](confidence.patch) · [Replay, upstream review and reproduction](METHOD.md) · [FOXFIRE recovery](after.json)
