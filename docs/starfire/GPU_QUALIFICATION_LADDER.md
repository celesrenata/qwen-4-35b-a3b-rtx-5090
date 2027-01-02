# STARFIRE staged GPU qualification ladder

Status: **STAGED PLAN — NOT EXECUTED.** No GPU command has been run for any stage
below. No service was restarted, no routing was changed, nothing was pushed.
GPU authorization is a separate, explicit gate (see §3).

Planned: 2026-12-28 (UTC). **First revision of 2026-12-28:** this document
replaced an earlier multi-week eight-stage plan with a cost-aware candidate
elimination ladder. That revision's budget arithmetic was wrong — its eight
stage figures (1,920 + 172 + 1,752 + 2,976 + 561 + 5,724 + 9,750 + 5,074)
sum to **13,509 minutes (225 h 09 min)**, not the 27,929 minutes (465 h 29 min)
it claimed. Corrected, it still reached a worst case of **8,772 minutes
(146 h 12 min)**. The arithmetic error is recorded in §8 rather than silently
corrected.

**Second revision of 2026-12-28 (this revision): the qualification budget is
rebuilt.** The first revision's 146 h 12 min worst-case ceiling — arithmetically
correct, but a budget for an operation nobody could run in the window that was
authorized — is **superseded** (§9.3). It is replaced by a single bounded
initial screening operation: **target 90 minutes, absolute maintenance ceiling
120 minutes including production restoration** (§4, §7). Feasibility is
computed from recorded historical throughput, load times and fixture sizes
(§9.2), not asserted. Timeboxes that cannot be met are closed by reducing
screening scope or deferring lower-priority candidates; **no correctness or
final-qualification gate is weakened anywhere in this document** — what the
window measures was reduced, and what it cannot measure was moved to the
deferred-obligations register with its gate intact (§6). Full C16 and C12
capacity qualification is deferred to a later authorized operation, entered
only by screening survivors; the C12 geometry (D5) is withdrawn pending
re-scoping.

Sources of record for every identity in this document:

- `results/starfire/candidates/receipts.json` (receipts of 2026-12-27/28)
- `results/foxfire-production-provenance-20261228.md` (production provenance)
- `docs/release/BENCHMARK_METHODOLOGY.md` (harness and reuse conventions)

## 1. Engine and pack identities of record

| Identity | Value | Source |
|---|---|---|
| Production engine store path | `/nix/store/rz4xlqhchivq1b85z0kmv9icxlb9l794-basalt-qwen4-phx-fp8h-0.7.2` | provenance doc §Engine provenance |
| Production engine binary | `…/bin/basalt`, SHA-256 `14b9ff527b01aedc89ba93de775f85a227b3022d721e174355aa97bbd159f32b` | provenance doc §Engine provenance |
| Production pack | `/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt`, identity `kaushikvira/Qwen4-35B-A3B-nvfp4-basalt@3d7ac37200e3fd38219cca163f1fd4c3261b807d`, expected SHA-256 `713ac2fbcf8e6a97d252fa55feba7a2c21fd347e4c315ddcbc547cddcd8f646c` (recorded, not recomputed under uid 1000 — root read required) | provenance doc §Production model pack |
| Production live config | `--max-context 262144 --max-running 16 --slot-contexts 262144x16 --kv-resident 35260 --kv-ram-pool-mib 49152 --kv nvfp4 --spec 8 --drafter dflash2 --greedy --gpu 0 --vram-reserve-mib 128 --prefill 8192 --indexer-fp8 --vision dynamic`, expert profile `qwen4exp-40x256.prof` from `/nix/store/r0sqhl7xdhhmy74r6wqcd78vqwr7cpay-basalt-qwen4-upstream-ref-0.6.2/data/profiles/` | provenance doc §Live process configuration |
| Production unit | `foxfire-qwen4.service` on `esnixi`, loaded/active/enabled, description "FOXFIRE primary inference engine (Qwen4-35B-A3B, profile f8h-hc16x256k); experimental, gate v1/v2 FAIL" | provenance doc §Host and service identity |
| STARFIRE candidate engine (B-track) | flake output `.#starfire-candidates`, tree `work/starfire/basalt` @ `dfde339c7103603941b5c10949a04395b684e482`, store `/nix/store/kf3hgxvg4i2r2187ag0inzqg52fd8zkv-basalt-qwen4-starfire-candidates-0.7.2`, binary SHA-256 `18c11647710510bb79c271f5d3bb0e68293f758e26cb2d094980ac109bdeca72` | receipts `candidate_build_verification_2026-12-28` |
| STARFIRE candidate engine (S-track patched) | flake output `.#starfire-candidates-sglang-patched`, store `/nix/store/xl0a30jzz6bz8mrw2wf683j84p2kysq0-basalt-qwen4-starfire-candidates-sglang-patched-0.7.2`, binary SHA-256 `194bdd10ba3f52751076c3e04dd503b3748a30a12a64c18205af6f31a68fb816`; carries S1/S2/S3 markers (`gdn_rec_narrow` 5 hits, `gu_lowm40` 6 hits, `qsa_verify_deep_stage` 4 hits) | receipts `sglang_stack_patched_build_2026-12-28` |

Candidate registry (from receipts):

| Candidate | Description | Tree / build | Toggle / flag |
|---|---|---|---|
| B01 | i8g16 accuracy-experiment track + fp8 decode QSA selector track (NOT lossless) | `work/starfire/basalt` @ `183b00d` lineage | `--indexer-repr i8g8` |
| B07 | HC read scratch span accounting and layout_fits | same | `hc_scratch_report` (default off) |
| B10 | duplicate BF16 HC row elimination | same | `hc_dup_report` (default off) |
| B11 | lazy GDN commit (fork after routed experts) | same | `gdn_lazy_after_experts` (default off) |
| S1 | GDN recurrent verify window: narrow MAXT bucket | `work/upstream/basalt`, S-track patched build | `--exp gdn_rec_narrow=1` |
| S2 | QSA verify wide shape, four-tile staging under a gate | same | `--exp qsa_verify_deep_stage=1` |
| S3 | NVFP4 (type 40) gate/up explicit one-entry host bound | same | `--exp gu_lowm40=1` |
| S4 | pair-tile ring depth (depth 3 vs depth 2) | same tree; patch `patches/starfire/basalt-sglang/0004-pair-tile-ring-depth.patch` | `--exp pair_ring=3` |

Production baseline for all ABBA legs: the incumbent engine above
(`basalt-phx-fp8h`, binary `14b9ff…59f32b`) with the live configuration recorded
in §1. The incumbent must be captured from the **production store path without
restarting the service**; all candidate legs run on a scratch port against the
same pack. The **frozen incumbent** is the incumbent measured at the start of a
controlled session (§5) under the production configuration recorded above;
every benefit claim in every stage is a claim against that frozen measurement
or a recheck of it (§5).

## 2. Design principles (cost-aware elimination)

1. **The window is the budget, not the candidate count.** The earlier
   revision ordered its work cheapest-first per candidate and let the total
   grow with the number of candidates. That is the error this revision
   corrects: the authorized operation is one 90-minute window with a 120-minute
   ceiling, and its cost does not scale with how many candidates are in scope.
   Scope scales *down* to fit. Cheap elimination still comes first — CPU-only
   work and static analysis precede every GPU minute — but the ordering that
   matters now is *what a window can answer*, not what a candidate costs.
2. **Cheap questions first, and only the cheap ones.** The window asks
   deterministic questions whose cost is a load plus a log read or a harness
   run: bit-exactness, grant denials, allocator counters, duplicate residency.
   It does not ask throughput questions, because at 329.2 tok/s a 256-token
   decode is 0.78 s against a ±1.5 tok/s run-to-run spread — unresolvable in
   any window this size, at any sample size (§9.2). Deferring a throughput
   question is not deferring a correctness question, and the D-register keeps
   them separate.
