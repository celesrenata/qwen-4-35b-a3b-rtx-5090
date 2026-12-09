# Adaptive speculation: what the cost model says, measured
GPU queue job `20261209-034503-adaptive-spec`, raw `results/nightwatch/adaptive-spec/probe.json`. INTEGRATED engine, R0M-KV-MTP1207 pack, NVFP4 KV, FP32 indexer, `--max-running 6`, prefill chunk 16,384, greedy; two server processes (`--spec 0` and `--spec 4 --drafter mtp`), every prompt unique (nothing cached), one run per cell, so differences below about 0.1 s are noise. The prompts ask for a long answer; every cell generated exactly its `max_tokens`.

## Concurrency 1: request wall time, speculation 4 minus speculation 0 (seconds; negative = speculation wins)
| uncached prompt tokens | 64 new | 256 new | 1,024 new |
|---|---|---|---|
| 1,039 | -0.046 | -0.215 | -1.311 |
| 4,000 | +0.008 | -0.207 | -1.361 |
| 16,102 | +0.251 | +0.067 | -0.941 |
| 32,517 | +0.565 | +0.380 | -0.880 |
| 66,067 | +0.570 | +0.356 | -0.886 |
Over the 15 cells: always spec 0 31.7 s, always spec 4 28.1 s, the better of the two per cell 25.9 s (8 percent below always-spec-4, 18 percent below always-spec-0).

