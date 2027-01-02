| Groups | Output t/s | Change | Interactive TTFT p95 | Completion p95 | Background p95 | Dispatch p95 all | Streaming p95 interactive |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0 | 2740.1 | +0.00% | 1.570 | 3.933 | 4.332 | 2.766 | 2.682 |
| 1 | 2760.7 | +0.75% | 1.512 | 3.855 | 4.249 | 2.760 | 2.656 |
| 3 | 2721.5 | -0.68% | 1.595 | 3.939 | 4.407 | 2.736 | 2.662 |

| Groups | Gap p95 ms | Longest gap per request p95 ms | Gaps >50 ms per run | Background refill TTFT p95 ms after dispatch |
|---|---:|---:|---:|---:|
| 0 | 55.36 | 108.43 | 342.0 | 104.7 |
| 1 | 54.79 | 121.53 | 320.5 | 83.6 |
| 3 | 55.37 | 144.70 | 343.5 | 95.4 |

| Groups | Order | Output t/s | Interactive completion p95 | Longest gap p95 ms |
|---|---|---:|---:|---:|
| 0 | forward | 2729.4 | 3.995 | 95.71 |
| 0 | reverse | 2750.9 | 3.881 | 108.43 |
| 1 | forward | 2771.7 | 3.855 | 83.63 |
| 1 | reverse | 2749.9 | 3.852 | 121.53 |
| 3 | forward | 2740.5 | 3.823 | 144.70 |
| 3 | reverse | 2702.7 | 3.941 | 112.15 |

| Groups | Held | Progress | Finished | Budget | Hold p50 / p95 ms | Background refill first p95 ms from reservation |
|---|---:|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 0 | 0.0 / 0.0 | 104.7 |
| 1 | 120 | 115 | 4 | 1 | 18.0 / 54.3 | 126.3 |
| 3 | 120 | 65 | 16 | 39 | 65.1 / 95.0 | 175.7 |