3. **Deferral is recorded, never silently dropped.** A candidate the window
   cannot answer is deferred to a named obligation with its gate intact.
   "Not measured in this window" is never reported as "passed", and a deferred
   candidate is never reported as rejected.
4. **Benefit-gated progression is preserved.** Full accuracy and capacity
   qualification (D3/D4) are entered only by candidates that have already
   demonstrated a meaningful benefit in a screening obligation (D1/D2). That
   gate is unchanged; it is simply no longer scheduled inside the window.
5. **Bounded, statistically justified samples.** Every performance number
   carries a sample size and a confidence interval (§6). No claim of benefit
   or regression is accepted from a sample that cannot resolve it — the B11
   receipts record exactly this trap (a claimed ~9.5% gain invisible against
   CR04's 1.5 tok/s round-to-round spread). This is precisely why the window
   claims no throughput figure at all.
6. **Bounded maintenance windows.** GPU time is spent inside bounded windows
   (§4) with a hard cap, not in open-ended campaigns. The screening window is
   a **90-minute target with a 120-minute absolute ceiling including
   production restoration**. The cap is not extended, and reaching it is a
   failed session rather than a partial success.
7. **Costs reported separately by surviving candidates.** Every receipt
   records minutes spent per candidate up to the point it left the window, and
   whether it survived, was rejected, or was deferred (§10). No aggregate
   number ever hides a per-candidate cost.

## 3. Authorization boundary

Per receipts `blocked_gpu_items.ALL`: SM120 hardware is present (RTX 5090,
`nvidia-smi` compute_cap 12.0, nvcc 13.5.79) but **NOT AUTHORIZED TO RUN**.
Every stage below is staged only. Before Stage 1 executes, all of the
following must be true:

1. Explicit GPU-authorization decision recorded by the owner.
2. Production pack readable (root read) or a byte-identical pack staged at a
   readable path, hash-verified against `713ac2…46c`.
3. A scratch GPU allocation that does not contend with `foxfire-qwen4.service`,
   or a scheduled maintenance window for the production unit. Per this
   revision's directive, any window touching production is bounded per §4.
4. Rollback path rehearsed on paper: production unit untouched, candidate
   engines are separate store paths, no deploy/pin/routing change is part of
   any stage; restoration to the production state is inside the window cap
   (§4).

## 4. Maintenance windows and hard caps

- **Initial screening operation: 90-minute target, 120-minute absolute
  ceiling including production restoration.** The 90 minutes is the *target*
  and the 120 minutes is the *ceiling*; the 30-minute gap between them is
  reserve, not slack to be spent. The window runs from scratch-port bring-up
  through candidate legs, baseline rechecks, and restoration of the production
  service state — restoration is inside the ceiling, not additive to it. At
  120 minutes the session stops: no new legs start, in-flight legs are wound
  down, and restoration runs. A window that cannot be restored within the cap
  is recorded as a failed session (see §10), **not extended**. The cap is not
  negotiable on the grounds that work was in flight.
- **Admission cutoff: 75 minutes elapsed.** No new work is admitted after that
  point; AD1 drafting and restoration run to their timeboxes. This is what
  makes the 120-minute ceiling reachable from a 90-minute target without
  gambling the restoration budget.
- **The ceiling is a scope constraint, never a correctness escape.** If a
  timebox cannot be met, the response is to reduce the in-scope candidate set
  or defer lower-priority candidates into the D-register (§6). It is never to
  shorten a parity comparison, drop a stop criterion, or shrink a sample size
  and report the result as if it were the full measurement.
- **Extension rule.** A follow-on window may be planned only after the
  previous window's receipt is written; extensions are each bounded the same
  way. A stage may span windows; a leg never spans windows.
- **Session scope.** One window = one controlled session (§5): one engine
  pair (incumbent + candidate), one configuration, one thermal regime.
- **Restoration budget** inside the screening window: **15 minutes** (kill
  scratch engines, restore the production unit state, record end-of-window
  telemetry, verify the production service answers). This is already included
  in the 90-minute timebox allocation of §4's table and in the 120-minute
  ceiling. Restoration is the last thing cut when the window overruns, and the
  first thing protected.
- **Deferred obligations are outside this cap.** D1–D6 (§6) are not scheduled
  against the 90/120-minute window and must not be entered from it.

## 5. Controlled sessions and baseline reuse

**Baseline reuse policy.** Compatible baseline measurements may be reused
within a controlled session with periodic rechecks; they are never reused
across incompatible configurations or thermal conditions.

- A **controlled session** is one window (§4) in which: the incumbent binary
  and candidate binary, the pack hash, the full serving configuration, the
  prompt set, and the harness are all identical; no engine or driver rebuild
  intervenes; and the ambient thermal state is logged (1 Hz telemetry, per
  `docs/release/BENCHMARK_METHODOLOGY.md`: SM/memory clocks, temperature,
  board power, throttle reasons).
- **Reuse within a session** is allowed for: incumbent legs already measured
  in that session at the same configuration (they serve as the A leg of
  subsequent ABBA cycles without reload), and any correctness outputs
  (token-exact baselines) of the incumbent.
- **Periodic baseline recheck:** every incumbent A leg is re-measured at least
  every 2 cycles and after any interruption (engine restart, host event,
  temperature excursion, or > 15 min idle on the card). If a recheck deviates
  from the session's frozen baseline by more than the CR04 spread (1.5 tok/s
  median decode), the whole session's performance data is invalidated and
  re-run in the next window; correctness data is unaffected.
- **Never reuse across incompatible configurations:** any change of
  `--slot-contexts`, `--max-context`, `--kv`, `--spec`, `--drafter`, expert
  profile, engine binary, or harness is a new session. Numbers measured at
  one geometry are never quoted as evidence at another.
- **Never reuse across thermal conditions:** if telemetry shows throttle
  events, or the recheck deviation above, or a host thermal state change
  between legs, the baseline is re-frozen before the next leg.
- Each window receipt carries the session's identity block (binaries, pack
  hash, config, prompt set hash, telemetry summary) so any later reuse can be
  checked for compatibility.

## 6. Sample sizes and statistics (bounded, justified)

All performance comparisons are paired A/B designs with per-request samples,
reported as median with 95% CI and the paired difference.

- **Sample-size basis.** The established harness convention
  (`docs/release/BENCHMARK_METHODOLOGY.md`, `tools/release/rel_bench.py`)
  draws `max(12, 3 × C)` mixed requests per concurrency point, greedy and
  streamed. These obligations adopt that convention as their sample size:
  **n = 12 paired requests per leg** at C1/C4 screening (obligation D1), and
  **8 paired mixed-workload cycles of 16 concurrent sessions** per arm at C16
  screening (obligation D2). Sample sizes are fixed in advance per
  obligation; they are not extended because an interim read looks bad (no
  sequential peeking). **None of these sample sizes applies to the 90-minute
  window**: the window runs no paired throughput comparison at all (§9.2), so
  it neither uses nor needs a power-calculated n. Its exactness questions are
  deterministic and need no sample.
- **Justification.** CR04 records a 1.5 tok/s round-to-round spread, and the
  B11 receipt records that a single ABBA cycle cannot resolve the claimed
  effect "in either direction". Treating the recorded spread as the
  per-round variability, a paired design with n = 12 reduces the standard
  error of the paired difference by ~√12 ≈ 3.5× against a single round,
  resolving differences of ~1.5 tok/s or larger at 95% confidence — below
  both the smallest effect this ladder acts on (3% of the ~640 tok/s
  single-stream decode rate ≈ 19 tok/s) and the spread floor itself.
