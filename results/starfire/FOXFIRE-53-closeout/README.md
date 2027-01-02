# FOXFIRE 53 prewarming decision · 2026-12-29

Keep the current production configuration. Close the prewarming experiment without deploying the adaptive selector. The fixed and adaptive arms both used the experimental engine with 12 slots, prefill 4096 and prompt caching disabled. This comparison cannot establish a gain over the deployed 16-slot engine or qualify long-context accuracy.

Across four paired launches per arm the selector reduced late batch captures from six to two every time. Widths 30 and 34 still required capture. Both lists used 30 graphs and about 152 MiB. The first four-stream warmup wave finished 49.4 ms sooner on average and improved in every pair. This measures batch completion, not first-token latency. The eight-stream warmup improved by 6.6 ms on average with mixed signs.

| Timed streams | Fixed tok/s | Adaptive tok/s | Decode change | Elapsed change |
|---|---:|---:|---:|---:|
| 4 | 846.52 | 849.12 | +0.31% | +0.22% |
| 8 | 1327.86 | 1337.61 | +0.73% | −0.41% |
| Combined | 1116.36 | 1122.46 | +0.55% | −0.10% |

Combined decode slowed in two pairs and improved in two. Total timed savings were 153 ms over roughly 157 seconds. Treat the result as a warmup optimization only. If revisited, freeze the selector before measuring a fresh workload with production concurrency and caching.

Run `python3 -B audit.py` here to reproduce audit.txt from the unmodified sibling campaign. All 84 reference sequences matched across seven repeats including warmups. The live probe in live.txt checked the original wrapper and engine argument hashes, model readiness and streamed reply using the campaign verify.py from its own directory.
