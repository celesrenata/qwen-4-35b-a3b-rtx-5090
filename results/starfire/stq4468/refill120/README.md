# STARFIRE continuous batching on RTX 5090

**Use immediate refill for queued coding jobs.** Keep a separate latency target for interactive work. The [client driver](refill.py) resubmits on each slot completion through Basalt's existing continuous batching support. Production scheduling is unchanged.

| Clients | Verification | Wave output t/s | Refill output t/s | Change |
|---:|---|---:|---:|---:|
| 4 | Fixed 8 | 1,407.9 | 1,683.6 | +19.58% |
| 4 | Adaptive 8–16 | 1,371.9 | 1,725.6 | +25.78% |
| 16 | Fixed 8 | 2,385.0 | 2,654.1 | +11.28% |
| 16 | Adaptive 8–16 | 2,363.5 | 2,716.6 | +14.94% |

Refill improved throughput in both orders for both policies. With refill, adaptive width added 2.5% at four clients and 2.4% at sixteen over fixed 8. Treat that smaller difference as preliminary given two runs per cell.

At 16 clients with adaptive width, mean admitted requests rose from 10.07 to 14.96. The 128-request backlog cleared in 12.06 seconds versus 13.86. Median time to first token fell from 350 to 172 ms. Individual requests competed with more ongoing work. Median fresh-code latency rose from 1.56 to 2.10 seconds and overall p95 after dispatch went from 1.77 to 2.86 seconds. A useful next test is to bound concurrency for interactive requests while backfilling only the remaining slots.

All 1,280 timed completions (327,680 generated tokens) matched the prior frozen outputs. This verifies parity on repeated short synthetic coding prompts at 4,096 context. No long-context or live service improvement is established.

[Full timing tables](RESULTS.md) · [Method and upstream review](METHOD.md) · [Offline verification](verify.sh) · [Service check](after.json)