- **Underpowered results.** An obligation that cannot resolve its declared
  effect size at its fixed sample size reports "underpowered — inconclusive",
  never "no difference". Inconclusive is not advancement (D1 advance rule,
  §6).
- **D4 and D6 samples.** D4's occupancy sample size is dictated by the
  capacity shape (16 × 262,144), not by a power calculation; its CI comes from
  the per-session spread. D6 runs 2 ABBA cycles per combined build against the
  frozen incumbent at the same n basis as D2.
- **The window's statistical position.** The 90-minute window makes no
  statistical claim about throughput and therefore needs no sample size. What
  it does claim — bit-exactness, grant denials, allocator counters, duplicate
  residency — is a property of the code at a fixed geometry, not an estimate
  over a population. Recording an exactness result as "n = 1, therefore not
  significant" would be a category error; recording a throughput result from
  the same window would be worse. The window is silent on throughput by
  design, and D1–D2 are where throughput is measured.
- **Pre-declared thresholds** (from the receipts and CR-03/CR04 records):
  B01 selector rule — whole-run overlap ≥ 0.995, margin ≤ 4 slots, McNemar
  p ≥ 0.05, with the recorded prior that nothing screened clears it;
  benefit threshold for screening survivors — median decode gain ≥ 3% vs
  the frozen incumbent with a 95% CI excluding zero; reject thresholds —
  median decode deficit > 5% (obligations D1–D2) or > 2% (obligation D6), or
  p99 inter-token latency worse than the frozen incumbent by > 10%. These
  thresholds are unchanged, and they apply to the deferred obligations — not
  to the window, which adjudicates no throughput.

## 7. Stage ladder

Common conventions (these govern the 90-minute window, Stage 1 and Stage 2
only):

- **Model load** is the time from engine start to first served token for the
  production pack. It is per engine-variant per cold start. The window budgets
  it from the recorded figures in §9.2, not from the earlier revision's
  unmeasured 10.0 min.
- **ABBA legs**: paired A/B comparisons alternate order to cancel drift; the
  baseline-reuse rule of §5 applies within a session. ABBA pairing is *not*
  used in the screening window — see §4 and §9.2.
- **Reject-early** rules are cumulative: a candidate rejected in the window
  does not appear in a later obligation, and its minutes-to-death are recorded
  (§10). Deferred candidates are recorded separately and are never reported as
  rejected.
- All timings in the window are planning budgets with their feasibility basis
  stated (§9.2); actual minutes are recorded as measured, not as estimated, in
  the session receipt.
- **Scope of this section**: Stage 1 (CPU, 0 GPU minutes) and Stage 2 (the
  90-minute window) are what this revision authorizes. Obligations D1–D6 are
  carried forward in §6 for the later authorized operation and are **not**
  scoped to the window, are **not** budgeted against the 90/120-minute cap, and
  must not be read as running in it. Earlier-revision cross-references to
  "Stage 3"–"Stage 7" in those obligations resolve to D1–D6 respectively.
- **No gate is weakened anywhere in this document.** The window's reduction is
  a reduction of *scope* — fewer candidates, narrower measurements, no
  throughput adjudication — never of any threshold, sample size or stop
  criterion. Where a figure looks smaller than before, it is because the
  measurement it paid for was moved, not relaxed.

### Stage 1 — Static analysis and CPU correctness (zero GPU minutes)

- **Candidates**: B01, B07, B10, B11, S1, S2, S3, S4 (individually).
- **What runs**: the CPU-only evidence already staged in receipts and this
  repository — `pytest tests/starfire` (277 passed as of the 2026-12-28
  receipt), per-candidate CPU models (`tools/starfire/gdn_commit.py`,
  `gdn_rec_narrow.py`, `qsa_verify_stage.py`, `gu_lowm40.py`, `pair_ring.py`,
  `indexer_i8g8.py`), the B01 CPU-side selector evidence gate
  (`tools/starfire/b01_qsa_evidence.py --check`, PASS recorded), syntax
  checks, and per-TU `nvcc -c` compilation of the touched `.cu` files.
- **GPU minutes: 0.** This stage exists to kill candidates that cannot pass
  before any GPU minute is spent: a CPU-side failure (parity model, selector
  contract, compile) rejects outright.
- **What must NOT be claimed from here**: kernel durations, real-activation
  exactness, VRAM residency, allocator peaks, or throughput. The receipts'
  per-candidate "why_cpu_cannot_answer" lists are the boundary of this
  stage; anything on them belongs to Stage 2 (the window), or, where the
  window cannot answer it in 90 minutes, to the deferred obligations D1–D6.
- **Stop criteria**: any CPU-side test failure; any candidate whose receipt
  already records a blocking CPU-side defect.
- **Reject-early**: CPU-evidence failure → reject, zero GPU minutes spent.

### Stage 2 — Bounded initial screening (the 90-minute operation)

The first revision's Stages 2–7 (kernel parity 136 min for eight candidates,
C1 smoke 37 min per candidate, C1/C4 screening 102 min per candidate, mixed
C16 screening 160 min per candidate, full accuracy + capacity 492 min per
candidate, combined-build qualification 3,736 min per build, totaling the
8,772-min / 146 h 12 min worst case recorded in §8 and §9.3) are **replaced**
by a single bounded screening operation. Stage 1 (zero GPU minutes, CPU
evidence) is unchanged. Everything the replaced stages owed — kernel parity,
token-exact greedy output, throughput screening, full accuracy, C16 and C12
capacity qualification, soak — is preserved as a gate or explicitly deferred
in the register of §6; none of it is weakened, and none of it is claimed from
the 90-minute window.

**What the screening window does.** One engine pair is booted at a fixed
screening geometry; the incumbent and each in-scope candidate are compared
under one load, one configuration, one thermal regime (§5); the receipt
records per-candidate pass/fail against pre-declared thresholds and a
prioritized candidate list for the later full-qualification operation (§7).
The window is a **screen**, not a qualification: no number produced here is
a production number (§5 never-reuse rules apply).

**In-scope set for the initial window** (scope reduction, ordered by
expected benefit per the receipts' own effect-size reasoning; candidates
outside the set are **deferred**, not rejected):

