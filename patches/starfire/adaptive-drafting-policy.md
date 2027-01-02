# STARFIRE adaptive speculative drafting policy — integration contract (CPU reference, NOT an applicable patch)

**Read this first.** This is the integration contract for `work/starfire/basalt/adaptive_drafting_policy.py`
(the adaptive drafting policy controller, default-off, evidence class `MODEL, NOT MEASUREMENT`) and for its
serve-loop wiring, `work/starfire/basalt/serve_loop_wiring.py`. It is a specification, not a
`git format-patch` output: this worktree carries **no engine source tree** (verified: no `src/`, no
`third_party/`, no `work/upstream/basalt`), so no engine hunk can be written against context that is not
present, and none was. Nothing here is built, nothing here is applied, and nothing here was measured on a
GPU. The four numbered candidates in this directory (`0001-…` through `0004-…`) are unrelated; see
`README.md` there.

## What the controller is

A default-off per-slot policy that, per window, chooses one of the resident proposal sources
(`dflash2` / `mtp` / `lookup` / `w64`), a verify depth (per-source cap, never a shared ceiling), a vocabulary
tier, or **skip** (no draft). Scoring is expected committed tokens over expected cost, learned from the slot's
own observed windows (bounded EMWA statistics), with the task's guards: disable switch, hysteresis, dwell,
cooldown, reset on conversation/model change, and a feasibility filter (pending prefill, scratch budget in
rows, remaining context) that never lets an infeasible action win. Every proposed id is target-verified:
the module's exact verification primitives (`verify_greedy`, `verify_sampled`, `verify_window`) return the
**committed token ids**, not only counts.

### Cancellation and speculative rollback are implemented, not only claimed

The module carries a real speculative-window mechanism (`WindowHandle`), exercised by ten CPU tests:

- `open_window(request, action=...)` registers one speculative window and checkpoints the slot's
  statistics (and the guard when `restore_guard=True`). Nothing the window produces enters the
  statistics until `commit_window(handle)`; a handle left open is never observed.
- `cancel_window(handle, reason)`: the engine discards the result (cancelled request, engine error).
  The window never enters the statistics; the cancellation is counted (`window_counts(slot)`).
- `rollback_to(handle)`: restores the slot's token cursor and statistics exactly to the open
  checkpoint (the guard only when it was checkpointed — the action policy otherwise outlives one
  discarded window). A committed window cannot be rolled back (`PolicyError`).
- `cancel_slot(slot, reason)`: discards every outstanding window of a slot.
- `reset` / `reset_all` invalidate every outstanding handle: a window of a dead generation can never
  commit (`PolicyError`), and the slot's statistics, guard, trace and token cursor are cleared.
- A window resolves exactly once: committing or cancelling a resolved handle raises `PolicyError`;
  a handle this controller never issued is refused rather than guessed at.

What the engine owns and this module does not: the KV/activation state. A rollback restores this
module's own state (token cursor, statistics, guard when checkpointed); it cannot undo tokens the
engine has already emitted. `open_window(..., restore_token_stats=False)` therefore restores
statistics only. The engine must still call `reset` / `reset_all` when the conversation or the model
changes; that is what invalidates the dead generation's windows.

## The real integration surface: `DraftSession`

The engine-facing adapter is the `DraftSession` class in the module. The serve loop's window builder — the
`proposal_source` / session-engine objects named in `docs/ascend/ASCEND04_SPECULATION_CONTROL.md` §"Coexistence
of both drafters in one process" — holds one `DraftSession` and calls exactly three methods per window:

```python
action, reason = session.decide(request)     # choose source/depth/vocab or skip; never proposes tokens
session.observe(request, action, reason)     # feed the realized window back (counts + latencies)
session.reset(slot, reason)                  # conversation or model change: clear the slot's statistics
```

plus the lifecycle hooks `reset_all(...)` (model swap clears every slot) and the observability reads
`snapshot(slot)` / `trace(slot)`. For windows the engine may discard (cancelled request, engine
error) it additionally uses the speculative-window API:

