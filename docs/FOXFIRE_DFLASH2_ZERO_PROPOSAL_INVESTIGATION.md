# FOXFIRE DFlash 2 zero-proposal investigation (directive section 8, G-01)

Evidence: `results/campaign-g-cg-w1-r1/raw/cg-w1-r1/g01-bf16-updf/` and `g01-bf16-updf-repr/`. Tool: `tools/wildfire/dflash2_zero_proposals.py g01 --run ... --source work/upstream/basalt --patches patches/basalt` (test: `tests/wildfire/test_dflash2_zero_proposals.py`, real G-01 files as fixtures). Engine side: patch 0016. Nothing here ran on a GPU.

## What G-01 shows

| Observation | Value | Source |
|---|---|---|
| BF16 load and first-draft dispatch | confirmed: `dflash2: weights requested=bf16 loaded=bf16 ... device_weight_bytes=790757456`, dispatch line | engine log, `g01-bf16-updf-repr/repr.json` |
| Proposal records in `proposals.jsonl` | 1 (`window 0`, `pos 83`, `T 1`, no proposals, source `dflash2`) | `proposals.jsonl` |
| Windows in the draft log | 17 `W` lines; widths `{1: 2, 2: 1, 6: 1, 8: 13}`: 15 windows wider than 1 | `g01-bf16-updf.draft.log` |
| Drafts offered and accepted by the drafter's windows | 97 and 90 (93 %) | the same, matches `acc=93%` |
| Server line | `tg=105 880.1t/s acc=93% dl=6.6 ... end=stop` | `server.stdout` |

The proposal log says one window with no proposal. The draft log and the server line say 17 windows, 15 of them carrying drafts, 90 accepted. They cannot both describe the same run unless the proposal log did not cover the windows.

## Cause: a logging coverage gap (H1, supported by logs and source)

* The solo decode loop writes its `W` line and its proposal record together: `window_timing` calls `proposal_record` (patch 0013, `src/program/serve/session_engine.cpp`).
* The batch rounds, which run every decode window of a `--serve` request that has a slot, write the `W` line at `src/program/serve/batch_round.cpp` (the `"W %d %d %d"` line at `src/program/serve/batch_round.cpp:352`) and never call `proposal_record`. In the pin `batch_round.cpp` has no `proposal_record` at all; patch 0013 touches only `session_engine.cpp`, `decode.cpp`, `qfn_run.cpp` and the headers (`dflash2_zero_proposals.source_sites`).
* Window 0 of G-01 (`pos 83`, `T 1`) is the only window the solo loop ran: its `W 1 0 0` line is the draft log's first, and it is the one proposal record. The other 16 windows went through the batch round.

So the "zero proposals, one window" verdict of the gate was an input gap. The drafter drafted. This is not proof of natural drafting by itself: the `W` lines carry widths and accepted counts but no token ids, so they cannot show proposals and verifier rows. The gate keeps requiring records.

**Verdict for G-01: REPAIR.** The engine's drafting is indicated by the draft log and the server line; the log that the gate read was incomplete. `PROCEED` needs a corrected run (below). It is not `INCONCLUSIVE` because the code shows exactly why the log was incomplete, and it is not a drafter defect: nothing here shows the drafter failing.

## What patch 0016 adds

