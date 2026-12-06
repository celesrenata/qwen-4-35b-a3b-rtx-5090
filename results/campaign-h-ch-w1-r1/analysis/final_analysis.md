# Campaign H (window ch-w1-r1) final offline analysis

Sources: `raw/run/*` (read only), `analysis/traces.md`, `analysis/sass.md`. Everything here was computed offline on the Mac. No GPU, no engine, no repo code touched.
Supporting files: `numpy_replay.json`, `numpy_stage_summary.json`, `tables/perf_progression.json`, `h08_posthoc_comparison.json`.

## 1. H-02 DFlash2 proposal reconciliation

Cell `h02-natural-gate-upgl`: BF16 DFlash2 drafter (repr check `verdict=pass`), 4 coding tasks, all graded pass (4/4), all `finish_reason=stop`, temp 0, spec window 8.

| Quantity | Value | Source |
|---|---|---|
| Drafter windows (proposal-log records) | 227 (equals draft log) | reconcile.json |
| Windows with proposals / wider than 1 | 207 | reconcile.json |
| Natural proposals offered | 940 | reconcile.json |
| Accepted drafts | 849 (90.3%) | reconcile.json |
| Prompt lookup windows / accepted | 0 / 0 | reconcile.json |
| Committed tokens (sum of proposal-log `committed`) | 1076 | reconcile.json |
| Delivered tokens (server `tg`: 105+430+238+309) | 1082 | server.stdout |
| committed - delivered | -6 (allowed 0..28) | reconcile.json |
| Window-width histogram (T=1..8) | 20, 39, 30, 14, 12, 11, 11, 90 | proposals.jsonl |

Every window satisfies committed = accepted + 1, and the sum of accepted + windows = 849 + 227 = 1076, so the committed figure is internally consistent.

**Verdict: reconciliation FAILED as defined (-6 is outside 0..28). The plan failed on this command, so DFlash2 natural-gate acceptance is not met.** The other acceptance parts hold: BF16 loaded and dispatched, 207 windows with proposals (needs 3), no lookup windows.

Where the -6 comes from (my own recomputation from `proposals.jsonl`, window `pos` + length of `committed`):

| Request | Delivered | Position advance in log | Log committed | Gap |
|---|---:|---:|---:|---|
| co-fizz | 105 | 107 | 107 | none |
| co-merge | 430 | 432 | 418 | **14 tokens unlogged** after window 77 (pos 318, committed 8, next record at pos 340) |
| co-roman | 238 | 240 | 240 | none |
| co-wordfreq | 309 | 310 | 311 | **1-token overlap** after window 214 (pos 310 + 8 = 318, next record at pos 317) |

- EOS/budget truncation measured by position is +7 tokens (2+2+2+1), inside the 0..28 bound. That is the figure the gate was meant to test, and it passes.
- The failure comes from two places where the proposal log does not tile the sequence: a 14-token jump and a 1-token overlap. Net log shortfall is 13 relative to positions, which turns +7 into -6.
- The reasons log has 221 `window_decision` records for 227 windows (6 fewer), and 215 `draft_call` records. The plan's criterion "a record for every drafter decision" is therefore also not literally met. Reasons: 207 `submitted`, 8 `draft_keep_rejected_first_draft`, 6 `no_draft_available`.
- I do not know why the log skips those tokens. Candidate explanations (a window not logged, a rollback after a rejected first draft) are untested. The engine log has no per-request marker, as the reconcile note says.

Confidence: high on the counts; high that the failure is a logging/accounting gap and not an EOS-truncation excess; low on its cause. Whether the missing 14 tokens were drafted or accepted is unknown, so acceptance 90.3% could be slightly off.

## 2. H-03 independent NumPy first-draft replay

