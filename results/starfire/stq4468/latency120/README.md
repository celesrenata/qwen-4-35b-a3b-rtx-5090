# STARFIRE latency-aware refill

**Use 16 active slots with bounded priority for this bursty coding workload when interactive response matters most.** Keep FIFO when background turnaround carries equal weight. This change lives in the [experimental client](controlled.py). FOXFIRE's scheduler and weights are unchanged.

At 16 slots the [priority rule](policy.py) cut interactive p95 time to first token from 2.687 to 1.608 seconds and completion p95 from 4.976 to 4.004 seconds, including queue wait. Throughput changed by −0.08% to 2,724 output tokens/s. Background completion p95 rose from 3.329 to 4.417 seconds. The direction of both latency effects held in both orders.

Priority improved queue placement. The median interactive wait saving was 900 ms. Median paired time after dispatch actually grew by 12 ms. All 128 interactive requests received their first token within two seconds, but only 19 finished within that time from arrival. Reducing the cap to 14 preserved 2,635 tokens/s and lowered all-request p95 after dispatch from 2.780 to 2.510 seconds. It also increased interactive time to first token at p95 to 1.923 seconds.

The earlier target of 2,600 or more tokens/s with all-request p95 under two seconds after dispatch remains open. Further admission reordering alone looks unlikely to close it. At 16 slots, even the interactive interval from first token to completion had a p95 of 2.698 seconds. The next test should measure whether reducing decode contention during active interactive streams improves this interval while preserving throughput.

The workload marks fresh coding as interactive and edits and repetition as background. It uses 32 requests at startup, then 16 every 1.4 seconds for six more bursts. Results apply to repeated 256-token greedy generations at 4,096 context. Real arrival patterns, long prompts and HTTP overhead could change the choice of cap.

[All caps and paired orders](RESULTS.md) · [Per-request savings](PAIRED.md) · [Two-second targets](TARGETS.md) · [Method and upstream review](METHOD.md) · [Offline checks](verify.sh) · [FOXFIRE recovery](after.json)
