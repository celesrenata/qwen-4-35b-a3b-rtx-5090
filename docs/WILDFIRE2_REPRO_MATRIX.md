# WILDFIRE II section 3: Campaign G versus H concurrency discrepancy
CPU only. Figures: `results/wildfire/wildfire2/repro-matrix-offline.json` (`tools/wildfire/wildfire2_matrix.py`, canonical accounting, server committed tokens over the server's decode interval, valid bursts only). Plan: `results/wildfire/wildfire2/plan-a-cells.json` (`tools/wildfire/gen_wildfire2_a.py`).
## What the existing evidence shows (speculation off, 512 new tokens, barrier bursts)
| cell | sessions | output tok/s | input tok/s | per-session tok/s | mean active decodes | latency e2e s | validated tokens/burst |
|---|---:|---:|---:|---:|---:|---:|---:|
| G, UP, nvfp4 KV, ctx 16384 | 1 / 2 / 4 / 6 | 312.3 / 81.4 / 82.0 / 82.1 | 250 / 250 / 278 / 273 | 312 / 40.5 / 20.2 / 13.5 | 1.0 / 2.0 / 4.0 / 6.0 | 6.1 / 12.6 / 25.0 / 37.5 | 512 / 1024 / 2048 / 3072 |
| H, UPGL (instrumentation off), fp16 KV, ctx 8192 | 1 / 2 / 4 | 302.2 / 461.2 / 685.3 | 250 / 292 / 308 | 302 / 231 / 173 | 1.0 / 2.0 / 4.0 | 5.7 / 2.5 / 3.5 | 512 / 1024 / 2048 |
| H, UPGL (host events), level 6 (H-08, 1 of 3 bursts valid) | 6 | 846.6 | 290 | 141 | 6.0 | 3.9 | 3072 |
Input tok/s is prompt tokens over the union of the server's prefill intervals (50-token prompts, ttft 0.2 to 1.0 s): prefill is not the difference. The level 1 latency is the median of two bursts, the first of which includes cold initialization (Campaign G: 10.3 s and 1.8 s).
## Attribution from existing evidence
| candidate | verdict | evidence |
|---|---|---|
| measurement accounting | eliminated | the G plateau survives the canonical accounting (81.4 at 2 sessions with 2.0 active decodes, per-session server rate 40.5 tok/s); sustained G windows are within 4% of canonical |
| workload composition | eliminated for tokens, one string differs | G and H bursts have 50 prompt tokens, 512 generated, finish `length`, 1024 validated tokens at 2 sessions; only the prompt subject (`harbour i`) rotates in G by repeat |
| arrival schedule | eliminated | both are barrier-synchronized bursts, 2 s gap, same seed |
| overlap | eliminated | mean active decodes equals the nominal level in every valid burst of both campaigns (0.99 and 0.84 to 0.89 overlap) |
| scheduling (packed versus serialized) | not distinguishing | G traces at level 6 and H events at 2 or more sessions both show one packed target call per iteration; G has no scheduler events and no trace below level 6 |
| engine | unlikely, untested | UPGL is UP plus env-gated patches 0012 to 0018 (`patches/basalt/series.upstream-gridlock`); H-01 shows instrumentation-off versus on within 0.04%; no UP versus UPGL concurrency comparison exists |
| configuration step (KV precision and context) | leading, untested | the frozen cells differ in exactly three values: engine binary, `--kv` (nvfp4 versus fp16) and `--max-context` (16384 versus 8192); every plateau cell (F-06, G GL-A/B/C) is nvfp4/16384 and every scaling cell (H) is fp16/8192; single-session nvfp4 versus fp16 is within noise (H-06) |
The plateau is a collapse at the first overlap (2 sessions: 0.26 of one session) followed by a constant aggregate, i.e. a per-token cost that grows linearly with sessions (12.2 ms per token at 2, 4 and 6 sessions against 3.2 ms alone), with the GPU 98% busy and graphs in use at level 6. H at 2 sessions costs 2.2 ms per token.
## Matrix
Crossed cells at one configuration (fp16 KV, ctx 8192, spec off, `--prefill 256`, max-running 6, same residency, seed, 512 budget, accounting and boundaries), concurrency 1 and 2 first:
| | UP 91d60ed1 | UPGL 19c488ac, instrumentation off |
|---|---|---|
| G workload | M3 NEW, priority 1 | M4 NEW |
| H workload | M2 NEW | M0 existing (H-04 off arm), not rerun |
Existing G x UP (nvfp4, 16384) is the anchor, not a cell of the crossed matrix, because reusing it would change KV and context between rows. Not run: MTP arms (speculation is held off), H x UPGL at nvfp4/16384 (A3 splits the configuration step on the G x UP row only if needed). Stages: A1 = 3 cells at levels 1 and 2 (mandatory), A2 = levels 1, 4, 6 (conditional), A3 = G x UP at nvfp4/8192 and fp16/16384 (conditional). Decision thresholds and the reading of every outcome are in the plan (`rules`, written before any run).