## The model the numbers fit
- Speculation saves about **1.28 to 1.33 ms per generated token** at one session (the 1,024-token rows at 1K and 4K prompts: 3.31 down to 2.0 ms per token).
- It costs a **priming time that grows with the uncached prompt**: 0.04 s at 1K, 0.09 to 0.13 s at 4K, 0.33 to 0.40 s at 16K, 0.65 to 0.71 s at 32K, and the same 0.65 to 0.69 s at 66K (about 20 us per uncached token up to the drafter's window, `--mtp-window` default 32,768 cells, then flat). The 0.65 s agrees with the earlier measurement of the drafter's prompt priming (0.62 to 0.65 s per 32K, `SERVING_PATH.md` section 5.3).
- Break-even output length at concurrency 1: priming / saving = about 46 (1K), 49 (4K), 290 (16K), 465 (32K) and 460 (66K) tokens. As a rule, **speculation on when the expected output is at least min(uncached, 32,768) / 64 tokens**. It picks the better mode in 13 of the 15 cells (for the MTP drafter; see the addendum for DFlash 2); the two it misses (4K/64 and 16K/256) differ by 0.008 s and 0.067 s.

## Concurrency (12 requests, 4,000-token prompts, 256 new each, closed loop)
| sessions | spec 0 aggregate | spec 4 aggregate | spec 4 vs spec 0 | mean latency spec 0 / spec 4 |
|---|---|---|---|---|
| 1 | 268 tok/s | 349 tok/s | +30 % | 0.95 / 0.73 s |
| 2 | 366 | 431 | +18 % | 1.40 / 1.18 s |
| 4 | 512 | 546 | +7 % | 2.00 / 1.86 s |
| 6 | 650 | 587 | -10 % | 2.36 / 2.58 s |
The gain shrinks as the batch fills the card and reverses at six sessions, as `CONVERGENCE_RESULTS.md` section 3.3 found for the old MTP. Using the same saving-versus-priming reading, the per-token saving falls from about 1.3 ms at one session to roughly 0.3 ms at four and below zero at six, which moves the break-even output length up with concurrency (about 300 tokens at 4K prompts and four sessions, never at six).

## Policy suggested by the data (not implemented)
Speculation on for a request if active sessions <= 4 and expected output tokens >= priming(uncached) / saving(sessions), with priming about 20 us times min(uncached, 32,768) and saving about 1.3, 0.8, 0.3 ms per token at 1, 2, 4 sessions; off otherwise. Expected output length comes from the request's `max_tokens` or a per-client history; it is the weakest input. For the coding-agent workload of `INTEGRATED_RESULTS.md` (prefill heavy, short answers) the rule turns speculation off for most requests, which is the "27 percent more tasks per GPU-hour with spec 0" finding, and keeps it on for long generations at small prompts.

## What is missing
1. **No per-request switch exists.** Speculation is a property of the engine process (`--spec`), and the drafter's prompt priming runs inside the prompt path. A policy needs the engine to skip priming (and use one-token windows) for a request that the policy turns off. That is an engine change in the serve admission, prefill (`prefill/draft_kv.cpp`) and verify paths; it is not made here and nothing in these measurements needed it. A cheaper step that needs no engine change: a router in front of two server processes is impossible on one card (VRAM), so the choice has to be made at process level (spec 0 for a prefill-heavy shift, spec 4 for a decode-heavy one).
2. One run per cell, one prompt text, one pack. The decision surface is a first fit, not a calibrated policy. Repeats and the actual coding-agent request mix are needed before the thresholds are trusted.
3. Priming above 32K uncached tokens saturates in this engine because of `--mtp-window`; with `--mtp-window 0` (unbounded) it would keep growing.

## Addendum (job `20261209-044448-adaptive-spec2`, `results/nightwatch/adaptive-spec2/`): the same probe with DFlash 2 in the comparison
Same engine and pack (MTP1207, whose `dflash2` section is the official one), same prompts, one server per mode: `--spec 0`, MTP depth 4 and 8, DFlash 2 depth 4 and 8; cells reduced to 1K, 16K and 32K uncached tokens by 64, 256 and 1,024 new. One run per cell.
Concurrency (12 requests, 4K prompt, 256 new each, aggregate tok/s, mean latency in s):
| mode | 1 session | 2 | 4 | 6 |
|---|---|---|---|---|
| spec 0 | 270 (0.95) | 366 (1.40) | 508 (2.01) | **647** (2.37) |
| MTP depth 4 | 346 (0.74) | 422 (1.20) | 545 (1.86) | 589 (2.57) |
| MTP depth 8 | 354 (0.72) | 420 (1.21) | 525 (1.91) | 577 (2.64) |
| DFlash 2 depth 4 | 389 (0.66) | 536 (0.95) | 731 (1.37) | 803 (1.85) |
| DFlash 2 depth 8 | 398 (0.64) | 554 (0.92) | 733 (1.37) | **818** (1.81) |
Concurrency 1, request wall time (s), uncached prompt about 1K, 16K, 32K tokens:
| mode | 1K / 64 new | 1K / 1,024 | 16K / 64 | 16K / 1,024 | 32K / 64 | 32K / 1,024 |
|---|---|---|---|---|---|---|
| spec 0 | 0.32 | 3.34 | 0.70 | 3.69 | 1.10 | 4.12 |
| MTP depth 8 | 0.27 | 1.90 | 0.94 | 2.51 | 1.64 | 2.95 |
| DFlash 2 depth 8 | 0.27 | 1.78 | 0.64 | 1.82 | 1.01 | 2.47 |
What changes in the reading above:
- **The priming penalty belongs to MTP, not to speculation as such.** With DFlash 2 a 64-token answer after a 32K prompt takes 1.01 s against 1.10 s without speculation; with MTP 1.64 s. DFlash 2 shows no measurable priming cost here, so the break-even rule min(uncached, 32,768)/64 applies to the MTP drafter only.
- **DFlash 2 keeps its lead through six sessions** (818 against 647 tok/s native, +26 percent; MTP is 11 percent below native at six sessions), so the "speculation off above four sessions" part of the policy is also MTP-specific. This probe's prompt asks for a long free-text analysis; the drafter matrix shows the opposite ranking on structured tool-call output (DFlash 2 28 percent below MTP1207 at depth 8, one session), so the choice of drafter follows the output type and not only the load.
- **Revised policy suggestion:** on this engine and these workloads the data favour DFlash 2 for free text and code at every load tested and every prompt length tested; MTP1207 at depth 8 where output is structured tool calls and load is at most four sessions; speculation off only for MTP at six sessions or for prefill-heavy short-answer requests under MTP. Both drafters live in one pack but the drafter is chosen per process (`--drafter`); a per-request choice, and priming skipped per request, need engine support that does not exist. Not measured: DFlash 2 on tool-call-heavy agent traffic at concurrency, its VRAM cost at six 260K sessions (the capacity probe ran MTP and native only), and repeat runs.
