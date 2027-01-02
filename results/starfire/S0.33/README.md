# STARFIRE S0.33 • 29 December 2026

**Keep installed PHX FP8H.** The resident MoE specialization is worth retaining for further tests. The warmed benefit is small, particularly at long context. No new binary was deployed.

## Aggregate decode tokens per second

| Streams | Stock | S0.32 | S0.33 | vs stock | vs S0.32 |
|---:|---:|---:|---:|---:|---:|
| 1 | 593.27 | 593.34 | 593.94 | +0.11% | +0.10% |
| 4 | 790.33 | 795.29 | 797.58 | +0.92% | +0.29% |
| 8 | 999.22 | 988.56 | 1007.85 | +0.86% | +1.95% |
| 16 | 1163.98 | 1169.04 | 1176.21 | +1.05% | +0.61% |
| Pooled | 1020.21 | 1020.39 | 1029.61 | +0.92% | +0.90% |

Each arm processed 29,755,392 measured input tokens and produced 75,392 tokens in 406 sequences. All output IDs matched across builds. The decode timer includes 75,336 tokens per build. One token emitted during admission in each of 56 waves is excluded. Pooled decode fell from 73.843 to 73.169 seconds. Including prompt processing, measured wall time fell from 1248.111 to 1245.003 seconds (0.25%). This is a synthetic greedy replay, with no general accuracy claim. Natural EOS shortens some responses. Each stream count sees a different mix of tasks, so the 256K solo rate above the multi-stream rates is not a same-work scaling comparison.

## Interpretation

Instrumented slot-zero verification at 1, 4, 8 and 16 streams took 5.01, 8.71, 10.56 and 13.62 ms per window on the warm baseline. With detailed profiling enabled at 16, expert gate/up and down took 3.362 and 1.728 ms out of 11.927 ms of accounted GPU stages (42.7%). This motivated direct tile addressing and a narrower producer arrangement. The early mixed screen favored slim over the other new variants but did not beat S0.32. The larger sweep used a fixed prompt lane and all experts resident, with three 1K warmup waves per process.

S0.33 won 25 of 28 paired cells over stock and 26 over S0.32. It won both individual repeats in 17 and 19 cells respectively. S0.33's median absolute repeat-to-repeat change was 1.41%, larger than either median cell gain (about 0.73%). These are descriptive results from two measurements per cell in one process. At 256K the stock / S0.32 / S0.33 rates were 523.7 / 518.4 / 521.3, 431.6 / 430.9 / 431.3, 476.9 / 471.8 / 479.0 and 489.1 / 492.8 / 493.1. The largest relative gain over stock came at 16 streams and 1K (+5.54%).

Stock captured 30 batch graphs during measured waves, each adaptive arm 5. Including other captures the counts are 46, 13, 13. S0.32 and S0.33 offered and accepted exactly the same number of drafts (65,841 and 50,021) over 26,194 summed slot windows. S0.33's gain over S0.32 therefore cannot be explained by fewer drafts, windows or captures. This comparison does not isolate the two kernel changes from each other.

## Reproduction and evidence

Read METHOD.md first. The main table and individual waves are in matrix.csv. Run python3 -B analyze.py, report.py and audit.py separately from this directory. See profile.txt, screen.txt, parity.log, repeat.txt, results.txt and per-arm JSONL, engine logs, arguments, flags and binary digests. Apply foxfire-s033.patch to ../S0.14/base, then the incremental patches from ../S0.34 and ../S0.35 if needed. All three patches were applied in order to a fresh copy and the resulting source, tests and includes compared with the experimental build tree.

A driver memory error in early stock testing triggered automatic recovery before the main sweep. The second window remained continuous through the full campaign. The constrained side runs in fallback/ do not qualify for the primary comparison. When available memory increased, all arms were restarted from stock with 16 slots and all 10,240 experts resident.

## Restoration

First guard interval 11:33:56–11:46:18 PST, interrupted by a driver memory allocation fault. The second guard started at 11:50:40 PST, with the finish signal at 13:30:15. The guard exited cleanly. No NVIDIA Xid during either interval. See restored.txt and smoke.txt for production checks, including installed binary digest, empty drop-ins and released GPU lock.