```python
handle = session.open_window(request, action)      # checkpoint the slot's statistics
session.commit_window(handle)                      # observed exactly once; token cursor advances
session.cancel_window(handle, reason)              # discarded: never observed
session.rollback_to(handle)                        # statistics + token cursor back to the checkpoint
session.cancel_slot(slot, reason)                  # discard every outstanding window of a slot
```

### Per-window request (`DraftWindowRequest`)

The caller supplies, per window:

- `state` — the slot's `SlotState` (context used, remaining context, batch geometry, prefill pending,
  residency flags incl. `mtp_fits` and `w64_opt_in`, workload traits);
- on the **engine verification path** (`verify_in_process=False`, the production shape): the realized
  `committed` / `proposed` counts and the measured `proposal_ms` / `verify_ms` / `replay_ms`, after the
  on-device verifier ran;
- on the **in-process verification path** (`verify_in_process=True`, the CPU integration path): optional
  `target_ids` / `target_probs` / `draft_probs`, and `draft_fn(source, depth) -> draft_ids`, the engine's
  drafter for the chosen source. `draft_fn` is required there (`PolicyError` otherwise).

### Call sequence

1. `run(request)` is the full window path: decide → (in-process) draft via `request.draft_fn` → exact
   verification via `verify_window` → append the verifier's token → `controller.observe` → bounded trace →
   one guard `tick` per window. It returns a `DraftWindowResult` carrying the action, the committed ids,
   the counts, and the trace line.
2. On the engine path (`verify_in_process=False`), `run` returns the decision only; the engine runs the
   window with its own drafter and on-device verifier, then calls `observe(request, action)` (counts from
   the request's realized fields) or `observe_window(slot, action, committed, proposed, ...)` directly.
3. `decide(request)` alone decides without drafting or verifying (skip/off never touch a drafter).

### Default-off behaviour

The session's `Controller` defaults to `ControllerConfig()` with `enabled=False` (env switch
`STARFIRE_ADAPTIVE_DRAFTING=1`, read via `ControllerConfig.enabled_from_env()`). While it is off,
`decide`/`run` always return `SKIP` with reason `"disabled"` and **never call an engine drafter**, so wiring
this into a serve loop changes nothing until the switch is turned on. An off session needs no `draft_fn`
even with `verify_in_process=True`. Skip windows are never recorded as drafted windows: the engine owns
the skip token and its statistics; only the guard counters and the bounded trace advance.

### Reset hooks

`reset(slot, reason="conversation-or-model-change")` clears one slot's statistics, history, guards and
token cursor, and **invalidates every outstanding speculative window** of the slot (a window of the dead
generation can never commit — `PolicyError`); `reset_all(reason="model-change")` does the same for every
slot. The engine **must** call these when the conversation or the model changes: acceptance history is
per-conversation and per-model, and a discarded generation's in-flight windows must not be able to feed
the statistics of the next one.

### What the engine must supply (production path)

- `draft_fn` is engine-owned on the production path too (the drafter for the chosen source at the chosen
  depth); the session only chooses source and depth.
- Realized committed/proposed counts and latencies after the on-device verifier ran (the verifier, not the
  policy, owns acceptance on that path).
- `mtp_fits` and `w64_opt_in` residency flags: MTP is selectable only when its workspace independently
  fits; W64 is never resident-by-default.
- The window builder must honour the returned action exactly: the session never proposes tokens itself.

## The serve-loop wiring: what is delivered, and what the engine must still write

`work/starfire/basalt/serve_loop_wiring.py` (sha256 `2564c5608bd2494d08577cca3972ffd71bc0d798de303ac60a267e1194df99f2`)
is the wiring of the controller into a serve loop: `ServingLoopController` holds exactly one `DraftSession`
and implements the window builder's calls. It is default-off behind `STARFIRE_ADAPTIVE_DRAFTING`
(`from_env()` reads 1 as on, anything else off); with the switch unset every method is inert — no session
state touched, no drafter called, no statistics, `begin_window` returns a SKIP plan with `handle=None` and
`reason="disabled"`.

The three calls per window, and what each must do:

