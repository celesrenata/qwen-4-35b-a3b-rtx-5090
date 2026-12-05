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

The 629 figure is therefore an upper bound on a possibly decode-dominant boundary, and 114.1 is a prompt-heavy end-to-end rate. The honest statement is "different workload and boundary", not a ratio. GRIDLOCK cell A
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