| Priority | Candidate | In-window obligation | Disposition of the rest |
|---|---|---|---|
| 1 | B11 | `dec_moe_parity` GPU bit-exactness at the real 248,320-row geometry (the CI gap #1961 flagged; cannot be inherited from CPU) plus kernel durations under both orders, inside the window's one model load | deferred to a follow-on window (bounded the same way), never dropped |
| 2 | B07 | real HC span peaks/lifetimes and `layout_fits` verdict at the screening chunk sizes, from the load-time counters already enabled | deferred |
| 3 | B10 | the duplicate-residency answer ("a question for the first load", receipts) from the engine's own load-time log lines — near-zero marginal cost inside the load the window already pays | the wall-clock/VRAM *effect* of dropping the duplicate is deferred |
| 4 | S1–S4 | kernel-harness runs where the toggle is present in the window's builds: bit-exactness + kernel timing at kernel scale, no full model load | deferred |
| — | B01 | **scope reduced to recording, no GPU run**: the CR-03-rule disposition is written from the receipt (recorded prior: nothing screened clears overlap ≥ 0.995 / margin ≤ 4 / McNemar p ≥ 0.05), plus a CPU-side re-run of `tools/starfire/b01_qsa_evidence.py --check` (recorded PASS, five cases, provenance doc §S0.3) | the real-activation selector obligation is **not waived**; it remains owed at full qualification if the owner re-admits B01 |

**Window timeboxes** (target 90 min; the 120-min ceiling includes
production restoration and is a hard stop, §4). Each box is a ceiling with
its feasibility computed from recorded history, not an estimate:

| Timebox | Min | What runs | Feasibility against recorded history |
|---|---:|---|---|
| Shutdown / preparation | 5 | scratch-engine bring-up checks, 1 Hz telemetry sampler start (`tools/phoenix/telemetry.sh`), window marker | measured host behavior: idle stop 2–5 s, start-to-ready 3 s, weights placed ~10 s after start (`docs/FL01_HOST_PREFLIGHT.md`: "idle stops took 2 s and 5 s … start to `ready` 3 s, weights loaded 10 s after start (`loaded 15.2GiB 5.3s`)"; `docs/FIRST_LIGHT_READINESS.md` concurs). The box is ≥ 30× the largest observed stop figure. |
| Baseline measurements | 10 | incumbent A-leg: token-exact greedy reference on the fixed screening prompt set + throughput probes | production C1 spec decode is 648.6 tok/s per session, native 329.2 (`docs/release/FINAL_BENCHMARKS.md`). Fixture arithmetic: a 4k-token greedy reference ≈ 0.3 s prefill (4,096 / 15,407 tok/s) + ≈ 6.3 s decode (4,096 / 648.6); a 32k-token probe ≈ 1.1 s prefill (31,108 tok/s) + ≈ 51 s decode at the 640.8 tok/s engine rate (`docs/release/BENCHMARK_METHODOLOGY.md`). Two probe lengths ≈ 1.2 min of serving; the box absorbs up to 8 cold first-request warm-ups (0.8 s each, `docs/nightwatch/SERVE_LATENCY.md`) and sampler startup with ≥ 7× headroom. |
| S1–S4 kernels | 20 | kernel-harness runs for the S-track toggles present in the window's builds: bit-exactness + kernel timing at kernel scale, no full model load; S2/S4 `cudaFuncSetAttribute` grant checks (84,992 B; 75,392 B / 61,568 B) | harnesses are prebuilt cached binaries run from a writable CWD (the receipts' `qwen4exp_draft_list_test` CWD note); ~5 min per toggle × 4 toggles = the box. The box is a ceiling, not a quota: fewer toggles present shrinks the spend, never extends the window. |
| B07/B10 memory | 10 | inside the load the window already pays: B10 duplicate-residency answer from load-time log lines (`hc_dup_report=1`; the recorded section sizes — `dense` 809,652,736 B holding byte-identical copies of the 649 BF16/F32/F16 tensors that are also in `gguf`, and `hc8` 377,236,736 B, a derived INT8 copy of the BF16 hyper-connection matrices, `docs/NATIVE_ARTIFACT_INSPECTION.md` "Duplicate packed representations" — make this a log read), B07 `hc_scratch_report=1` span peaks + `layout_fits` verdict at the screening chunk sizes | no extra load is paid; the obligations are log parsing and allocator counters. |
| B01 QSA | 15 | **scope reduced to recording + CPU re-check, no GPU run**: write the CR-03-rule disposition from the receipt's recorded prior; re-run `tools/starfire/b01_qsa_evidence.py --check` (five CPU cases) | the CPU check already ran end-to-end in the provenance pass (`results/foxfire-production-provenance-20261228.md` §S0.3, exit 0). No GPU minute is claimed. |
| AD1 drafting | 15 | draft the window receipt: session identity block (§5), per-candidate results with measured minutes, prioritized list for the later full-qualification operation (§7 register), restoration-verification record | pure host-side work; runs while restoration completes in parallel. Schema is §10's receipt list. |
| Restoration / health | 15 | kill scratch engines, restore `foxfire-qwen4.service` to the recorded live configuration (§1), verify readiness (503-while-loading then 200 — historical readiness 13.6 s, `docs/overclock/OC05_COMBINED_AND_DEPLOYMENT.md`), record end-of-window telemetry | measured: stop 2–5 s idle, ready 3 s, weights ~10 s. The box is ≥ 60× the observed worst case and includes the telemetry record. |

Total: 5 + 10 + 20 + 10 + 15 + 15 + 15 = **90 min** (target). The 120-min
ceiling holds **30 min of reserve** for stragglers and overrun; no new leg
starts inside the reserve, and at 120 min the session stops per §4 (a window
that cannot be restored within the cap is a failed session, never extended).
Feasibility of the sum: every box is a ceiling over a recorded or
arithmetic-checked figure (§9.1 computes each), and the only measured
irreducible serial costs (stop/start/restore) total ≤ 30 s on this host.

**Commands of record** (staged, not executed):

```sh
# incumbent baseline leg (the frozen A leg of §5), production config verbatim (§1):
/nix/store/rz4xlqhchivq1b85z0kmv9icxlb9l794-basalt-qwen4-phx-fp8h-0.7.2/bin/basalt \
  --serve --model <PACK> --port <scratch> <production config, §1>
# then the fixed screening prompt set: greedy token-exact reference plus
# throughput probes, harness convention of docs/release/BENCHMARK_METHODOLOGY.md
# (max(12, 3xC) mixed requests, 256 output tokens, greedy, streamed).

# candidate legs, one per in-scope candidate, same geometry:
<nix/store/kf3hgxvg4i2r2187ag0inzqg52fd8zkv-...-starfire-candidates-0.7.2>/bin/basalt \
  --serve --model <PACK> --port <scratch> <same config> \
  --exp hc_scratch_report=1,hc_dup_report=1,gdn_lazy_after_experts=1   # B-track
# S-track kernel harnesses run from a writable CWD against
# /nix/store/xl0a30jzz6bz8mrw2wf683j84p2kysq0-...-sglang-patched-0.7.2.
```

**Load-time basis.** The earlier revision's 10.0-min model load is not
supported by any recorded measurement on this host. Recorded figures:
weight placement 5.3 s for 15.2 GiB with ~10 s to `loaded`
(`docs/FL01_HOST_PREFLIGHT.md`); serve-layer `loaded` at 7.79 s
(`docs/nightwatch/SERVE_LATENCY.md`); plain-step load-and-exit 4.6–5.5 s,
recorded in all 21 plain steps
(`docs/COMBUSTION_CAMPAIGN_R_RESULTS.md` step table); full weights plus
first serving/KV allocation complete by 8.0 s with release at 21.2–22.5 s
(`results/campaign-h-ch-w1-r1/analysis/final_analysis.md`). Even at a
conservative 2 min per cold load including graph capture at the screening
slot geometry, ten loads cost 20 min. The 10-min figure survives in this
document only as an explicitly labeled estimate; every feasibility claim
above uses the recorded figures.