| call | controller call | contract |
| --- | --- | --- |
| `begin_window(state, request)` | `session.decide(request)` then `session.open_window(request, action)` | returns a `WindowPlan` (action, reason, handle, the request's realized latency fields). `skip=True` means the engine owns the window: no drafter call. |
| `end_window(plan, outcome)` | `commit_window` / `cancel_window` / `rollback_to` | `committed` observes the realized counts exactly once and advances the token cursor; `cancelled` and `rolled-back` never enter the statistics. A handle may resolve exactly once. |
| `conversation_reset(slot)` / `model_reset()` | `session.reset` / `session.reset_all` | invalidate every outstanding window of the dead generation. A dead generation never commits. |

Cancellation and rollback stay exact through the wiring: `end_window` refuses a second resolve with
`WiringError` before it reaches the session, and the session refuses an invalidated or already-resolved
handle with `PolicyError`. Both layers are tested.

What is still NOT written, and why:

- **The C++ call sites.** This worktree carries no engine source tree — verified, not assumed: no `src/`
  (the only `src/` under the tree is `tools/phoenix/layer5/src`), no `third_party/`, no `work/upstream/basalt`;
  the nine `.cpp`/`.cu`/`.h` files present are all `tools/` microbenches. `Runtime::slot_window_begin` /
  `slot_window_end` in `src/program/serve/batch_round.cpp` and the drafter taps in
  `src/models/qwen4exp/serve/qfn_solo.cpp` / `qfn_session.cpp` therefore cannot be written against context
  that is not here, and were not. The table above is the call-site contract: which session method each site
  calls, in what order, and what it must do when the switch is off.
- **ASCEND04 stage-3 selector architecture** — per-session drafter selection, mixed-shape batching (DFlash2
  depth-8 and MTP depth-4 windows in one batch), and the loader `--drafter both` change
  (`docs/ascend/ASCEND04_SPECULATION_CONTROL.md` §"Coexistence of both drafters in one process"). Not
  started: stage 1 (`--drafter dflash2 --spec 8`) captures the measured gain and stage 3 has no measured
  beneficiary on the corpus.
- **Engine-side KV / activation rollback for a discarded speculative window.** `rollback_to` restores
  this module's own state (token cursor, statistics, guard); the engine's KV-cache rollback is engine-owned
  and cannot be exercised here (see the blocked list below, item 6).

## Evidence and tests

```sh
pytest tests/starfire/test_starfire_adaptive_drafting.py tests/starfire/test_starfire_serve_loop_wiring.py -q
# 68 passed, 0 failed   (47 controller + 21 wiring; no GPU)
```

The 47 controller tests include ten cancellation / speculative-rollback tests (the round-2 audit finding):
a discarded window never enters the statistics, a committed window is observed exactly once and advances
the token cursor, `rollback_to` restores statistics and cursor exactly, `cancel_slot` discards every
outstanding window of a slot, `reset` invalidates the dead generation's handles, and every misuse
(double-resolve, foreign handle, missing action) is refused with `PolicyError` rather than guessed.

The 21 wiring tests cover the default-off inertness (no drafter call, no statistics, no handle), the env
switch parsing, begin/commit/cancel/rollback exactness through `end_window`, the reset hooks'
invalidation, the double-resolve refusal at both layers, bounded memory over 200 windows, the sync audit
plus a falsifiability check that a token planted in executable code is found and one in a comment is not,
and a decision-alteration proof through the wiring itself: OFF returns `disabled` for all 16 windows, ON
drafts `dflash2` for all 16.

Both implementations landed at `work/starfire/basalt/` (controller sha256
`a38a52661f86c0c4d552d0ac8de20d44cf96032406123550a90b3074869ac8f4`, wiring sha256
`2564c5608bd2494d08577cca3972ffd71bc0d798de303ac60a267e1194df99f2`; 68/68 focused tests green on
2026-12-28).

Two defects found and fixed this round, recorded rather than papered over:

1. **A duplicate module instance made three tests fail for the wrong reason.** The wiring bound the
   controller with a bare `import adaptive_drafting_policy`, which resolves through `sys.path`. A test that
   loaded the same file under an alias left the wiring to bind a SECOND, distinct module object, so the
   `PolicyError` the wiring raised was not the `PolicyError` the test caught. The binding is now explicit
   (`_bind_controller`: reuse `sys.modules["adaptive_drafting_policy"]` when the caller registered it,
   otherwise load the file next to the wiring and register it), and the test loader registers under the
   real name with `assert wiring.adp is adp` so the two views cannot diverge silently again.
2. **The verifier's full-match boundary token.** `test_verify_window_caps_the_span_and_never_returns_more_ids_than_proposed`
   asserted a depth-capped full match commits ONLY the drafted ids, while
   `test_greedy_path_commits_only_ids_equal_to_the_target_argmax_and_every_id_is_verified` (line 452) and
   `test_simulate_window_returns_the_committed_token_ids_and_the_count_is_their_length` (line 739) assert
   the verifier's boundary token IS appended on a full match. Both cannot hold. The append rule is the
   one the chain model and the controller's cost model assume, so the verifier keeps it and the cap test
   was corrected to assert the rule it actually means: `proposed <= depth` always, and
   `committed <= proposed + 1` on a full match.

Overhead and sync verification (CPU-only, measured; no GPU involved):
- `OverheadProbe.report(n_windows=5000)` (controller alone): 2.71 us/window disabled, 3.55 enabled,
  delta 0.84 us per window.
- `WiringOverheadProbe.report(n_windows=5000, seed=11)` (wiring over the controller): 2.34 us/window
  disabled, 15.22 enabled, delta 12.87 us per window.
- `sync_api_scan()` over BOTH module sources: 12 GPU-synchronization / device-transfer tokens checked
  against the executable code (comments and docstrings stripped by `tokenize`); total 0, `clean: true`.
  Neither module imports torch, cuda or any GPU runtime, so no synchronization call can occur in the hot
  path; the audit is the falsifiable static check, and the falsifiability of the strip is itself tested.
- Decision-alteration proof (enabling the switch demonstrably changes real drafting decisions): with an
  identical controller config except `enabled`, and a synthetic 90%-faithful drafter over 16 windows, the
  OFF controller returns SKIP with reason `disabled` for every window, while the ON controller drafts
  `dflash2` windows for all 16 (109 committed / 117 proposed tokens observed, q1 EMWA 1.0, rho EMWA 0.90).
  The switch changes the decision sequence, not only the reason string.

Every number in either module's docstring is tagged `[U]` (unmeasured assumption) or names its
provenance; the tests assert those tags exist, so a later edit cannot quietly promote one.

## Follow-up research: what an adaptive policy could actually switch between

Recorded so the controller's candidate set is grounded in artifacts that exist in this repository rather
than in an assumed drafter menu.

### Strata PR #8737 (closed, unmerged) — the vocabulary-tier and early-stop primitives

`recon/starfire-s0.2/PINS.md` records **Niko1221/Strata #8737** as CLOSED and unmerged, head
`6a78efcca05e32948b7744960ddfa261c7dbc729`, 26 files; the review bundle is
`recon/starfire-s0.2/reviews/Niko1221__Strata-PR8737.json` (also listed in `recon/starfire-s0.2/SHA256SUMS`).
Title: *"[Engine] Opt-in MTP drafting speedups (2-tier vocab, dual-stream, fast T>0 sampler, conditional
graph, cumulative stop), `--mtp-sidecar` override & `mtp_fetch --family"`*. What it contributes that this
controller mirrors:

