# STARFIRE · speculative coding and concurrent inference

Use eight verification rows for mixed coding traffic. Sixteen rows are promising for repeated code and structured copies. The tested configuration uses `--drafter dflash2 --suffix-draft 3 --spec 14` on the pinned STQ engine. It retains the eight-row neural block. Production FOXFIRE was restored unchanged after testing.

## Measured throughput

Aggregate output tokens per second including prompt processing. All rows used the same 256-token limit. Each setting was measured twice in opposite orders.

| Clients | Coding 8 | Coding 12 | Coding 16 | Copy 8 | Copy 12 | Copy 16 | Copy gain 16 vs 8 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 595.0 | 602.1 | 610.4 | 1,216.3 | 1,353.7 | 1,559.6 | +28.23% |
| 4 | 1,175.7 | 1,135.7 | 1,136.2 | 2,130.4 | 2,473.2 | 2,550.7 | +19.73% |
| 16 | 2,389.8 | 2,399.0 | 2,384.1 | 3,034.5 | 3,158.0 | 3,243.4 | +6.89% |

The 16-row configuration accepted 9,818 of 9,898 proposals beyond row eight on the copy task and 0 of 176 on general coding. Solo copy decode alone rose from 1,488.0 to 2,015.9 tokens/s. Solo general coding decode rose from 643.2 to 647.9 tokens/s. The larger end-to-end change on solo general coding includes lower first-token latency. At four clients general coding lost 3.36%.

All 528 timed completions across the three widths matched their corresponding greedy token sequences at the same concurrency. This covers 135,168 generated tokens including repeats. The test uses 4,096 context and fully resident experts. Longer prompts and mixed live workloads need separate validation.

The next experiment should compare selective widening on long, reliable suffix matches against a fixed width on mixed requests, with time to first token and verification cost included. General coding rarely reached row nine, so increasing maximum width alone is unlikely to improve it.

[All results](RESULTS.md) · [Acceptance by position](WINDOWS.md) · [Method and upstream review](METHOD.md) · [Restoration evidence](after.json)