**Obligations per candidate** (from receipts `blocked_gpu_items.by_candidate`;
scope per the in-scope table above — deferred obligations are listed with
their gate intact, not dropped):
  - B01: **recording only in this window — no GPU run.** The real-activation
    selector exactness obligation (`--indexer-repr i8g8` via
    `tools/crown/cr03_selmatch.py`, `tools/crown/cr03_ctxanalyze.py`) is
    carried as a deferred obligation. What the window does: re-run the CPU-side
    `tools/starfire/b01_qsa_evidence.py --check` (recorded PASS, five cases)
    and record the CR-03 pre-declared rule and its prior. **The obligation is
    not waived and not downgraded**: the pre-declared rule is
    overlap >= 0.995 / margin <= 4 / McNemar p >= 0.05, and the recorded prior
    is that nothing screened so far clears it. Because the prior already says
    the CR-03 harnesses will not clear at this geometry, spending window
    minutes on them buys a known answer; the minutes go to B11/B07/B10 instead.
    B01 is therefore **deferred, not rejected** — and if the later operation
    runs it and it fails, it is rejected there on the unchanged rule.
  - B07: real peak and lifetime of each HC span on an R0/R0D run;
    `layout_fits` on the carve's own spans at every served chunk size. Both
    are read from load-time counters under `hc_scratch_report=1`, so they cost
    no extra run.
  - B10: whether the engine keeps BOTH copies of duplicated float tensors
    resident in VRAM (recorded [U], "a question for the first load"). The
    window answers the *residency question* from the load-time log lines under
    `hc_dup_report=1`. The wall-clock and VRAM *effect* of dropping the
    duplicate on a real R0-shaped load is a throughput measurement and is
    **deferred** — the window adjudicates no throughput (§6, Stage 2).
  - B11: `dec_moe_parity` bit-exactness of the two commit orders at the real
    248,320-row geometry (the CI gap #1961's reviewer noted must be closed,
    not inherited); kernel durations under both orders.
  - S1: bit-exactness of the narrow vs wide bucketing against each other;
    kernel durations at K<3> vs K<4>, max_t == 3.
  - S2: `cudaFuncSetAttribute` grant check for the 84,992 B request;
    bit-exactness of depths 1 vs 4.
  - S3: bit-exactness of rows2 vs multi on real expert weights; kernel time
    at the type-40 / n_embd-2048 shape.
  - S4: `cudaFuncSetAttribute` grant checks (75,392 B / 61,568 B);
    bit-exactness of depth 3 vs depth 2 at the shapes the flag admits;
    occupancy under the larger request.
- **GPU minutes**: the whole window is 90 min (target) / 120 min (ceiling)
  for all in-scope candidates combined — against the earlier revision's
  136 min at Stage 2 alone (12 × 4 kernel-harness + 22 × 4 model-load).
- **Stop criteria**: any parity test not bit-exact where exactness is owed
  (B11, S1, S2, S3, S4); any `cudaFuncSetAttribute` request denied (S2, S4);
  any crash/hang in a kernel harness; any non-token-exact greedy output vs
  the incumbent outside a declared contract; any telemetry anomaly (throttle
  events, or a baseline recheck deviating beyond the CR04 1.5 tok/s spread,
  §5).
- **Reject-early**: parity failure → reject outright, unchanged. A candidate
  that is merely *slow* is not rejected in this window: the window produces
  no throughput adjudication, and "within the spread" is never a rejection
  from an underpowered sample (§6). Deferred candidates are listed in the
  receipt with their owed obligations; deferral is not rejection.
- **Clock discipline**: every timebox is a ceiling. At 75 min elapsed no
  new work is admitted; AD1 drafting and restoration run. At 120 min the
  session stops (§4).

### Stage 3 — Deferred to the later authorized full-qualification operation

Stages 3–7 of the earlier revision (C1 smoke, C1/C4 performance screening,
mixed C16 screening, full accuracy + capacity, combined-build qualification
with soak) **do not run in the initial window**. They are retained here as
the deferred-obligations register: their gates, stop criteria, sample sizes
and thresholds are unchanged, and any future operation that executes them
must satisfy the same rules. The 90-minute window's scope reduction is
therefore visible and auditable — nothing was weakened to make the window
fit; it was moved. Full C16 and C12 capacity qualification belongs to a
later authorized operation, entered only by screening survivors.

#### Deferred-obligations register

Every deferred obligation below keeps its earlier-revision gate, stop criteria
and sample size **verbatim**. The register exists so that a later operator can
see exactly what was not done in the window, and so that "not done" is never
misread as "passed".

| ID | Obligation | Deferred from | Budget as recorded | Entered by |
|----|------------|---------------|--------------------|------------|
| D1 | C1 smoke / C1+C4 representative performance screening | earlier Stage 3–4 | 102 min per candidate | survivors of the 90-min window |
| D2 | Mixed C16 screening at 65,536x16 | earlier Stage 5 | 160 min per candidate | D1 survivors with demonstrated benefit |
| D3 | Full frozen accuracy suite | earlier Stage 6 (first half) | 180 min per candidate | D2 survivors |
| D4 | C16 capacity qualification at 262,144x16, live `--kv-resident 35260` | earlier Stage 6 (second half) | 312 min per candidate | D3 survivors |
| D5 | C12 x 1,048,576 geometry | earlier Stage 7 | 4,875 min per pair — **must be re-scoped first** | not scheduled; requires its own justification (§6) |
| D6 | Combined build + 8 h soak against the frozen incumbent | earlier Stage 7 | 3,736 min per combined build | D4 survivors sharing a tree |

Reading of the register: D1–D4 and D6 are bounded, costed, and inherit their
gates unchanged. **D5 is the one item that is not merely deferred but
withdrawn** — it exceeds the production envelope, and no minute of it is
budgeted in any window until it is re-scoped with its own statistical
justification. No obligation in this register may be entered from the 90-minute
window directly; the window produces survivors, not qualifications.

### Obligation D1 — representative C1/C4 performance screening (deferred)

**Does not run in the 90-minute window.** Retained verbatim so the later
authorized operation inherits the same gates. Nothing below was weakened.

