# ASCEND-01: validated coding-agent tasks per GPU-hour, six arms

## Answer
**DFlash 2 beats the previous native R0M-KV record.** INTEGRATED R0M-KV with DFlash 2 (depth 8) validates 147 of 185 tasks at **1,481 / 1,484 / 1,478 tasks per GPU-hour** (three runs, mean 1,481). Native R0M-KV on the same harness measures **1,367 / 1,361 / 1,364** (mean 1,364), which reproduces the earlier record of 1,352 within 1.1 percent. DFlash 2 is +8.6 percent over this run's native arm and +9.5 percent over 1,352; the ranges of the two arms do not overlap (1,478 to 1,484 against 1,361 to 1,367). Depth 4 (1,476, one run) is no different from depth 8.
Both MTP drafters lose to native on this workload: old MTP depth 4 **1,085**, R0M-KV-MTP1207 depth 4 **1,094 / 1,090 / 1,092** (depth 8: 1,093), 20 percent below native. They are not within noise of it.
R0 (higher quality: 157 of 185 validated) is slower in every form: native **1,026**, R0 with MTP1207 depth 4 **1,011**, R0 with DFlash 2 depth 8 **1,052** (+2.5 percent, one run each). No R0 arm approaches R0M-KV native. R0M-KV's statistical quality is not a formal qualification pass and the gate v1/v2 FAIL verdicts are unchanged by this.

