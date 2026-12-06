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