- **Candidates**: survivors of the screening window, ordered cheapest-first by
  expected benefit (the receipts' own effect-size reasoning: B11 has a claimed
  ~9.5% decode gain; S1's whole affected domain is one window width out of 16,
  so its ceiling is small; B10's benefit is memory-side, not decode-side).
  Ordered cheapest-first because the window's own scope reduction is what makes
  the ordering matter: the window cannot adjudicate throughput, so benefit
  ordering here is inherited from the receipts, not measured.
- **Command** (C1 and C4 legs, paired against the session's frozen
  incumbent baseline):

  ```sh
  # C1 leg: --slot-contexts 32768x1 ; C4 leg: --slot-contexts 32768x4
  # representative lengths: 4k / 32k prefill+decode throughput, tok/s and
  # prefill tok/s, n = 12 paired requests per leg (§6), medians + 95% CIs,
  # per-leg engine restarts, baseline recheck every 2 cycles (§5).
  ```

- **Budget** (per candidate) — unchanged, and explicitly **not** part of the
  90-minute window:
  - model loads: 2 legs × 12.0 = 24.0 (candidate side; incumbent side per §5)
  - prefill: 2 legs × 15.0 = 30.0
  - decode: 2 legs × 22.0 = 44.0
  - teardown/restoration: 4.0
  - **subtotal: 102 min per candidate**. (The earlier revision's 438 min per
    candidate came from 12 full loads at 4k/32k × {C1,C4} × 3 ABBA cycles;
    the paired design of §5–6 with baseline reuse removes the redundant
    incumbent loads, and 12 paired requests per leg replaces 3 full cycles.)
- **Stop criteria**: median decode deficit > 5% vs the frozen incumbent at
  either context with a CI excluding zero (regression, reject); VRAM
  headroom violation vs the six-session envelope (B01's extra 16 B/row:
  410.0 vs e4m3g8's 410 and i8g4's 370 B/cell must be measured, per receipts
  B01 blocked list); any crash under load.
- **Advance rule (meaningful benefit)**: a candidate advances only if it
  demonstrates a median decode gain ≥ 3% with a 95% CI excluding zero at
  C1 or C4, or a demonstrated memory-side benefit (B10: measured VRAM
  reduction at equal output) with the decode CI excluding a > 5% deficit.
  Everything else is rejected at this stage: "within the spread" is a
  rejection here, because D2+ costs an order of magnitude more per
  candidate and the ladder only pays for candidates with a demonstrated
  benefit. An underpowered result (CI includes zero at n = 12) is recorded
  as inconclusive and the candidate is rejected for this round unless the
  receipts predict a large effect — inconclusive is not advancement.

### Obligation D2 — mixed C16 screening for survivors (deferred)

**Does not run in the 90-minute window.** Gates and thresholds unchanged.

- **Candidates**: D1 survivors with a demonstrated benefit (expected
  case: 0–2 candidates; the earlier revision assumed 4 surviving here).
- **Command** (C16 = production shape, scaled context):

  ```sh
  <CANDIDATE_ENGINE>/bin/basalt serve --model <PACK> --slot-contexts 65536x16 \
    --max-context 65536 --max-running 16 --kv-resident 35260 \
    --kv-ram-pool-mib 49152 --kv nvfp4 --spec 8 --drafter dflash2 --greedy \
    --gpu 0 --vram-reserve-mib 128 --prefill 8192 --indexer-fp8 \
    --vision dynamic --port <scratch> --exp <toggle>=1
  # mixed workload: 16 concurrent sessions, mixed prompt shapes,
  # 8 paired cycles against the session incumbent (§6), p99 ITL reported.
  ```

- **Budget** (per candidate) — unchanged, outside the window:
  - model loads: 2 × 12.0 = 24.0
  - prefill: 2 × 20.0 = 40.0
  - decode: 2 × 45.0 = 90.0
  - teardown/restoration: 6.0
  - **subtotal: 160 min per candidate**. (The earlier revision's 744 min per
    candidate assumed 8 full loads with 2×4 ABBA cycles; baseline reuse per
    §5 removes the incumbent reloads, and the mixed-workload screen does not
    need full production occupancy — that is D4's question.)
- **Stop criteria**: any OOM or KV eviction storm at 35,260 resident; p99
  inter-token latency worse than the frozen incumbent by > 10%; any
  correctness drift vs the D1 token-exact baselines under concurrency;
  deadlock or hang.
- **Advance rule**: only a candidate that holds its D1 benefit at C16
  (median gain ≥ 3%, CI excluding zero, or no deficit > 5% for memory-side
  candidates) advances. Median deficit > 5% across the mixed workload →
  reject. OOM/hang/deadlock → reject immediately, no retry.
- **Note on scale**: this obligation screens at 65,536×16, not the production
  262,144×16. A candidate that passes here has demonstrated its benefit at a
  configuration where the production shape's failure modes (full-occupancy
  KV pressure) cannot appear; D4 then qualifies it at the real shape.
  Numbers from this obligation are never quoted as production numbers (§5).

### Obligation D3 — frozen accuracy suite (deferred)

**Does not run in the 90-minute window.** D3 is the accuracy half of the
earlier revision's Stage 6, split out here so the register's rows match the
sections. Its content is the frozen-suite command and its stop criteria, which
appear under D4 because the two share a load and a session.

- **Candidates**: D2 survivors.
- **Budget**: 180 min per candidate (frozen accuracy suite, prefill + decode +
  scoring, single-arm against the frozen recorded baseline) — unchanged,
  outside the window.
- **Gate**: any frozen-suite score below the incumbent baseline minus the
  candidate's declared lossless contract (zero for B07/B10/B11/S1–S4; B01
  judged only against its own declared non-lossless accuracy delta from its
  receipt). Any suite item with a hard failure (crash, refusal, empty
  generation) rejects.
- **Why deferred**: the frozen suite scores output quality against a recorded
  baseline. It is not an exactness question, it needs a full serving load, and
  180 min per candidate is twice the entire window. Nothing about it is
  weakened by the deferral; it simply cannot be done inside 90 minutes.

### Obligation D4 — full accuracy and C16 capacity qualification (benefit-gated)

**Does not run in the 90-minute window.** This is the C16 capacity
qualification, and it is explicitly deferred to a later authorized operation
for screening survivors only. Gates and thresholds unchanged. D4 inherits D3's
frozen-suite pass as an entry condition; the two share a load and a session,
so their commands are written together below.

- **Candidates**: D2 survivors only. This obligation costs the most per
  candidate and is entered only by candidates with a demonstrated benefit
  (D1 + D2). If no candidate demonstrates a benefit, it does not run at all
  and the operation ends at D2 with a recorded "no candidate qualified"
  outcome.
- **Command**:

  ```sh
  # frozen suite, frozen prompts, frozen seed set, greedy, recorded hashes:
  <CANDIDATE_ENGINE>/bin/basalt serve --model <PACK> --port <scratch> --exp <toggle>=1
  python tools/quality_suite/score.py --suite frozen --engine http://127.0.0.1:<scratch>
  # then the production capacity shape, verbatim from the provenance record:
  # --max-context 262144 --max-running 16 --slot-contexts 262144x16 ...
  # 16 sessions each driven to full 262,144-token occupancy.
  ```

- **Budget** (per candidate) — unchanged, outside the window:
  - model loads: 2 × 15.0 = 30.0 (1M-scale loads are slower; 262,144×16
    loads budgeted at 15.0)
  - frozen accuracy suite (prefill + decode + scoring, single-arm against
    the frozen recorded baseline): 180.0
  - capacity occupancy runs: 2 × 45.0 = 90.0 prefill, 2 × 90.0 = 180.0
    decode at full occupancy
  - teardown/restoration: 12.0
  - **subtotal: 492 min per candidate**. (The earlier revision split this
    across a 187-min accuracy stage and a 1,908-min capacity stage, the
    latter dominated by 8 full-occupancy loads per leg with 2×4 ABBA cycles;
    baseline reuse and one accuracy pass at one load keep the per-candidate
    cost at 492 min while covering the same obligations.)
  - Note: no figure in this obligation is admissible as evidence for the
    90-minute window. It is 492 min for one candidate, i.e. 5.5× the whole
    window's 90-min target, which is exactly why it is deferred.
- **Stop criteria**: any frozen-suite score below the incumbent baseline
  minus the candidate's declared lossless contract (zero for B07/B10/B11/
  S1–S4; B01 judged only against its own declared non-lossless accuracy
  delta from its receipt, and only if its screening-window selector evidence
  already passed); any suite item with a hard failure (crash, refusal, empty
  generation); any OOM at full occupancy with `--kv-resident 35260` and
  `--kv-ram-pool-mib 49152`; any slot refused; any correctness drift at full
  context vs the D1 outputs on the same prompts; sustained p99 > incumbent
  + 10%; thermal/power throttle events recorded.
- **Note on the recorded production mismatch**: live `--kv-resident 35260`
  vs documented `40960` (difference −5,700). This obligation qualifies the
  candidate against the LIVE production value; any change to 40,960 is a
  configuration change owned outside this ladder and must be recorded before
  it runs.
- **The 1,048,576-token C12 geometry is out of scope for this revision** and
  is carried as obligation D5. The earlier revision's C12 stage (C12 ×
  1,048,576 against an experimental off-state baseline, 4,875 min per pair)
  exceeded the production envelope and the window cap. No minute of it is
  budgeted in any window. If a future operation revives it, it must be
  re-scoped to a bounded window with its own statistical justification (§6)
  before any minute is budgeted.
- **Reject-early**: any accuracy or capacity failure → reject.

### Obligation D6 — combined-candidate qualification against the frozen incumbent

**Does not run in the 90-minute window.** Gates and thresholds unchanged.

- **Candidates**: the combined build of all D4 survivors that share a
  tree (B-track toggles in one engine; S-track toggles in the other), each
  individually toggled and then all-on, paired against the **frozen
  incumbent** (the production incumbent measured at session start, §5) —
  not against an off-state arm of the candidate build. The comparison
  answers the question that matters: does the combined build beat what
  production runs today?
