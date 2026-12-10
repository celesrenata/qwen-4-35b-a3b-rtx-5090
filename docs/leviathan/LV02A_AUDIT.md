# LV-02A scheduler audit (2026-12-10)

Engine: basalt-lv02 `/nix/store/1ipxhb0grxjdlzrzk805pv7w4dwdq1v5-basalt-qwen4-lv02-0.7.2` (bin sha256 edd90dc1...9c03), control env Fbal, `--spec 8 --drafter dflash2`, stats on (`BASALT_QWEN4_LV02_STATS`).
Data: gpuq job `20261210-013906-lv02a-profile` (state unsuccessful: its corpus window floor of 5000 was set above the 4339 windows a 185-task corpus produces; every invariant check passed, corpus 185/185 ok, wall 342.7 s).
Files on esnixi: `/var/lib/foxfire/leviathan/lv02/lv02a-profile/{stats-corpus,stats-probe}.jsonl`, summaries next to them.
Tools: `tools/leviathan/lv02_stats.py summarize|whatif|union-table`.

## Is verification already grouped by expert?

Yes, by source and by measurement. The router writes a resident plan grouping each layer's entries by expert (`DmPlan` start/dst/tok), and the grouped kernels read each expert's weights once per group. The engine counter (`lv02_plan_stats`) reads that plan: in every one of 9,484 windows, histogram groups equal unique experts and entries equal rows x k. No routing or sorting stage is missing.

## Measured multiplicity (185-task corpus, six workers)

| concurrency | windows | rows/window | rows per expert | union per layer | model U(R) | measured / model | idle block rows | MB unique weights per committed token | committed tokens per GPU ms |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 478 | 4.68 | 1.67 | 22.4 | 34.8 | 0.64 | 0.40 | 412 | 0.71 |
| 2 | 178 | 9.62 | 1.84 | 41.8 | 66.3 | 0.63 | 0.46 | 392 | 1.13 |
| 3 | 363 | 13.26 | 2.02 | 52.5 | 86.7 | 0.61 | 0.51 | 361 | 1.33 |
| 4 | 72 | 15.28 | 2.14 | 57.1 | 97.1 | 0.59 | 0.53 | 348 | 1.31 |
| 5 | 387 | 21.61 | 2.25 | 77.0 | 125.3 | 0.61 | 0.56 | 324 | 1.57 |
| 6 | 2861 | 26.26 | 2.39 | 88.0 | 143.0 | 0.62 | 0.58 | 309 | 1.71 |

spec_probe2 kinds at concurrency 6: 3.13 rows per expert, measured/model 0.50, 217 MB per committed token, 2.31 tokens per GPU ms.
GPU ms = window_ms + draft_ms. Model U(R) is DraftCost's independent-uniform union E(1-(1-k/E)^R), E=256, k=8.

Findings:
- The measured union is 0.50-0.65 of the uniform model at every width. Rows of one sequence (a slot's drafts) and of concurrent requests share experts well beyond chance, so DraftCost's U(R) overprices draft rows. LV-02B A1 replaces U(R) with this measured table.
- Padded rows: 0. Graphs are exact-R and `trimmed` was 0 in all 9,484 windows.
- Group splits: 0. GroupPolicy cut no round into more than one group (corpus 0/4339, probe 0/5145), so no round reads the same experts twice across groups. `whatif` finds nothing to merge (bytes saved 0).

## What-if: choosing which ready slots verify together

Token routing is fixed, so reordering tokens cannot change a union. The only freedom left is which ready slots join a round. Every round already verifies all ready slots in one group. Removing slots from a round raises unique weight bytes per committed token (412 MB at one slot against 309 MB at six) and lowers committed tokens per GPU ms (0.71 against 1.71). Any skip policy (fairness bound N rounds) therefore moves away from the measured optimum. Admission is not the limiter either: the corpus ran at concurrency 6 in 2861 of 4339 windows.

Result: LV-02A closes negative. No admission or grouping change is implemented.

# LV-02B fixed vs adaptive depth (screens, same binary per screen)

Metric: committed tokens per GPU ms (sum committed / sum(window_ms + draft_ms)), mean over concurrency 1, 2, 4, 6, spec_probe2 five kinds, stats on. Noise is the spread between the two control repeats. An arm wins only if it beats control by more than twice the noise with no cell worse than twice the noise.

| arm | screen1 (job 20261210-045405-lv02b-screen) | screen2 (job 20261210-060843-lv02b2-screen) |
|---|---|---|
| C0 control `--spec 8` (mean of C0a, C0b) | 1.611 (noise 2.3%) | 1.571 (noise 2.6%) |
| C1 `BASALT_EXP_DRAFT_COST=1` | +0.25% | +2.0% |
| S6 `--spec 6` | -0.7% | +1.75% |
| S4 `--spec 4` | -3.4% | -3.2% |
| A1 `BASALT_QWEN4_LV02_ADAPT=1` + measured union | -8.8% (greedy-stop defect) | +1.3% (fixed, engine 6cb7dc36...) |

Neither screen has a winner, so no corpus repeats ran. A1 and C1 give the same greedy hashes as control at concurrency 1, 2, 4 and 6 (jobs 20261210-045405-lv02b-eq and 20261210-060843-lv02b2-eq). Depth 8 full windows stay. A1 stays opt-in.
