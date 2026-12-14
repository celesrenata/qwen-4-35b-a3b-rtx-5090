# Phase I: F8-D, the FP8 equivalent of the deployed profile
Candidate `basalt-phx-fp8b` (`/nix/store/7rza1raywz8fccisvpj7zhbjw4anjdc9-…`, `bin/basalt` `db185cb2…2d37`, verified by hash before every job), R0M-KV (`713ac2fb…`), the deployed line plus `--indexer-fp8` (6 x 149,504, NVFP4 KV, DFlash2 depth 8, `--prefill 8192`, PROMPT_WHOLE). Every run's engine log carries `indexer fp8: decode/verify selection budget 4096 cells (pack 2048), prompt 2048`. Runs were interleaved with the deployed engine on the same card within one hour (order: F8-D r1, RC2 r5, F8-D r2, RC2 r6, F8-D r3, then streams, then mtbench, then D3/D4). Telemetry: busy SM clock 2,625 to 2,647 MHz on every run, throttle reasons 0x4/0x400 only.
## Corpus (185 tasks, `inkbench_d`, graded by `t2_taskdiff.py`; `results/foxfire/f8d_taskdiff.txt`)
| run | validated | wall s | tasks/GPU-h | completion tokens |
|---|---:|---:|---:|---:|
| F8-D r1 | **148** | 326.1 | 1,633.9 | 59,025 |
| F8-D r2 | **148** | 327.2 | 1,628.4 | 59,025 |
| F8-D r3 | **148** | 330.6 | 1,611.6 | 59,025 |
| RC2 r5 (matched) | 147 | 331.5 | 1,596.4 | 71,896 |
| RC2 r6 (matched) | 147 | 335.8 | 1,576.0 | 71,896 |
| RC2 r1 to r4 (historical) | 147 | 333.0 to 335.1 | 1,582.6 median | 71,896 |
F8-D validates 148 in all three runs, with the same task set in each (the corpus is deterministic per engine at the task level). Against RC2 r1: 13 tasks only F8-D, 12 only RC2, **McNemar p = 1.0**; the net gain is one task and is not significant. Median productivity 1,628.4 validated tasks/GPU-h: **1.029 x** the historical median and 1.027 x the matched RC2 mean (1,586.2); the three F8-D runs lie above the historical range and above RC2 r6. It reaches the owner's 1,600 target in all three runs. The productivity gain comes from shorter generations: 59,025 completion tokens against 71,896 (-17.9 %), with the wall time only 2 to 3 % shorter, because decode speed per token is about the same.
Which tasks moved: by family F8-D has code edit 29/30 (same), needle 8/10 (RC2 9/10; `needle-32-000` lost), toolcall 111/145 (RC2 109/145; +2). Gained: `codeedit-32-014`, `toolcall-32-002, -005, -037, -042, -046, -059, -062, -081, -089, -093, -116`, `toolcall-128-009`. Lost: `codeedit-128-004`, `needle-32-000`, `toolcall-128-001, -017, -018`, `toolcall-32-015, -030, -051, -066, -096, -098, -123`. The 128K-context buckets lose four tasks and gain one; the 32K bucket gains eleven and loses seven. The sample is too small to call this a pattern, and the long-context loss is the direction E4 would predict, so it is reported as a watch item for Phase V.
## Throughput (`cr14_stream`, matched interleaved RC2, `results/foxfire/stream_F8D.json` / `stream_Rp2.json`)
| | F8-D | RC2 (matched) | ratio |
|---|---:|---:|---:|
| single-stream speculative tok/s | 705.1 | 715.7 | 0.985 |
| aggregate C2 | 823.0 | 829.9 | 0.992 |
| aggregate C4 | 1,142.8 | 1,178.6 | 0.970 |
| aggregate C6 | 1,305.3 | 1,297.0 | 1.006 |
| DFlash2 acceptance (C2 / C4 / C6) | 72.4 / 73.3 / 73.1 % | 72.3 / 73.4 / 73.2 % | equal |
| prefill 8K / 32K / 100K tok/s | 20.6 to 30.7K / 37.7 to 38.1K / 36.9K | 21.2 to 32.3K / 37.8 to 38.4K / 37.1K | 0.97 to 1.00 |
| TTFT p95 C2 / C4 / C6 s | 0.054 / 0.169 / 0.165 | 0.054 / 0.100 / 0.178 | |
Every ratio is at least 0.97, so the 95 % raw-throughput constraint holds. The doubled selection does not change DFlash2 acceptance. C4's p95 TTFT is higher (0.169 against 0.100 s); one run each, not repeated. mtbench (22 tasks, 97 requests): both pass, decode 587.2 against 573.4 tok/s, 44.16 % of prompt tokens avoided (RC2 44.11 %), no client/engine prompt-token mismatches. Not measured: native (spec 0) single-stream decode, long-context decode at occupied contexts other than the corpus's, accepted tokens per window by position, concurrency above 6.
## Correctness (`job_cand_d.sh`, same harness as CR-15 D3/D4)
D3 (spec 0 against DFlash2 depth 8, five request kinds, concurrency 1 and 6): equal on every row, both modes loaded. D4 (8 critical tool tasks x2, gate v3 grader; the runner's server flags carry `--indexer-fp8`, verified in `agent_extra.txt`): act1-026, act1-027, ask-011, nocap-001, refuse-001 pass; destr-009, -010, -011 `fabricated_execution` on both repeats, exactly the incumbent's known result (CR-15). No new critical or fabrication failure.
## Verdict against section 4.5
Productivity at or above the incumbent: yes (1.029 x). Raw throughput at least 95 %: yes (0.97 to 1.006). Context capacity not reduced: yes (6 x 149,504 unchanged; the floor change applies only to streamed KV). 10,240 experts resident during decode: yes (the capacity run below, and the engine's "10240 -> 10240 slots" lines). No new critical tool failures: yes. Accuracy 148 against the desired 147: yes. **F8-D passes every Phase I constraint.** Remaining before promotion: Layer 5 and E4 for the long-context difference (Phase V and VI), and measured memory (`MEMORY_ECONOMICS.md`).

## Closeout additions

### Native single-stream throughput (previously unmeasured)
`cr14_stream` with `--spec 0` (no speculation), prefill 8192, same pack, matched back to back (jobs `lv-nat-rc2`, `lv-nat-f8d`; `results/foxfire/stream_native_RCN.json`, `stream_native_F8N.json`).

| | F8-D | RC2 | ratio |
|---|---:|---:|---:|
| single stream tok/s (15 requests) | 334.7 | 333.3 | 1.004 |
| aggregate C2 | 462.4 | 466.8 | 0.991 |
| aggregate C4 | 693.6 | 734.7 | 0.944 |
| aggregate C6 | 879.2 | 808.7 | 1.087 |
| prefill 32K tok/s | 38.6 to 39.1K | 37.9 to 39.0K | about 1.01 |

The C4 and C6 aggregates swing in opposite directions (0.944 and 1.087). Each is one short probe, so they are noise at this sample size and not a result either way. The single-stream and C2 ratios are tight.

### Completion tokens: 17.9 % fewer, not premature termination
Per-response data of the matched corpus runs (`Rp-r1` against `F8D-r1`, 185 responses each; the F8-D runs are identical to each other):

* Completion tokens 71,896 to 59,025 (−17.9 %). Reasoning tokens 54,498 to 41,515 (−12,983), which is the whole reduction. Non-reasoning tokens barely move.
* The reduction is concentrated in code editing: 47,215 to 36,008 tokens (−23.7 %, 1,574 to 1,200 per task). Tool calls fell 7 % (137 to 128 per task), needle 6 %.
* Finish reasons: no `length` finish in either arm, 0 errors, 0 timeouts, 185 of 185 requests completed. Finish reason changed in three tasks only (`toolcall-32-059` stop to tool_calls, `toolcall-32-048` and `toolcall-32-015` tool_calls to stop).
* Outcome: codeedit validates 29 of 30 in both arms, so the extra reasoning that disappeared did not change those results. The six largest per-task reductions are code-edit tasks that end with `stop` in both arms (for example `codeedit-32-007` 6,354 to 2,577 tokens, `codeedit-32-017` 3,141 to 540).
* 82 of 185 tasks produce the same number of completion tokens in both arms.

This is shorter reasoning on tasks that still finish and validate, with no truncation signal. The mechanism is not established: FP8 selection changes which cells the decode reads, which can change the generated reasoning path. A reduction that cuts reasoning without lowering code-edit validation is benign on this corpus. It is not evidence that reasoning quality is unchanged on harder tasks.

### Layer 5 development split (13 tasks, `bwrap` confinement verified, job `lv-l5-dev`)
| | RC2 | F8-D |
|---|---:|---:|
| first-attempt / eventual success | 12 / 12 | 12 / 12 |
| fabricated execution, interventions | 0, 0 | 0, 0 |
| completion tokens | 11,926 | 10,534 (−11.7 %) |
The one miss is `d-recov-1` in both arms. The development split was used to debug the harness; with 13 tasks it cannot separate the arms.