## Method
- Engine INTEGRATED (bin sha256 `430c8624…`, verified at the start of every job), `--max-context 149504 --max-running 6 --kv nvfp4 --greedy`, FP32 indexer, `--vram-reserve-mib 1024`, unchanged from the 1,352 record. Harness: the INTEGRATED coding-agent corpus (185 cases: 145 tool calls, 10 needle, 30 code edits; 151 at 32K, 34 at 128K), `inkbench` pass `6:full` (six concurrent closed-loop workers), `tools/ascend/inkbench_d.py` is that driver with one added `--drafter` argument. Grading and accounting are the unchanged `analyze.py` (the Inkling scorers; a task validates only when every item scores 1.0; throughput from the server's own `done` lines).
- Same semantic cases, same context occupancy, same output limits, same grading for every arm. Packs verified by sha256 in `/var/lib/foxfire/ascend-pack-hashes.txt` and re-hashed in each job (`pack.sha256`). Drafter evidence per arm is the server's own banner line (`drafter=dflash2 … spec=8` and so on) and `acc=`/`dl=` fields in its `done` lines; the speculation-off arms carry neither.
- Run order was fixed by the queue; the leading configurations (A, C depth 4, D depth 8) were run three times each.

| arm | runs | validated | tasks / GPU-h | wall s | tok/s (decode-active) | TTFT p50 / p95 s | latency p50 / p95 / p99 s | acceptance % | committed tokens per window | peak MiB / min free |
|---|---|---|---|---|---|---|---|---|---|---|
| A R0M-KV native | 3 | 147 | 1,367 / 1,361 / 1,364 | 387 | 186 | 1.1 / 5.1 | 5.5 / 44 / 152 | | | 29,365 / 2,806 |
| B R0M-KV old MTP d4 | 1 | 147 | 1,085 | 488 | 148 | 1.8 / 4.8 | 5.5 / 54 / 193 | 77 | 2.51 | 30,115 / 2,056 |
| C R0M-KV-MTP1207 d4 | 3 | 147 | 1,094 / 1,090 / 1,092 | 484 | 149 | 1.8 / 6.4 | 5.4 / 56 / 191 | 78 | 2.86 | 30,116 / 2,055 |
| C R0M-KV-MTP1207 d8 | 1 | 147 | 1,093 | 484 | 149 | 1.8 / 6.4 | 5.5 / 56 / 190 | 75 | 3.15 | 29,980 / 2,191 |
| D R0M-KV DFlash 2 d4 | 1 | 147 | 1,476 | 359 | 201 | 1.1 / 5.3 | 4.7 / 40 / 143 | 78 | 3.25 | 30,011 / 2,160 |
| D R0M-KV DFlash 2 d8 | 3 | 147 | 1,481 / 1,484 / 1,478 | 357 | 202 | 1.1 / 5.3 | 4.7 / 40 / 143 | 75 | 3.45 | 29,956 / 2,215 |
| E R0 native | 1 | 157 | 1,026 | 551 | 128 | 1.7 / 6.3 | 9.3 / 60 / 131 | | | 29,447 / 2,724 |
| F R0 MTP1207 d4 | 1 | 157 | 1,011 | 559 | 126 | 1.7 / 7.8 | 8.7 / 57 / 145 | 77 | 2.97 | 29,947 / 2,224 |
| F R0 DFlash 2 d8 | 1 | 157 | 1,052 | 537 | 131 | 1.7 / 8.1 | 8.9 / 51 / 138 | 73 | 3.55 | 30,105 / 2,066 |

(Acceptance and tokens per window are the engine's own fields, token-weighted by generated tokens. Latency is client wall per request in a closed loop of six, so it includes queueing behind the other five sessions. Peak and minimum-free VRAM are sampled by `nvidia-smi` at 0.5 s during the pass. Raw: `.agents/tasks/ascend/raw/a01/`, summary `results/ascend/a01_summary.json`, builder `tools/ascend/a01_report.py`.)

## What the numbers say
- **Exactness.** The three arms on the R0M-KV pack validate the identical set of 147 task ids in every run, and every arm generates the same 71,896 tokens (R0 arms: 70,027). Speculation here changes speed, not output, as greedy verification requires. Tool-call validity is therefore the same in all R0M-KV arms: 109 of 145 tool-call tasks, 9 of 10 needle, 29 of 30 code edits (R0: 120, 9, 28).
- **Why MTP loses.** The corpus is prefill heavy: 9.76 M uncached prompt tokens (no prefix reuse: 0 cached tokens in every arm) against 72 K generated, and MTP primes its drafter per uncached token (the NW measurement: about 20 us per token up to 32K, then flat), which shows in TTFT (1.8 s against 1.1 s median) and in wall time. DFlash 2 has no priming cost and keeps its lead at six sessions. Acceptance is the same for all drafters (73 to 78 percent); DFlash 2 commits more tokens per window (3.25 to 3.45 against 2.5 to 3.2).
- **Variance** between repeats is under 0.6 percent (A, D) and under 0.5 percent (C), against a 8.6 percent effect.
- **Queueing and fairness.** Six workers in a closed loop against `--max-running 6`: Jain index of slowdown 0.996 to 0.998 for every arm, so no arm starves a session. Latency tails (p99 143 to 193 s) come from the 32K group (D8: p99 151 s against 57 s for the 128K group), that is from the requests that generate thousands of tokens (a single 6,289-token answer at 39 tok/s takes 160 s while five other sessions share the card).
- VRAM: peak 29.4 to 30.1 GiB of the card, minimum free 2.0 to 2.8 GiB. DFlash 2 costs about 0.6 GiB of headroom over native at this occupancy (min free 2.2 against 2.8 GiB), all 10,240 experts resident in every arm.

## Representative live traffic: what exists and what does not
Searched on this machine (locally, nothing left it): `~/.omniroute/call_logs` (312 files, 19 with a request body, all test prompts of at most 950 bytes), `storage.sqlite` `call_logs` (10,148 rows; 11 successful chat calls with 16 to 205 input and 5 to 565 output tokens, no content), `agentic_conversations` (154 rows, hashes and counts only: median 2 turns, no message counts, no content), `request_detail_logs` (empty), Menagerie (`code.celestium.life.har`: 8 UI requests, no model traffic). **There is no replayable coding-agent traffic here**, so no arm was run on it and the result above is the corpus result only. The recorded token shapes (short prompts, short outputs) do not look like the corpus (median 32K prompts) and say nothing about prefix reuse in production. If OmniRoute/Menagerie logging is enabled to keep request bodies, the same harness replays them (`inkbench` takes a work file of requests); that run is the missing evidence for prefix reuse and the drafter choice on real prompts. The adaptive-speculation data (ADAPTIVE_SPEC.md) covers the short-prompt end.

## Decision
For the validated-tasks-per-GPU-hour objective on this corpus, R0M-KV with DFlash 2 is the best arm measured (1,481), ahead of R0M-KV native (1,364) and far ahead of every MTP and R0 arm. DFlash 2 dominates the tested drafters at six sessions, so ASCEND-04 builds the simple architecture first (see ASCEND04_SPECULATION_CONTROL.md). Not shown: any quality difference (none expected; ids identical), behaviour on real traffic, and DFlash 2 on tool-call-heavy single-session load, where MTP1207 is faster (drafter matrix: 951 against 684 tok/s).
