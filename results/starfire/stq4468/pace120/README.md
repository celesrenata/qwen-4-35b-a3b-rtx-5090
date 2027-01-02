# STARFIRE decode-aware prefill pacing

**Retain immediate 16-slot priority refill.** In the matched GPU comparison the one-group delay improved interactive completion p95 by 78 ms. The throughput difference changed sign between orders. The p95 of each interactive request's longest streaming gap worsened by 13 ms. A three-group delay lost throughput and further increased stalls.

| Wait for interactive output | Output t/s | First token p95 | Completion p95 | Longest gap p95 |
|---|---:|---:|---:|---:|
| Immediate | 2,740.1 | 1.570 s | 3.933 s | 108.43 ms |
| One group | 2,760.7 | 1.512 s | 3.855 s | 121.53 ms |
| Three groups | 2,721.5 | 1.595 s | 3.939 s | 144.70 ms |

Both latencies above include queue time for fresh coding. With one group, 115 of 120 background holds ended on observed decode progress. Median delay was 18 ms. The p95 from reserving a background refill slot to its first token rose from 105 to 126 ms. All 768 timed completions in this comparison exactly matched frozen reference IDs.

A separate [engine experiment](rejected/pace.patch) failed parity on 26 edits and stopped before the larger cutoff. Do not deploy it. The [client-side experiment](controlled.py) retains the original engine computation. No production scheduler changes were made.

The two-second goal for p95 after dispatch remains out of reach here. Even with one group, interactive streaming alone took 2.656 seconds at p95. Further fixed delays have low expected benefit. A more useful next experiment would measure the cost of each draft and verification window for fresh code under contention. Long-prompt concurrent reading is a separate, untested case.

[Timing and order details](RESULTS.md) · [Method, replay and upstream review](METHOD.md) · [Verification](verify.sh) · [Recovery](after.json)