1. Batch-round proposal records: `slot_window_end` writes one proposal record per non-reading window with the same fields and source attribution as the solo loop (`pos` = the window start `w.d.pos`, `session` = the slot). A single counter (`ProposalLog::next_window`) numbers windows from both writers.
2. `BASALT_QWEN4_DFLASH2_REASONS=<file>` (unset: nothing opened): JSONL, buffered (flush every 8 records and at exit, no per-token write). Records:
   * `draft_call` (per drafter call): slot, anchor, pos, `eligible` and its reason, `history_rows` (tap rows committed into the slot's context: **feature-history availability**), `history_window` (2048), `history_short`.
   * `draft_skipped`: the slot was outside the round's full-draft share (`nfull`, `qfn_session.cpp:158`): **proposal suppression**.
   * `drafts`: the block as taken (`n`, `ids`, `conf`, `conf_min`, `conf_max`, `truncated_by_max_n`): **the chances the selector's path produced** (`candidate_path`, `dflash2.cpp:671`).
   * `window_decision` (per window, `slot_window_begin`): `n_dr` offered, `limit`, `own_limit`, `most` (the tightest bound), `own`, `policy_window`, `T`, `submitted` (= T - 1), a `reason`, `early_terminated`/`early_at`, and an `own_window` object (the drafter's own length rule: `cap`, `th` (the cumulative threshold), `stop` = `cap`|`drafts_exhausted`|`draft_keep`, `stop_at`, the first chances it saw).

The verdict `reason` names the first rule that held a window at one row, in the order the runtime applies them: `no_draft_available`, `round_share_limit`, `bound_context_or_window`, `draft_keep_rejected_first_draft` (the drafter's own confidence rule: `draft_keep(chance, 0, th)` failed on the first draft, `qfn_session.cpp:219`), `own_window_one`, `policy_cost_rejected` (`DraftPolicy::window` chose 1 row on its cost model, `src/spec/draft_policy.cpp:182`), `other`. A window of more than one row is `submitted` (or `submitted_lookup` when a prompt-lookup proposal took it, which is not a drafter window).

| Directive item | Where it is recorded |
|---|---|
| Drafter eligibility | `draft_call.eligible` + reason (the head must be bound: `draft` refuses without it, `dflash2.cpp:554`) and `window_decision.n_dr` |
| Feature-history availability | `draft_call.history_rows`, `history_short` |
| Proposal suppression | `draft_skipped`, `window_decision.reason` = `round_share_limit` / `no_draft_available` |
| Early termination | `window_decision.early_terminated`, `early_at`, `own_window.stop` = `draft_keep` |
| Selector or confidence rejection | `own_window.stop_at`, `own_window.conf` and `th`; `drafts.conf`; reason `draft_keep_rejected_first_draft` |
| Failure to submit proposals for verification | `window_decision.submitted` = 0 with its reason; a `submitted` window with no matching proposal-log record shows in the join |
| Verifier consumption | the proposal-log record of the same slot and position: `target_rows` (T rows) and `committed` (accepted + 1) |

## Natural drafting evidence, without forcing

A **natural window** (`is_natural`): source `dflash2`, not corrupted, `T > 1`, `T - 1` proposals, `T` verifier rows, `committed` length `accepted + 1`. Lookup, forced-oracle, corrupted and placeholder windows are never counted. The gate needs at least **3** (`MIN_NATURAL`), and `runtime_gates.gate_proposal_log` already requires 3 natural windows and 3 consumed windows for a `proposal-log-in-serve` pass.

Workload `results/wildfire/gridlock/workloads/dflash2-natural.json`: four coding tasks (`co-merge`, `co-roman`, `co-wordfreq`, `co-fizz`, 100 to 400 generated tokens each) one request at a time, greedy, max_new 512, `--suffix-draft 0`, no `--spec-oracle`, no `--spec-corrupt`, no `--no-capture`/`--no-pool`. It gives the drafter many chances; it does not give it proposals. An opportunity floor guards the verdict: at least 24 draft calls and a first-call feature history of at least one block (8 rows), otherwise the run was too short to say anything and the decision is INCONCLUSIVE, not REPAIR (`dflash2_zero_proposals.opportunity`).

## Decision logic (PROCEED, REPAIR, INCONCLUSIVE)

`dflash2_zero_proposals.decide(natural, dump_replay, residency, engine_started)`:

| Decision | When |
|---|---|
| PROCEED | engine started, expert residency verified (three engine lines, `docs/FOXFIRE_G02_VRAM_BUDGET.md`), at least 3 natural windows with verifier consumption, and the first-draft dump replayed by the independent NumPy oracle with status `complete`, no stage over tolerance and the first proposals consistent with the verifier's rows |
| REPAIR | the engine ran and the evidence shows a defect the code controls: an oracle stage over its tolerance (`earliest_divergence`), first proposals that disagree with the verifier, or fewer than 3 natural windows after enough draft calls with the reasons log naming a controllable cause (`draft_keep_rejected_first_draft`, `round_share_limit`, `no_draft_available`, `policy_cost_rejected`) |
| INCONCLUSIVE | the engine did not start, residency was not verified, the dump is absent or partial, or too few natural windows with no reason that separates a defect from a short workload |

G-01 today: `REPAIR` (drafting indicated, log incomplete, no natural window recorded). The corrected run is a plan of the next campaign (H-02 loader and proposal gate, H-03 first-draft capture) and is not authorized here.

## First-draft tensor dump and the independent NumPy comparison

* Engine: `BASALT_QWEN4_DFLASH2_DUMP=<dir>` (patch 0014) writes per drafter call `<dir>/call-k/{meta.json, taps_engine.npy, stages_engine/<stage>.npy}` for the first `BASALT_QWEN4_DFLASH2_DUMP_DRAFTS` calls (default 4) of session 0: the tap rows the context holds, every layer's intermediates, `final_norm`, `selector_h`, the proposals. Patch 0018 makes the dump status explicit: `<dir>/dump-status.jsonl` has one line per call (`call_started`, `call_written`, or `call_skipped` with `stream_capturing`). The dump copies to the host and synchronises per stage, so it is slow by design and diagnostic only.
* **The dump no longer needs `--no-capture`.** The capture state is judged per call (`dflash2_dump.hpp`), the drafter runs on the verifier's stream outside any graph capture, and `--no-capture` is exactly what removes the verifier's expert tier (see the VRAM budget document). The no-capture/no-pool relationship stays a validated constraint: `runtime_gates.check_diagnostic_flags` rejects `--no-capture` without `--no-pool` and either flag together with a drafter.
* Comparison: `tools/wildfire/dflash2_oracle.py attach-target --dump DIR --proposal-log FILE` puts the verifier's rows of the checking window into each call's `meta.json`, then `dflash2_oracle.py replay --dump DIR --out replay.json` runs the independent NumPy reference (written from SpecForge `DFlash2DraftModel`, not from Basalt) on the engine's own taps and compares stage by stage at a relative L2 tolerance of 2^-7 (BF16 rounding), reporting the earliest divergent stage and, with target rows attached, the first proposals on each candidate feature definition. `dflash2_zero_proposals.summarize_replay` turns that JSON into `decide`'s input.
