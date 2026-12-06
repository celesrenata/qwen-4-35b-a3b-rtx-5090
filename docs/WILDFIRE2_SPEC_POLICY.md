# WILDFIRE II section 8: offline speculation-policy simulator
CPU only. A model, not a measurement, and **no controller is deployed or proposed for deployment**. Code `tools/wildfire/spec_policy_sim.py`, inputs `results/wildfire/wildfire2/spec-policy-inputs.json`, committed output `results/wildfire/wildfire2/spec-policy-report.json` (`python tools/wildfire/spec_policy_sim.py report [--write]`), tests `tests/wildfire/test_spec_policy_sim.py` (13).

## Model
- **Verification geometry.** An iteration verifies R rows (sum of the sessions' window widths) and costs `a + b*R` ms. Fit on the corrected Campaign H scheduler medians of the non-speculative host cells (rows = sessions there; iteration-weighted least squares over 11 points): a = 2.67 ms, b = 0.551 ms per row. MTP2 iterations are checked, not fitted: the model over-predicts them by 12 to 28 % because rows of one session share experts (reuse 0.20 to 0.39), a term the rows-only model lacks.
- **Drafting cost.** MTP: 0.584 ms per sequential step (Campaign O O-02), (max width - 1) steps per iteration. Prompt lookup: 0. DFlash2: one block call of `dflash_block_ms`, an **unmeasured assumption** (1.5 ms).
- **Observed acceptance.** First-draft acceptance q1 = 0.879 (H-06), later drafts q1 * rho^(j-1) with rho = 0.9 (assumption; only q1 is measured). Committed tokens per window = accepted prefix + verifier token (the `spec_sim.py` rule).
- **Queue pressure, fairness, latency.** Score = aggregate^(1-lam) * slowest-session-rate^lam, lam = lam0/(1+queue). Constraints: every session at least `floor_tok_s` (30), Jain index at least 0.8. Both are plan parameters, not measurements.
- **Memory.** rows * `verify_mib_per_row` <= free - reserve (free 9,828 MiB, the H minimum; per-row scratch **unmeasured**, so the constraint is inert at its default of 0 and tested with a nonzero value).
- **Objectives.** Committed tokens per GPU ms, and validated tasks per GPU hour = 3600 / (prefill_s + tokens_per_task / aggregate_tok_s) x validity. Lossless speculation has validity 1.0, so both objectives rank the lossless policies the same until a task-quality difference is supplied.
- **Hysteresis.** A width change needs a predicted score gain above `hysteresis` and `dwell` iterations since the last change; the estimate of q1 is an EWMA of observed first-draft outcomes.
- **No session-count rule.** Session count enters only through R. A test shows the point where direct decoding wins moves with acceptance and with the per-row cost.
- **DFlash2** is excluded from selection (`dflash_qualified` false); it can be simulated with `allow_unqualified` and is marked so. WILDFIRE II does not classify DFlash2 as qualified.

## Calibration residuals (predicted against corrected Campaign H, aggregate tok/s)
| arm | sessions | measured | predicted | error |
|---|---:|---:|---:|---:|
| non-speculative, steady (scheduler rows per busy second) | 1 / 2 / 4 | 301 / 488 / 744 | 310 / 530 / 821 | +3 / +9 / +10 % |
| non-speculative, burst medians | 1 / 2 / 4 / 6 | 302 / 461 / 685 / 832 | 310 / 530 / 821 / 1,004 | +3 / +15 / +20 / +21 % |
| MTP2, burst medians | 1 / 2 / 4 / 6 | 387 / 519 / 765 / 894 | 431 / 689 / 981 / 1,143 | +12 / +33 / +28 / +28 % |
The model over-predicts scaling. The burst figures include ramp-up and stagger the iteration model has no term for, and the MTP2 gap includes the within-session reuse effect. Absolute rates from this model are not claims. Only comparisons between policies under the same inputs are used below, and they are sensitive to the inputs (last table).

## Results at the measured inputs (uniform sessions, empty queue)
| sessions | best policy | direct | MTP2 | MTP4 | adaptive |
|---:|---|---:|---:|---:|---|
| 1 | adaptive, width 3 | 310 | 431 | 463 | 469 |
| 2 | adaptive, width 3 | 530 | 689 | 695 | 721 |
| 4 | adaptive, width 3 | 821 | 981 | 927 | 985 |
| 6 | MTP2 (adaptive picks width 2) | 1,004 | 1,143 | 1,044 | 1,143 |
| 8 | MTP2 | 1,130 | 1,245 | 1,113 | 1,245 |
Speculation stays ahead of direct decoding through 8 sessions at the measured acceptance; the model's MTP2 gain falls from +39 % at 1 session to +14 % at 6 (corrected measured: +28 % at 1 and +7.5 % at 6). The uncorrected "about 0 % at 6" of Campaign H came from the doubled rates and is not reproduced. Prompt lookup equals direct on novel text (no hits) and wins only where a workload supplies hits (`lookup_hit`).

Sensitivity of the best policy (sessions 1 / 2 / 4 / 6 / 8): acceptance 0.6 gives MTP2, MTP2, MTP2, **direct**, direct; 0.95 gives MTP4 then adaptive; a 2x per-row cost gives adaptive, adaptive, MTP2, MTP2, MTP2; a 3x drafter step gives MTP2 everywhere. The switch point is a function of acceptance and verification cost, which is why no fixed "off at 2 or 6 sessions" rule is supported.

## Hysteresis on a shared trace (2,400 iterations, occupancy 1/2/4/6 in blocks of 200, first-draft acceptance 0.88 with drops to 0.55, noise 0.05)
| policy | tokens per GPU ms | slowest-session tok/s (expected) | width switches |
|---|---:|---:|---:|
| fixed direct | 0.821 | 205 | 0 |
| fixed MTP2 | 0.921 | 231 | 0 |
| fixed MTP4 | 0.810 | 204 | 0 |
| adaptive, no hysteresis (h 0, dwell 1) | 0.910 | 251 | 181 |
| adaptive h 0.03, dwell 50 | 0.838 | 241 | 9 |
| adaptive h 0.10, dwell 100 | 0.827 | 214 | 1 |
Hysteresis removes the oscillation (181 to 9 to 1 switches) at a cost in tokens per ms from estimator and dwell lag. On this trace fixed MTP2 has the best aggregate and adaptive depth the best slowest-session rate (it optimizes the weighted score, not tokens per ms alone). **The evidence does not show that an adaptive controller beats fixed MTP2 on aggregate throughput**, so none is proposed. The simulator is the instrument for deciding that once Plan D measures DFlash2 acceptance and cost and Plan B gives per-iteration geometry cost with MTP rows.

## What would change the model
- A fit of iteration cost on (sessions, rows per session) once node-level traces separate expert reuse from row count.
- Measured per-row verify scratch (activates the memory constraint) and DFlash2 block cost and validity (Plan D).
- Acceptance by task class and depth beyond 2: only q1 at depth 2 is measured, depth 4 acceptance is the assumption rho.
