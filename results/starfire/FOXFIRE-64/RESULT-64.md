# FOXFIRE 64 | December 30, 2026

All 14 stages exited successfully. Both 12 × 1,048,576 profiles passed the capacity gate with 12,582,816 tokens held, 12 simultaneous decoders, every capacity answer correct, 24,576 hot cells and all 10,240 routed experts resident. Performance values below are single runs on the RTX 5090.

| Test | Compact retrieval | Raw |
|---|---:|---:|
| Aggregate decode during capacity overlap, tokens/s | 686.49 | 679.19 |
| Cold prefill at 1M target, tokens/s | 16,824 | 16,905.1 |
| Speculative decode, 1 stream, tokens/s | 457.7 | 467.1 |
| Speculative decode, 12 streams, tokens/s | 1,712 | 1,743 |
| Native decode, 12 streams, tokens/s | 1,468.7 | 1,493.4 |
| Ticket fields | 18/18 | 18/18 |
| Concurrent long-context needles | 36/36 | 30/36 |
| Replayed prompts | 6/6 | 4/6 |
| Cold and warm pairs | 12/12 | 12/12 |
| Shorter requests | 12/12 | 10/12 |
| Surviving requests after cancellation | 30/30 | 28/30 |
| Reused slots | 6/6 | 5/6 |

Compact retrieval scored 102/102 across concurrency and cancellation, raw 89/102. These counts include repeated prompts and short requests. No cross-session matches or request errors were recorded in those verdicts. Compact retrieval assists the model. The raw column measures unassisted behavior. Neither score establishes general accuracy.

GPU peak 81.64 °C, CPU Tctl peak 82.375 °C, hottest CCD 87 °C. Minimum free VRAM 1178 MiB and available host RAM 22069 MiB. Zero cooldowns, so live pause accounting remains untested in this run.

Worker ran 09:21:38–11:16:20 Pacific. Original 16 × 262,144 production command verified by hash and streaming HTTP 200 OK stop through DONE. No promotion. See summary.json, runs/*/result.json, health.csv, guard.log and restored.txt.