- `engine/include/strata/core/mtp_head_rule.hpp` — `MtpVocabTierState`: a two-tier draft vocabulary with
  `kHoldRounds = 32`. A token produced from Tier-1 only promotes the slot and holds 32 rounds; a tier
  boundary is detected by a non-monotonic id (`ids[i] < ids[i-1]`). Mirrored here as `W64_HOLD_ROUNDS = 32`
  and the `tier1_hit` promotion signal on `SlotStats` (`tier_hold`).
- `engine/include/strata/spec/window_rule.hpp` — `parse_mtp_tau` / `choose_window_with_cum_tau`: a
  cumulative-MTP-confidence early stop behind `STRATA_MTP_CONF_TAU` / `STRATA_MTP_STOCH_TAU`, both default
  0 (off), with at least one draft always verified. `window_rule_test.cpp` adds the parity cases.

Because the PR is unmerged, none of this is reachable from the engine in this worktree; the controller
models the *policy* (tier promotion hold, per-source depth caps) and not the engine plumbing.

### Official MTP versus DFlash2 — why the candidate set is per-source, not one ceiling

`docs/nightwatch/ADAPTIVE_SPEC.md` and `docs/nightwatch/DRAFTER_MATRIX.md`: the MTP1207 splice is
`9feaeed8…b805`. MTP at depth 8 is the best drafter on structured tool calls (951 tok/s, 96% acceptance),
while DFlash2 at depth 8 wins coding and reasoning (+28% / +20%) and is **−28% on tool calls**; DFlash2
leads DFlash2-vs-MTP through six sessions on free text (+26%). That is the evidence for `WorkloadTraits`
(`tool_dominated`, `short_output`, `copy_heavy`) biasing priors rather than for a single depth policy: the
workload, not the batch, decides which drafter is worth its block cost.

