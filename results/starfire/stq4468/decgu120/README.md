# STARFIRE SM120 decode gate/up

**Retain the 45% cumulative-confidence baseline.** The [64-word specialization](static64.patch) is the best follow-up candidate. Its 0.20% throughput gain was smaller than the baseline’s 0.54% change between process orders. It tied to within 0.1 token/s in forward order and gained 11.5 tokens/s in reverse. No production changes.

| 16-client priority | Mixed output tokens/s | Fresh-code first token p95 | Fresh-code completion p95 |
|---|---:|---:|---:|
| Joint 0.45 | 2763.0 | 1.448 s | 4.015 s |
| Shape only | 2760.9 | 1.463 s | 4.037 s |
| Shape + static N64 wide | 2768.7 | 1.448 s | 4.001 s |

All 768 timed and 384 diagnostic completions matched the frozen greedy reference. Each timed run offered 31,020 draft tokens and rejected 5,055. The [separate traces](GPU.md) show gate/up falling from 116.50 to 113.22 µs per band launch, while down rose from 91.13 to 93.19 µs. Across the entire profiled process this amounts to 79 ms less gate/up and 47 ms more down. The launch mix differs slightly and kernel durations can overlap. These are observations from one profile per build, insufficient to establish causality.

The next experiment with a reasonable chance of isolating the gate/up gain is to keep the original four-warp down object byte-identical, route gate/up to a separate compilation unit and replay matched expert group sizes. The potential whole-workload gain from the observed gate/up delta alone is modest. Simply repeating the dimension-only experiment looks unlikely to help.

[Timing tables](RESULTS.md) · [Method and upstream review](METHOD.md) · [Replay](replay.txt) · [FOXFIRE after the run](after.json)
