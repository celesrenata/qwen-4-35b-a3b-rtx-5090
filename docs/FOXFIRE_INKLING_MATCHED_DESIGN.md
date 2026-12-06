# FOXFIRE matched Inkling comparison design (prepared, not executed)

Purpose: compare Inkling (production, `inkling2-rtx.service`) and Qwen4-35B-A3B (FOXFIRE, UP engine) on one request set, in validated tasks per GPU-hour and tok/s, without mixing different measurement boundaries.
**No new benchmark against production is executed or authorized by this document.** Any run against Inkling needs its own owner authorization (a separate request, not part of `docs/FOXFIRE_OWNER_AUTHORIZATION_REQUEST.md`).

## Why 629 tok/s and 114.1 tok/s are not comparable

| | Inkling 629 tok/s | FOXFIRE 114.1 tok/s |
|---|---|---|
| Source | Recorded production reference, six-stream aggregate (`docs/COMBUSTION_CAMPAIGN_R_RESULTS.md` section 7, "directional only"); the request set, lengths and window are not in this repository | F-06, MTP depth 4, `docs/FIREBREAK_CAMPAIGN_F_RESULTS.md` section 4 |
| Workload | Unknown mix | Seeded agent loop: about 10 fresh prompt tokens per generated token; 30 % of requests carry about 7,600-token prompts; graded tasks mixed with novel code |
| Boundary | Not recorded | 240 s measured window after 30 s warmup, 30 s drain; output tokens over wall time, so prefill time of the same requests is inside the denominator |
| Model and tokenizer | Inkling | Qwen4; encoded counts differ for the same text |
| Context and KV | Not recorded | 16,384 context, NVFP4 KV, six slots |
| Speculation | Not recorded | MTP depth 4 |

The 629 figure is therefore a directional reference on a possibly decode-dominant boundary (not an established upper bound; see Amendments), and 114.1 is a prompt-heavy end-to-end rate. The honest statement is "different workload and boundary", not a ratio. GRIDLOCK cell A
(decode saturation) is the FOXFIRE number closest to a decode-dominant boundary; cell C is the F-06 boundary.

## Matched design

Held identical across the two models, per request:
1. **Request set:** the same source requests: `results/wildfire/firebreak/workloads` items and task ids used by GRIDLOCK A, B and C, and the 14 graded tasks (the v2 retrieval set for retrieval). The source text is identical; token ids are not.
2. **Context length:** the same configured context (16,384 for the agent mixes, 40,960 for tasks); each request must satisfy `prompt + max_new + slack <= context` **under each model's own encoder and engine slack**. Inkling's slack is derived from its own pinned source, as `preflight.py` does for Qwen4; items that fail for either model are dropped for both.
3. **Arrival schedule:** the seeded schedule (`--seed 20260101`, 30 s warmup, 240 s measure, 30 s drain; synchronized bursts of 1, 2, 4, 6 for A and B).
4. **Output budgets:** the same `max_new` per request; stop conditions the same (EOS or length); no thinking tokens counted as output unless both models emit them (stated per run).
5. **Concurrency:** 1, 2, 4, 6 slots each.
6. **Grading:** the same checkers (`task_eval.py`); a task counts only if graded pass. Ungraded novel code never counts toward tasks per GPU-hour.

Reported separately, per model: actual encoded prompt tokens and generated tokens per request (so tokenizer differences are visible, not corrected); output tok/s per wall second; output tok/s per decode-active second;
input tok/s; combined token throughput; TTFT p50/p95/p99; request latency; per-agent throughput and fairness; validated tasks per GPU-hour (`tasks_passed / (wall_s / 3600)`, one GPU in both cases).
Speculation is a stated arm per model (Qwen4: s0, MTP 2, MTP 4; Inkling: its production setting and, if available, off). Rates come from each server's own accounting, and delivered tokens are counted, not stream events.

## What exists and what does not

- Existing, read-only: the FOXFIRE side (Campaign F results, GRIDLOCK cells in `results/wildfire/gridlock/gridlock-cells.json`); the Inkling recorded references (412 tok/s single-stream coding decode, 629 six-stream aggregate, 494 mixed, 12,123 tok/s cold prefill at about 39K).
- Missing: an Inkling run of the same request set. It requires stopping nothing (Inkling is the production service) but loads it with benchmark traffic, which is a production touch and needs the owner's explicit authorization,
  its own frozen plan and the same restoration checks (service active, ExecStart `d1d79869788401f4`, GPU lease, `/v1/models`, a chat completion).
- Until then the comparison is "directional only", as Campaign R recorded.