- **Command**:

  ```sh
  # B-track combined (work/starfire/basalt @ dfde339 build):
  ./result-sf-starfire-candidates/bin/basalt serve --model <PACK> \
    <production config verbatim> --exp hc_scratch_report=1,hc_dup_report=1,\
gdn_lazy_after_experts=1,indexer_repr=i8g8   # only D4 survivors
  # S-track combined (sglang-patched build):
  ./result-sf-starfire-candidates-sglang-patched/bin/basalt serve --model <PACK> \
    <production config verbatim> --exp gdn_rec_narrow=1,qsa_verify_deep_stage=1,\
gu_lowm40=1,pair_ring=3
  ```

- **Budget** (per combined build; expected case is at most 2 builds,
  one per tree, and only if that tree contributed ≥ 1 D4 survivor) —
  unchanged, outside the window:
  - model loads: 2 × 15.0 = 30.0
  - qualification legs (production config, 2 ABBA cycles, n per §6):
    prefill 2 × 20.0 = 40.0, decode 2 × 60.0 = 120.0
  - frozen-suite re-run all-on (interaction check): 180.0
  - soak: 8 h wall-clock continuous mixed workload at production config,
    all-on; GPU-active contribution budgeted as 480.0 prefill + 2,880.0
    decode = 3,360.0 (the wall-clock window is not additive GPU work)
  - teardown/restoration: 6.0
  - **subtotal: 3,736 min per combined build** (of which 3,360 is the soak's
    GPU-active contribution inside an 8 h wall-clock window).
- **Stop criteria**: any crash, OOM, watchdog reset, or correctness drift
  during soak; any all-on combination whose frozen-suite score falls below
  the sum of the individually-qualified deltas (interaction failure); any
  thermal event during soak; combined median deficit > 2% vs the frozen
  incumbent.
- **Reject-early**: a combination that fails soak is rejected; individual
  components that already passed D4 remain qualified at their prior
  stage. A combination that fails the frozen suite but passes soak is
  rejected on accuracy grounds only.
- **Soak window accounting**: the 8 h soak exceeds the 90-min initial window
  (§4). It is planned as its own bounded window set — the soak runs
  unattended with telemetry, and the owner's window directive applies to
  interactive work; if the owner requires the soak inside bounded windows
  too, the soak is split into 8 × 1 h chunks with restoration between, and
  this figure is re-budgeted before execution. Recorded here as an open
  scheduling question, not resolved by this document.

## 8. Why the earlier plan was wrong (recorded, not hidden)

- The earlier revision's eight stage subtotals (240 + 43 + 438 + 744 + 187 +
  1,908 + 4,875 + 5,074) sum to **13,509 min = 225 h 09 min**, but its §4
  stated 27,929 min (465 h 29 min). The inflated figure came from the §4
  summary table, which re-multiplied per-candidate subtotals by planned
  candidate counts — and mis-recorded Stage 1, whose 240-min figure is
  already the eight-candidate total (8 × 30 min), as 240 per candidate
  × 8 = 1,920. This revision prints each stage's per-candidate figure,
  planned count, and stage total side by side so the sum is checkable by
  addition.