`docs/DFLASH2_INTEGRATION.md` §7 records the two constraints this controller respects: DFlash2's useful
knob is the verify width (its block cost is fixed), and both drafters cannot be resident at once without
roughly 0.75 GiB — `--drafter` is fixed at start-up. Hence `ControllerConfig.resident_sources` and the
`mtp_fits` / `w64_opt_in` gates: a source the engine does not have resident is not a candidate, whatever
its score.

### Vocabulary tiers and compatible draft checkpoints

- `patches/crown/up2194-draft-vocab-24k/` — a 24,000-token `qwen4-mtp-24k.txt` draft vocabulary
  (upstream #2194, `601a78cd`).
- `patches/crown/up2177-draft-vocab/` — 12 patches covering DMTP plus the draft-vocab checks.
- `tools/crown/draft_vocab_bin.py` encodes the engine's `dflash2_vocab.hpp` rules that a candidate draft
  vocabulary must satisfy: ids in range, no duplicates, one or two ascending runs, every id
  ≤ n_vocab − 1024, default `n_vocab` 248320.

These are the artifacts a `w64` (narrow-tier) candidate would have to be built from. They are *not*
checked in as resident: `w64` is opt-in twice over (source residency and the vocab tier), and no draft
checkpoint in this worktree has been validated against the current engine, so the controller can only
name the tier, never assume it is loaded.

### Blocked on GPU / engine work (not attempted here)

1. **Serve-loop wiring of `DraftSession`.** No engine source tree exists in this worktree, so the
   `decide` / `observe` / `reset` call sequence in §"Call sequence" is unimplemented against real code.
   The cancellation / speculative-rollback API (`open_window` / `commit_window` / `cancel_window` /
   `rollback_to` / `cancel_slot`) is implemented and CPU-tested here, but its engine-side call sites
   (the serve loop cancelling in-flight requests, the KV manager rolling back speculative state) land
   with the engine task.
2. **No measured acceptance or throughput.** Every constant the scorer uses is `[U]` or carries a
   provenance pointer; nothing here was measured on a GPU, and `EVIDENCE_CLASS` stays
   `MODEL, NOT MEASUREMENT` until a campaign measures it.
3. **DFlash2 VRAM at concurrency.** The ~0.75 GiB two-drafter figure in `docs/DFLASH2_INTEGRATION.md`
   §7 is a document figure, not a measurement at the batch widths this controller targets.
4. **ASCEND04 stage-3 mixed-shape batching** (DFlash2 depth-8 and MTP depth-4 windows in one batch) —
   unstarted, and the controller's per-window decision model does not assume it.
5. **A validated narrow-tier draft checkpoint.** `w64` remains a named tier with no checkpoint behind it.
6. **Engine-side KV/activation rollback.** This module restores its own state (token cursor,
   statistics, guard) on `rollback_to`; the engine's KV-cache and activation rollback for a discarded
   speculative window is engine-owned and cannot be exercised without the engine. The
   `restore_token_stats=False` path exists precisely for that split.
