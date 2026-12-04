# SPECTRE: how prompt lookup widens the verify window

Source: `third_party/basalt` `53aa09a6` (control). Paths under `src/models/qwen4exp/` unless they start with `src/`. Model: `tools/wildfire/verify_width_model.py`, tests `tests/wildfire/test_verify_width_model.py`. The model is arithmetic over assumed acceptance rates and a free cost parameter; no speed was measured.

## Mechanism

1. **The widening is set at option time.** Prompt lookup is on by default (`--suffix-draft 3`). `normalize_speculation_options` (`cli/options.cpp:161-166`) keeps the MTP at the requested depth and widens the verifier: `mtp_max_t = --spec`, `spec = min(--spec + 2, 8)`. With FIRST LIGHT's `--spec 2` the verifier is 4 tokens wide (`basalt verify: window up to 4 tokens, 97.7 MiB of device buffers`, `decode/verify/lifecycle.cpp:399`). The cap 8 is `kVerifySegMaxT` (`include/basalt/models/qwen4exp/kernels/verify_kernels.hpp:27`). `--suffix-draft 0` removes lookup and the widening, `--mtp-max-t N` sets the MTP depth directly (`flags.cpp:81-82`).
2. **Per round, the drafter's window is chosen first, then lookup may replace it** (`load/decode.cpp:244-257`). The MTP window has T tokens, 1 to `S_mtp`, where T grows while the cumulative confidence rule keeps the next draft. The lookup drafter proposes up to `o.spec - 1` tokens (`sfx.propose`, line 253) from the longest earlier repeat of the context's suffix. In generate mode the proposal is considered only when its first token equals the MTP's first draft (line 254). `DraftPolicy::choose` (`src/spec/draft_policy.cpp:118-126`, `lookup_over` at `:145`) takes lookup when its best expected tokens per unit cost beats the MTP window's by a 3 % margin (`decode.cpp:236`), and then `T = pk.t`, up to 4 here.
3. **The server's rule differs.** It adds an override: a long match (`>= LONG_ORDER`) may replace the drafter even when the first tokens differ, when the drafter's confidence is low or absent (`src/program/serve/session_engine.cpp:861-863`, `batch_round.cpp:79-84`), and its policy is timed (measured round times), where generate mode's is not.
4. **Generate mode never measures cost.** `DraftPolicy policy(o.spec, 0.03, false)` (`decode.cpp:236`): `timed = false`, so every window costs the prior shape `kShape` (`draft_policy.cpp:11`: 1.0, 1.35, 1.7, 2.05 for T = 1 to 4) and the pick depends on the observed acceptance only. The shape is a guess that sits "between the measured curves" (the comment at `:9`), not a measurement on this machine. `policy.observe` is still called (`decode.cpp:334`) and updates the acceptance counts.
5. **Lookup acceptance is learned per match length**: four buckets of match length (6, 12, 24; `draft_policy.cpp:DraftPolicy::bucket`) with priors 0.75, 0.88, 0.93, 0.96 worth 4 observations (`:26-27`), decayed by 0.97 per window. A size not measured recently is tried up to 3 times when `q >= 0.85` (`:162-170`).

## Width limits and memory

* Widest lookup window = the verifier width = `min(--spec + 2, 8)` with lookup on. Widest MTP window = `--spec`.
* Verifier device buffers are sized at load for the widest window: 97.7 MiB at width 4 (log line above; `kv_alloc` models the planner's reserve as 96 MiB, `docs/KV_ALLOCATION_MODEL.md`). Width 8 means more rows in the same buffers; the byte figure at 8 has not been logged and is not computed here.
* A verify graph is captured per width the run uses (`basalt verify: captured the N-token window`). FL-01 captured 1, 2 and 4, never 3; the window histogram agrees (`T3:0`).
* `--spec` in generate mode must be at least 2 (`load/model.cpp:67`); the verifier accepts 2 to 64 (`decode/verify/lifecycle.cpp:139`, `kVerifyMaxT = 64`), lookup widening stops at 8. `0` and `1` exist only for the server (`cli/options.cpp:155-158`). The `wf-03` spec uses `--spec` 2, 3, 4, 6, 8 (lookup on) and 2, 4, 6 with `--suffix-draft 0`.

## What FL-01 shows, and what it cannot show

In FL-01's 55-token greedy run (`docs/FL_COUNTER_RECONCILIATION.md`) lookup took 1 of 29 windows, at width 4, and all 3 drafts were accepted: that one window committed 4 tokens against the 1.92 of a drafter window. One window carries no rate. The prompt was a 32-token question with no repeated context, so lookup had little to find. Coding, structured-output and tool-call prompts with long context repeat identifiers and keys, which is where lookup should take more windows; `wf-03` has those workloads and a `--suffix-draft 0` arm at the same prompts to separate the effect.

## CPU model

For a window with T-1 drafts and per-position conditional acceptance `q_i`, `E[committed] = 1 + sum_k q_1...q_k`, `P(a = k) = q_1...q_k (1 - q_{k+1})`. A run mixes drafter windows (width `T_d`, rate `q_d`) and lookup windows (width `T_l`, rate `q_l`, share `s`). The tool reports the effective width distribution, mean width, committed tokens per verification call and per unit cost, and the lookup acceptance that breaks even against the drafter alone.

**Cost is an input, never an assumption.** `cost(T)` is the engine's prior shape unless the baseline supplies a measured slope `cost(T) = 1 + slope * (T - 1)`. `widening_pays` compares the relative gain in committed tokens with the relative cost increase for each extra row. Illustrations, from the tests (not measurements):

* drafter `q = 0.92` at width 2, lookup width 4: break-even lookup acceptance rises as rows get dearer (slope 0.1 against 0.6) and becomes unreachable at slope 5.
* with `q = 0.9` per draft, the third row pays at slope 0.05 and does not at slope 0.9; with `q = 0.3` it does not pay at the engine's prior shape.

`fit_q` estimates a constant conditional acceptance from `(T, accepted)` pairs: FL-01's drafter windows give 24/26 = 0.923, its single lookup window gives 1.0, an upper bound with one observation.

## What the baseline must measure

1. Per width, the verification call time. The `depth_*` steps differ only in `--spec` and `--suffix-draft` on one prompt, so the wall time per round at each width follows from `decode ms / rounds` and `window sizes`. The server's `--draft-log` (`window_ms`) gives it per window.
2. Lookup share and acceptance per workload: the `suffix drafts` line, and patch 0004's `spectre counters` line.
3. Then feed `--cost-slope` and the measured rates into the model and compare its predicted ranking of `--spec` values with the measured one. A disagreement is a finding about the cost model, not a reason to pick the wider window.