- Even corrected, the earlier plan spent 9,750 min (72% of its total) on a
  1M-token geometry outside the production envelope and 5,724 min on full
  occupancy for up to three candidates before any benefit demonstration.
  This revision eliminates both: the 1M geometry is obligation D5 and is
  withdrawn pending re-scoping, and full qualification is entered only by
  benefit-demonstrating candidates (obligation D4's gate).
- The earlier plan also assumed 3–4 ABBA cycles per comparison at full
  loads; §5–6 replace that with paired designs of justified sample size and
  baseline reuse, cutting per-candidate cost by ~75–80% at D1–D2 (D1: 438 →
  102 min; D2: 744 → 160 min) without losing statistical power. That
  reduction is real and is retained — but it is **not** what makes the 90-minute
  window possible, and it is not the reason for this revision's change.
- **The second error, and the one this revision corrects.** The earlier plan
  never asked whether the work fit the window it was authorized for. Its
  smallest unit of scheduleable work — a single kernel-parity comparison at
  one geometry — was already a multi-load operation, and its stated worst case
  was 8,772 min (146 h 12 min) against a 90-minute target. No amount of
  per-candidate optimization closes a gap of that order: even the cheapest
  stage in the corrected plan (D1, 102 min per candidate) exceeds the whole
  window on its own. The response is not to optimize further, and it is not
  to claim a bigger window. It is to **shrink the operation to what a window
  can actually answer**, state which obligations that leaves owed, and stop
  presenting deferred work as scheduled work.
- **What the earlier 146 h 12 min figure is now.** It is recorded in §9.3 as
  superseded. It is not a budget, a ceiling, or a plan for any window in this
  revision. Anyone quoting it as the cost of this ladder is quoting a number
  this document no longer asserts.
- **Not claimed by this revision.** The 90-minute window is an authorisation
  bound, not a demonstration that the work fits. §9.2 computes feasibility
  from recorded measurements and shows where a timebox is tight; it does not
  prove any timebox will be met on the first attempt. The first window's
  receipt is the evidence, and if the window overruns, the response is a
  smaller scope next time — never a longer window or a relaxed gate.

## 9. Budget totals

### 9.1 The authorized operation: 90-minute target, 120-minute ceiling

The budget of this revision is **one bounded screening operation**, not a
multi-day ladder. Its cost is fixed by the window, not by the candidate count.

| Item | Minutes |
|---|---:|
| Stage 1 — static analysis + CPU correctness (0 GPU min, CPU evidence) | 0 |
| Stage 2 — bounded initial screening window, target | 90 |
| Reserve to the absolute ceiling | 30 |
| **Absolute ceiling, including production restoration** | **120** |

- **Worst-case GPU minutes for the authorized operation: 90 target, 120
  ceiling.** This is the whole of it. There is no per-candidate multiplier on
  the window: the window's scope shrinks to fit, it does not grow to fit the
  candidates.
- The 30-minute reserve exists so that an overrun is absorbed by the reserve
  and not by the restoration budget or by a gate. Reaching the ceiling is a
  failed session (§4), not a partial success.
- Everything beyond this — D1 through D6 — is unbudgeted here by design. Their
  recorded per-candidate figures (102, 160, 492, 3,736 min; D5 withdrawn) are
  carried in §6 for the later authorized operation and are **not** part of
  this budget.
- **Superseded:** the earlier revision's 8,772 min / 146 h 12 min worst case
  and its 590–5,416 min planned-case range. See §9.3.

### 9.2 Timebox feasibility, computed from recorded measurements

Every timebox in §4's table is checked against a measurement that exists in
this repository. Where no measurement exists, the box is marked unproven and
the response is a smaller scope — not a bigger number.

**Model load — the dominant term.** Recorded on this host:

- weights `loaded 15.2GiB 5.3s`, ~10 s after start (`docs/FL01_HOST_PREFLIGHT.md`);
- serve-layer `loaded` at 7.79 s, first request 0.797 s after that
  (`docs/nightwatch/SERVE_LATENCY.md`);
- plain-step load-and-exit 4.6–5.5 s in all 21 plain steps
  (`docs/COMBUSTION_CAMPAIGN_R_RESULTS.md`);
- weights load 1.6–3.7 s, first serving / KV allocation by 7.5–8.0 s, release
  at 21.2–22.5 s (`results/campaign-h-ch-w1-r1/analysis/final_analysis.md`);
- readiness 503-while-loading then 200 at 13.6 s
  (`docs/overclock/OC05_COMBINED_AND_DEPLOYMENT.md`).

Spread across the fastest and slowest recorded figure: 4.6 s to 13.6 s. A cold
load with graph capture at the screening slot geometry is not directly
measured here, so the window budgets **2 min per cold load** — roughly 9–26×
the slowest recorded figure, and deliberately conservative rather than
optimistic. The earlier revision's 10.0 min per load is unsupported by any
recorded measurement and is not used (§2 note above); at 10 min, ten loads
would consume 100 min of a 90-minute window by themselves and the operation
would be arithmetically impossible before any candidate ran.

**Load count in the window.** The window pays cold loads only for legs that
need a full model. Kernel harnesses (S1–S4) run as prebuilt cached binaries
from a writable CWD and load no model. Counting conservatively:

| Load | Legs | At 2 min |
|---|---|---:|
| incumbent production-config leg | 1 | 2 |
| candidate leg (B-track toggles) | 1 | 2 |
| spare / retry | 2 | 4 |
| **budgeted cold loads** | | **8 min of the 90** |

Even at ten loads this is 20 min, leaving 70 min for measurement. The
budgeted figure is 8 min because the window's design is one incumbent leg and
one candidate leg, not a per-candidate load.

**What a load actually buys, in throughput terms.** Recorded production
figures for the same pack (`docs/release/FINAL_BENCHMARKS.md`,
`GENERATED_TABLES.md`): native decode 329.2 tok/s per session at C1 and
648.6 with speculation; prefill 15,407 tok/s at 8K and 31,108 tok/s at 32K;
fully occupied capacity 4,194,176 of 4,194,304 tokens at 1,426.2 tok/s
aggregate decode with 30,698 MiB peak VRAM. A 256-output-token decode at
329.2 tok/s is 0.78 s of generation. **This is why the window adjudicates no
throughput**: the measurement of interest is a fraction of a second against a
±1.5 tok/s run-to-run spread (`docs/nightwatch/SERVE_LATENCY.md`, CR04). Any
throughput claim from a 90-minute window would be noise. The window therefore
spends its minutes on exactness questions — bit-exactness, grant denials,
residency, allocator counters — which are deterministic and need no sample
size, and defers every throughput question to D1–D6.

**Harness cost.** The recorded harness convention is `max(12, 3×C)` mixed
requests, 256 output tokens, greedy, streamed
(`docs/release/BENCHMARK_METHODOLOGY.md`). At the screening geometry the box
for S1–S4 is 20 min for up to four toggles, i.e. ~5 min per toggle including
its parity comparison. Four toggles × 5 = 20 is exactly the box; a fifth
toggle would not fit and is deferred rather than squeezed in.

**Verdict per timebox.**

- Shutdown/preparation (5) — feasible; no recorded step in any of the five
  sources above approaches 5 min.
- Baseline measurements (10) — feasible; the incumbent leg's load is 2 min
  budgeted and the baseline recheck is a repeat of the same measurement.
- S1–S4 kernels (20) — feasible at four toggles, not at five. Scope shrinks,
  the box does not grow.
- B07/B10 memory (10) — feasible; both are reads of log lines and allocator
  counters emitted by a load the window already pays.
- B01 QSA (15) — feasible because it is **recording only**: the CPU check
  `tools/starfire/b01_qsa_evidence.py --check` ran end-to-end in the
  provenance pass (`results/foxfire-production-provenance-20261228.md` §S0.3,
  exit 0) and no GPU minute is claimed.
- AD1 drafting (15) — writing, not measuring; feasible.
- Restoration/health (15) — feasible; production restoration is the recorded
  503-then-200 readiness path plus the health checks, and §4 protects it from
  being cut.

**Where the window is genuinely tight.** The S1–S4 box at 20 min is the one
timebox with no slack: it is exactly four toggles at the full box. If fewer
than four S-track toggles are present in the window's builds the spend shrinks
and the unused minutes are **not** redistributed into throughput work, because
the window adjudicates no throughput. If more than four are needed, the
excess is deferred.

### 9.3 Superseded figures, recorded rather than deleted

These numbers are kept so that a reader of an older revision can see what
changed and why. **None of them is a budget of this revision.**

| Figure | Value | Status |
|---|---:|---|
| Revision 1's stated total | 27,929 min (465 h 29 min) | **arithmetically incorrect**, and superseded regardless |
| Revision 1's sum of its eight stage subtotals | 13,509 min (225 h 09 min) | superseded |
| Revision 2's worst-case ceiling | 8,772 min (146 h 12 min) | **superseded by this revision.** Not a budget, not a ceiling, not a plan for any window here |
| Revision 2's planned-case range | 590–5,416 min (9 h 50 min – 90 h 16 min) | **superseded.** The ladder it described is no longer the authorized operation |
| **This revision's authorized budget** | **90 min target / 120 min absolute ceiling, one window** | in force |

Why revision 2's 146 h 12 min was superseded even though its arithmetic was
correct: it was a budget for an operation nobody authorized and nobody could
run in the window that was authorized. Its own smallest scheduleable unit
(D1, 102 min per candidate) exceeded the entire 90-minute window. Correct
arithmetic on an impossible schedule is still an impossible schedule (§8).

### 9.4 What this budget does not claim

- It does not claim the 90 minutes will be met on the first attempt. §9.2
  shows every timebox is feasible against recorded measurements; feasibility
  is not a rehearsal.
- It does not claim any candidate qualified. The window produces survivors
  and deferrals. Qualification is D1–D6, later, separately authorized.
- It does not claim B01 was cleared. B01's real-activation obligation is
  deferred and unmet; the recorded CR-03 prior still says nothing screened
  clears it.
- It does not claim C16 or C12 capacity qualification. Both are deferred:
  C16 to D4, C12 to D5, and D5 is withdrawn pending re-scoping.
- It does not claim a throughput result of any kind.

## 10. Receipts: cost reporting per surviving candidate

Every window receipt records, per candidate that entered the window:

- candidate id, tree/build identity, toggle;
- disposition: **survived**, **rejected** (with the rule that fired), or
  **deferred** (with the D-id it was deferred to). These are three different
  outcomes and a deferred candidate is never recorded as rejected;
- minutes spent in each timebox of the window, against its timebox (§4), with
  the window's total measured against the 90-min target and the 120-min
  ceiling;
- the session identity block (§5) for every measurement;
- the pre-declared threshold and the measured result with CI;
- the reject-early rule that fired, or the advance decision with its
  justification;
- baseline reuse events: which measurements were reused, which rechecks
  fired, and any invalidation.

Aggregate reporting (the §9 tables) is derived from these receipts and must
reconcile against them. A candidate's minutes-to-death are never folded
into an aggregate without the per-candidate line existing.

## 11. Constraints honored while staging this plan

- No GPU command was run for any stage; every command above is a staged
  specification, not a record of execution.
- No service was restarted or stopped; the production unit
  `foxfire-qwen4.service` is referenced read-only.
- No routing was changed.
- Nothing was pushed; this document is a working-tree revision.
- Per receipts, GPU authorization is an explicit owner gate; the window
  executes only after §3's four preconditions are recorded, and the session is
  bounded by §4's 90-min target / 120-min absolute ceiling.
- **No GPU command was run to produce this document.** The commands of record
  in §7 are staged specifications. This revision was written from repository
  evidence only, and every figure it cites resolves to a file in this
  repository.
- The earlier revisions' totals (27,929 min, 13,509 min, 8,772 min / 146 h
  12 min) are recorded as superseded in §9.3 and are not asserted here. The
  only budget this revision asserts is 90 min target / 120 min absolute
  ceiling, and its feasibility arithmetic in §9.2 is shown so it can be
  checked against the cited measurements.
- **No correctness or final-qualification gate was weakened** to fit the
  window. The change is one of scope: what the window measures was reduced,
  and what it cannot measure was moved to the D-register with its gate, stop
  criteria and sample size intact (§6, §7).