Tool: `tools/wildfire/dflash2_oracle.py replay` (NumPy, written from SpecForge reference, independent of Basalt), run on a copy of the 4 captured dump calls with the weights in `work/dflash2/model.safetensors` (790,326,352 bytes, equal to the engine's `section_bytes`). I attached target rows with `attach-target` on the copy; raw data untouched. Replay status `complete`, 4/4 calls replayed.

| Call | Captured first draft (7 slots) | NumPy replay | Identical | Verifier target rows matched by drafts |
|---|---|---|---|---|
| 0 | 13 248069 71093 12305 198 727 83979 | same | 7/7 | 2 (window verified 2 rows) |
| 1 | 71093 12305 198 727 83979 83152 1393 | same | 7/7 | 7 |
| 2 | 198 262 4071 5423 264 1103 314 | same | 7/7 | 6 (slot 3: draft 4071, target 1067) |
| 3 | 283 2958 198 262 364 585 303 | same | 7/7 | 7 |

- 28/28 draft tokens identical, 4/4 first tokens match. The same result holds under the `mixed_rmsnorm` feature-definition candidate.
- 47 intermediate stages per call compared, none exceeding the 2^-7 (0.0078) relative L2 tolerance. Worst stage is `l0.attn_norm` at 0.0070-0.0072 in every call (about 90% of the tolerance). All other stages are below 0.0070. `earliest_divergence = None`.
- The one draft-vs-target mismatch (call 2, slot 3) is reproduced by the replay, so it is a draft-quality miss and not an engine arithmetic error.

**Verdict: PROCEED** for "the engine's DFlash2 first draft is numerically what the reference computes from the same taps".

Limits (they bound what PROCEED covers):
- The replay takes the engine's own captured taps as input. It does not independently verify that the taps were read from the right target layers/definition; the layers recorded were 19, 23, 27, 31, 35.
- Stages `tap_norms`, `fc_out`, `hidden_norm_out`, `topk_*`, `selector_scores`, `path_ids` and `first_token` were not dumped, so they were not compared. Final proposals were compared through the replay's own run.
- 4 calls from 2 tasks only. The worst-stage error sits close to the tolerance (0.0072 vs 0.0078).
- It does not mean the draft is good enough to ship; H-02 reconcile failed (section 1).

Confidence: high for PROCEED on drafter arithmetic; medium on tap definition.

## 3. H-03 GPU memory (nvidia-smi sampled every 0.5 s, 42 samples, `vram.json`)

| Quantity | MiB |
|---|---:|
| Total | 32,607 |
| Baseline used before launch | 991 (992 in first samples) |
| Allocation step 1 (weights load, t 1.6-3.7 s) | +21,269 (1,010 to 22,279) |
| Allocation step 2 (first serving/KV, t 7.5-8.0 s) | +386 (22,281 to 22,667) |
| Release at stop (t 21.2-22.5 s) | -21,788 (22,779 to 991) |
| Peak used | 22,779 |
| Steady used | 22,735 |
| **Minimum free** | **9,828** (steady free 9,872) |
| Engine-reported free after load | 9,502 (nvidia-smi free is 370 higher) |
| Engine allocated peak | 21,788 |
| Reserve (`--vram-reserve-mib`) | 1,024 |
| Margin: min free minus reserve | 8,804 |

Other cells, from per-plan peak GPU use (total minus peak = minimum free): H-01 21,728 (10,879 free), H-02 22,797 (**9,810 free, the campaign minimum**), H-04 21,918, H-05 22,286, H-06 21,848, H-07 22,682 (9,925 free, 128K context nvfp4 KV), H-08 22,284.
Confidence: high that free memory never fell below 9.8 GiB at 0.5 s sampling. A transient allocation shorter than the sampling interval would not appear. All cells used max-running 1 except the concurrency cells; H-08 (6 sessions) peaked at 22,284 MiB, so the extra sessions cost little.

## 4. Performance progression, 8K / 32K / 128K (single session, decode tok/s from server `done` lines)

Same engine build for H rows (`basalt-qwen4-upstream-gridlock-0.6.2`, sha 19c488ac). **The 32K rows come from Campaign F cell F-05b (`cf-w4-r1`), a different engine build (`basalt-qwen4-upstream-assimilation-0.6.2`), a different workload set (`firebreak/workloads`, not `gridlock/workloads-v2`), and KV fp16. They are a reference, not a matched measurement.** Same hardware model (RTX 5090, `--max-running 1`, temp 1.0).

| Context | Source | Config | KV | n | Median tok/s | Token-weighted tok/s | Acc / tokens per window | Prefill tok/s (median) | TTFT |
|---|---|---|---|---:|---:|---:|---|---:|---:|
| 8K | H-06 | non-spec | nvfp4 | 7 | 312.7 | 313.0 | n/a | 3,503 | 2.2 s |
| 8K | H-06 | MTP2 | nvfp4 | 7 | 470.5 | 503.5 | 88% / 2.26 | 3,477 | 2.2 s |
| 8K | H-06 | MTP2 | fp16 | 7 | 474.7 | 491.9 | 85% / 2.27 | 3,770 | 2.0 s |
| 32K | **F-05b (Campaign F, other build)** | non-spec | fp16 | 7 | 293.3 | 292.7 | n/a | 3,746 | 8.6 s |
| 32K | **F-05b (Campaign F, other build)** | MTP2 | fp16 | 7 | 441.1 | 485.3 | 87% / 2.36 | 3,720 | 8.7 s |
| 128K | H-07 | MTP2 | nvfp4 | 3 | 427.0 | 486.7 | 85% / 2.50 | 3,429 | 38.1 s |

Readings:
- MTP2 median vs non-speculative: 8K 1.50x (nvfp4), 32K 1.50x (F reference). Median is pulled by the unlucky/lucky mix; one request per cell (the `stop`-ended, highly predictable output) reaches 686-730 tok/s with 97-98% acceptance and dl 3.6, which lifts the token-weighted figure.
- 8K nvfp4 vs fp16 KV at MTP2: 470.5 vs 474.7 median (-0.9%), 503.5 vs 491.9 token-weighted (+2.4%). Within the noise of 7 requests. No evidence of a decode penalty from nvfp4 KV at 8K. Weights load 19.7 GiB either way; KV is 0.1 vs 0.2 GiB at 8K.
- MTP2 decode from 8K to 128K: median 470.5 to 427.0 (-9%), non-spec from 8K to 32K 312.7 to 293.3 (-6%, cross-build). Across the whole range the decode rate falls about 10%, so long context costs little in decode.
- Prefill is flat at 3.4-3.8k tok/s from 8K to 128K, so time to first token scales linearly: 2.2 s, 8.7 s, 38 s. At 128K it is the dominant cost of a request (38 s of prefill against about 1 s of decode for 384-512 tokens).
- Acceptance falls slightly with context (88% at 8K, 85% at 128K); the 128K cell has only 3 requests.
- The "corrected" 8K and 128K measurements are `evidence_complete` per the controller, acceptance not evaluated. H-01 qualified (host arm ratio 1.0004, expert arm 0.9728), but the H-01 verdict only covered the MTP2 arm.
- The H-06 cells are unprofiled, so they are not subject to the trace-overhead problem, but no repeats exist: n is 7 requests of one run per cell. Confidence: medium (ordering of fp16 vs nvfp4 within noise is not resolved).

## 5. H-08 six-session comparison against lower concurrency

Frozen criterion could not be evaluated: its reference cells (`h04/h05-ctl-*-l2/l4`) never ran because H-04 and H-05 stopped at the first failed command. The compare tool reports `inconclusive` for both arms, label `diagnostic_only`.

Post-hoc comparison (not the frozen criterion), using the uninstrumented `off` cells for levels 1, 2, 4 and the H-08 host-event cell for level 6. Window aggregates read about 2x high in absolute terms (level 1: 605 vs 297 tok/s server rate), so only ratios are used.

| Sessions | Non-spec aggregate | vs 1 session | MTP2 aggregate | vs 1 session |
|---:|---:|---:|---:|---:|
| 1 | 605 | 1.00 | 746 | 1.00 |
| 2 | 980 | 1.62 | 1,012 | 1.36 |
| 4 | 1,483 | 2.45 | 1,625 | 2.18 |
| 6 | 1,901 | 3.15 | 1,890 | 2.54 |

- R = agg(6)/agg(4): non-spec 1.28 (at or above the 1.25 scaling threshold: six sessions still scale); MTP2 1.17 (inconclusive, below 1.25 and above the 1.1 plateau band).
- Per-request decode rate falls from 297 to 122 tok/s (non-spec) and from 378 to 137 (MTP2) at 6 sessions.
- MTP2 leads non-spec by 23% at 1 session and by about 0% at 6 (1,890 vs 1,901). Speculation's advantage vanishes by 6 sessions.
- No plateau at 4 sessions is visible in either arm. H-08 level 6 has 3 bursts, 2 with overlap at or above 0.80 (minimum 0.78). Confidence: medium for non-spec, low for MTP2.
- A scheduler-event cross-check for non-spec gives 313, 501, 741, 906 tok/s at 1, 2, 4, 6 sessions (1.60x, 2.37x, 2.90x); it agrees at 2 and 4 and is 8% lower at 6.

## 6. Ranked optimization candidates

Ranked by measured headroom, then by confidence. Candidates marked "unmeasured" have no direct evidence this campaign.

1. **Make speculation depend on concurrency (turn MTP2 off or shrink its window at 6 or more sessions).** Evidence: MTP2 is +23% at 1 session (746 vs 605 aggregate; +50% median in the 8K single-session cell) but 0% at 6 sessions (1,890 vs 1,901), and per-request MTP2 rate drops 64% against 59% for non-spec. Cost: a scheduler policy change. Gain: avoids wasted verification rows at high concurrency; size of the gain at 6 sessions is about zero, so the benefit is avoiding regression if load rises, not a speed-up. Confidence: medium (diagnostic-only, 2-3 bursts).
2. **Long-context prefill (128K TTFT 38 s at 3.4k tok/s).** Evidence: H-07 prefill is flat at 3.4-3.5k tok/s from 8K to 128K, and TTFT grows linearly. SASS shows prefill `mul_mat_q` is integer Tensor Core (IMMA), and native FP4 Tensor Core (OMMA) exists only in 10 `prefill::fp4` GEMM functions; whether those are launched is not shown by any trace. Candidate: confirm the FP4 prefill path is dispatched, then tune it. Gain is unquantified. Confidence: medium that prefill dominates long-context latency; low on the fix.
3. **Raise concurrency beyond 6 / improve batched decode scaling.** Evidence: non-spec still scales at 6 (R = 1.28), packing is already one target call per iteration in 97.6-99.3% of iterations, GPU idle is about 2% of the span at 1 session. Untested above 6. Confidence: medium that headroom exists at 6; no measurement above it.
4. **DFlash2 as the speculation source (after fixing the proposal accounting).** Evidence: H-02 shows 90.3% acceptance and 4.0-6.8 tokens per window with 855/728/937/682 tok/s per request, against MTP2's 2.0-2.3 tokens per window and about 430-480 tok/s. Not comparable: different tasks (short coding prompts, 60-85 tokens), temp 0 against 1.0, short context, and the reconcile failed. NumPy replay says the drafter arithmetic is correct (PROCEED). Confidence: low-medium for the benefit, high that it is worth a matched test; blocked by the 14-token logging gap.
5. **Do not pursue: host-synchronization removal at one session.** Host sync spans 81-92% of the serving span but 99.8% overlaps GPU execution; the upper bound on critical-path extension is 2.0% (non-spec) and 4.0% (MTP2). Gain at most 2-4% at 1 session. At 2, 4, 6 sessions it is unobserved. Confidence: medium.
6. **Do not pursue: more expert traffic work or CUDA-graph overhead.** Estimated expert traffic is 10-19% of nominal peak bandwidth (low-medium confidence) and graph capture/instantiate/update is about 0.3% of the trace, with replay covering 99.4-100% of iterations. Cross-session expert-weight reuse is low (11% at 2 sessions, 28% at 4), so batching experts yields little; device-planned MoE was off because every expert is resident.
7. **Unresolved (cannot rank): integer-dot vs Tensor Core in decode.** SASS shows decode expert kernels use `IDP.4A` (integer-dot) and output-head kernels also; `mul_mat_q` uses IMMA; no trace shows which kernels ran at which concurrency, and no kernel-level timing exists. Whether moving decode experts to Tensor Cores would help at 2+ sessions is unmeasured. Evidence needed: a kernel-level trace (`--cuda-graph-trace=node`) at 2 sessions. This is the evidence gap behind the 1-to-2 session transition question (MTP2 scales 1.36x at 2 sessions against 1.62x for non-spec).

## 7. Evidence limits

- Both trace cells failed (server ended at about 42 s, matching nsys `--delay=32 --duration=10`); no 2- or 4-session traces and no kernel-enumeration cells exist, so the 1-to-2 session timeline is missing.
- Traces used graph-level tracing, so no per-kernel dispatch data exists. Integer-dot vs Tensor Core is answered only statically from SASS.
- Frozen H-08 reference cells did not run; the H-08 comparison is post-hoc.
- H-01 qualified only the MTP2 arm; the non-spec arm inherits it without its own control.
- H-02 reconcile failed, with a 14-token log gap whose cause is unknown.
- 32K reference is cross-campaign, cross-build, cross-workload.
- Absolute window aggregates are biased about 2x high; per-request server rates are the absolute figures.