## Preparation checklist (all CPU, none run)

1. Derive Inkling's context slack and encoder from its pinned source; extend `preflight.py` with an Inkling target (new, not part of Campaign G).
2. Re-encode the shared request set with both encoders and publish the per-model counts and the dropped items.
3. Freeze the Inkling plan with the same single-use authorization rules; submit it as a separate request.

## Amendments (owner directive, FOXFIRE Campaign G staging; still CPU preparation only, still not executed)
Applied on top of the design above. The matched benchmark is **not** a prerequisite for Campaign G. The separate request is `docs/FOXFIRE_INKLING_BENCHMARK_AUTHORIZATION_REQUEST.md` (NOT AUTHORIZED).
1. **629 tok/s is a directional reference, not an upper bound.** The earlier wording "an upper bound" is withdrawn and the sentence above was corrected. Its request set, lengths, window and accounting are not in this repository, so the matched run may land above or below it and neither outcome is an anomaly.
2. **Token classes are reported separately, where the server exposes them:** total generated tokens (server accounting), visible completion tokens (what the client receives as content) and reasoning tokens. A class the server does not expose is reported `not observable`, never estimated or folded into another class. Tok/s is quoted per class with the class named.
3. **One request cohort across warmup, measurement and drain.** Every request has one cohort id fixed at submission from the seeded schedule. A request belongs to the phase in which it was submitted; its tokens, latency and outcome are attributed to that cohort whatever phase it finishes in, with the same rule for both models. Requests still running at the end of the drain are `unfinished` and are listed, not dropped.
4. **Outcomes are reported, not hidden:** per phase, the counts of submitted, completed, unfinished, failed (non-200, malformed stream, no usage) and timed-out requests, with their ids. Rates use the complete cohort: a failed or unfinished request is in the denominator of requests, not silently removed.
5. **Offered rate and completed rate are two numbers.** Offered request rate = requests submitted per second of the measure window (set by the schedule). Completed request rate = requests completed per second over the same window. A closed-loop client lowers the offered rate when the server slows; both are printed, and a comparison that quotes only one is invalid.
6. **Source-text identity and per-model token counts.** For every request: the SHA-256 of the source text (messages before any template), the model's rendered-prompt SHA-256, and that model's encoded prompt token count. The two models' counts sit side by side; they are never normalized to each other. A request set whose source-text hashes differ between the two models is not matched.
7. **Identical semantic grading.** The same `task_eval.py` checkers and the same pass criteria grade both models; no criterion is relaxed or tightened for either, and a change to a checker invalidates both results. Only a request graded `pass` counts as a validated task. Ungraded requests (novel code, requests that failed or never finished, requests whose grade could not be computed) never count as validated tasks and are reported in their own row, so validated tasks per GPU-hour cannot be inflated by a request nobody graded.
## Amendments 2 (FOXFIRE breakthrough, Stage E; CPU preparation only, still not executed, still NOT AUTHORIZED)
Applied on top of the amendments above, after the Campaign G accounting correction (`docs/GRIDLOCK_TIMING_AUDIT.md`, `docs/CAMPAIGN_G_ANALYSIS_CORRECTION_1.md`). Nothing was run against Inkling and nothing was written to the Inkling repository; it was read only to cite its done-line and token-count formats.
8. **One definition of the rates, on both sides.** The Qwen4 side now uses these, and the Inkling run must use the same:
   - **Decode-active interval of a request** = from the server's own first generated token to the request's end, taken from the server's `[server] sN done` line (`tg=N R t/s`, `ttft=`), never from the client's first visible stream event. A client event can arrive after tokens the server already generated (thinking tokens, coalesced events): Campaign G's 624, 816 and 1,332 tok/s came from dividing all completion tokens by an interval that started at the first visible event. The warm single-request rate of about 283 tok/s is the whole-request rate (512 tokens over 1.81 s including the time before the first event); the server decode rate of the same request is 311.7 tok/s.
   - **Numerator and denominator cover the same interval.** Tokens counted in a rate are the tokens generated inside the interval the rate divides by. Aggregate decode tok/s = sum of each request's server tokens over the union (never the sum) of the requests' decode-active intervals.
   - **Thinking tokens are counted on both sides or neither.** The server's `tg=` includes them. Qwen4 reports total generated and visible tokens separately (the visible count is approximate under MTP because events coalesce). Inkling's service exposes `completion_tokens` and `reasoning_tokens` in its `done` event (`serve/service.py:2035`, line 2095 `done_line`); whether the HTTP usage object repeats `reasoning_tokens` is not established and is `not observable` until the preflight reads it. A rate quoted without its class is invalid.
   - **The cold request is excluded.** The first request after a server start carries initialisation (about 8 s before the server's timers on Qwen4, cause undetermined) and is listed, not averaged. Every matched cell is preceded by a warm-up request that is not in any cohort.
   - **Parser format.** Both servers print `[server] sN done  pp=<prompt>/<cached>c <s>s [<rate>t/s]  tg=<generated> <rate>t/s [acc=..% dl=..]  ttft=<s>s  end=<finish>` (Inkling: `serve/service.py:2064` to `:2096`). One parser (`spec_counters.parse_done_lines`, Stage A: server-mode `[server] sN done` and batch-mode `DONE` lines) reads both servers' lines; the Inkling-specific fields `hit=`, `pcie=`, `ssd=` are extra groups and are ignored by it.
9. **Precision note for context length.** Campaign G's 8K arm ran fp16 KV and its 128K arm nvfp4 KV. Their similar decode rates (284.7 to 297.3 and 287.8 to 294.8 tok/s, server rates, no speculation) do not establish context-length invariance under identical precision. The matched Inkling cells state KV precision per cell and the Qwen4 side adds an 8K nvfp4 pair (Campaign H plan H-06) so that 8K and 128K can be compared at one precision.
10. **Level 1, 2 and 4 matched cells** (level 6 as confirmation, as Campaign H). Each level uses sequence i's fixed prompt (`agent_load.py --burst conc`) and a 512-token budget, a start barrier, and the same context and precision at every level; a level is a concurrency measurement only if the sessions' decode-active intervals overlap by at least 80 % of their union (`overlap` in `report.json`, runtime gate `decode-overlap`). Arm order: speculation off first, then the production speculation setting. An 8K-prompt variant is not used because prefill staggers the sessions (2.5 s per 8K prompt against about 1.7 s of decode for 512 tokens), so their decode intervals cannot overlap.
11. **Scheduler visibility.** Qwen4 cells carry authoritative scheduler events (Campaign H, engine UPGL). Inkling has no equivalent: its per-iteration batching is reported `not observable` rather than inferred from GPU busy periods, and no cross-model claim about scheduling is made.
Checklist items 1 to 3 above are unchanged and still open; this amendment adds none to the Qwen4 side that blocks them.
## Amendments 3 (WILDFIRE II, CPU preparation only, still not executed, still NOT AUTHORIZED)
Record: `results/wildfire/wildfire2/inkling-matched-prep.json`. Nothing was sent to `inkling2-rtx.service`; the facts below were read over ssh with `systemctl show`, `grep` and `sha256sum` on store files. Nothing in the Inkling repository was changed.
12. **Checklist item 1, slack: done.** Inkling's admission reserve is `CTX_SLACK = 8` (`serve/prompt.py:12`, sha256 `2a5370e3...`, identical in the serve tree the API wrapper runs, `xh8ln1xd...-basalt-inkling2-candidate-0.5.7`, and in the engine tree `fpz3hc9z...-basalt-inkling2-ratfire-pool-0.5.7`; the pinned source 6035661e has the same line). Qwen4's is also 8, so the drop rule `prompt + max_new + 8 <= context` uses one number, applied with each model's own encoder. **Encoder: still open.** The tokenizer and chat template are in the model pack (`ratfire2-A-f6-allnvfp4-dspark.basalt`); counting needs the deployed serve tree's loader on a copy of that section on a CPU host, never against the service.
13. **One accounting implementation.** Both sides are read by `tools/wildfire/throughput_accounting.py` (server committed tokens over the server's decode interval, union across sessions, cohorts by submit time). The earlier client-event rates, about 2x high on Qwen4 (Campaign H 605 against 302 tok/s at one session), are not a comparison source for either model.
14. **Configuration alignment.** Inkling's production KV is nvfp4 (`--kv nvfp4 --parallel 6 --max-context 262144`). The matched Qwen4 rows are the nvfp4 cells (the Campaign G anchor at 16,384 and Plan A3's nvfp4/8192 if it runs); fp16 rows (Plan A's held configuration) are reported beside them and never divided into an Inkling figure. Levels 1 and 2 first, 4 and 6 as confirmation, with Plan A's actual-overlap gate (mean active decodes >= 0.95 x level).
15. **Production identity at preparation:** ExecStart identity `d1d79869788401f4` (unchanged), service active with NRestarts 0 since the Campaign H restoration (2026-12-06 01:47:49 PST).
Open: checklist items 2 (re-encode with both encoders, publish the dropped items; blocked on the Inkling encoder) and 3 (freeze the Inkling plan as its own request).
