# Shared N64 throughput under matched clocks

**A small gain reproduced under controlled low clocks.** Across 16 fresh processes handling 16 concurrent coding clients, the shared N64 path generated 1376.61 tokens/s versus 1374.03 for the 45% cumulative-confidence baseline. This is +0.1875%, with a model-dependent approximate 95% interval of +0.081% to +0.294% from four balanced blocks. The candidate won all four blocks and seven of eight adjacent pairs. All 2,048 timed requests matched the frozen greedy token IDs.

| Metric | Baseline | Shared N64 |
|---|---:|---:|
| Average SM clock | 1206.87 MHz | 1206.94 MHz |
| Memory clock | 13801 MHz | 13801 MHz |
| Fresh-code first token p95 | 10.844 s | 10.806 s |
| Fresh-code completion p95 | 14.944 s | 14.920 s |
| All completion p95 | 15.336 s | 15.287 s |

The 1230 MHz lock request gave 1200–1215 MHz during timed generation. All 3,807 samples were free of the monitored power and thermal flags. The difference in average SM clocks was 0.0054%. Even assuming linear clock scaling, the estimated throughput gain is +0.182%. The last block gained only 0.089%. The last two wide processes differed from the first baseline in per-request draft counts on 7 and 33 requests respectively. All runs are included.

This supports retaining the shared-kernel optimization for STARFIRE experiments. Normal boost performance remains less certain. The [previous boost study](../shared120/README.md) averaged +0.146% with conflicting block results. The controlled run operates far below boost and changes queueing, so its absolute rates and latencies should not be extrapolated to production. No deployment changes.

[Clock samples and block results](CLOCKS.md) · [Throughput and latency](RESULTS.md) · [Method and calibration](METHOD.md) · [Shared kernel patch](../shared120/wide.patch) · [FOXFIRE after the job](after.json)
