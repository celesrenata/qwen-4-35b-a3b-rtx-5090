# LV-02A scheduler audit (2026-12-10)

Engine: basalt-lv02 `/nix/store/xdvpjn8cijcmdrlsdr3w3xfzr54mzny7-basalt-qwen4-lv02-0.7.2` (bin sha256 7f9e617f...382c, patches 0001-0011), control env Fbal, `--spec 8 --drafter dflash2`, stats on (`BASALT_QWEN4_LV02_STATS`).
Data: gpuq job `20261210-124010-lv02a2-profile` (succeeded, every check ok, corpus 185/185 ok, wall 337.7 s). It replaces job `20261210-013906-lv02a-profile`, whose engine counted plan groups (at most 8 entries each) as experts; see the correction in `LV02_SPECULATIVE_THROUGHPUT.md` section 1. Parity of the counting kernel against its CPU reference: job `20261210-130045-lv02-parity2`.
Files on esnixi: `/var/lib/foxfire/leviathan/lv02/lv02a2-profile/{stats-corpus,stats-probe}.jsonl`, summaries next to them (the first profile stays in `lv02a-profile`).
Tools: `tools/leviathan/lv02_stats.py summarize|whatif|union-table`.

## Is verification already grouped by expert?

Yes, by source and by measurement. The router writes a resident plan grouping each layer's entries by expert (`DmPlan` start/dst/tok), and the grouped kernels read each expert's weights once per group. The engine counter (`lv02_plan_stats`) reads that plan: in every one of 9,569 windows, histogram groups equal unique experts and entries equal rows x k, and the GPU parity test checks the unique count against a CPU count of the routed ids. No routing or sorting stage is missing.

## Measured multiplicity (185-task corpus, six workers)

| concurrency | windows | rows/window | rows per expert | union per layer | model U(R) | measured / model | idle block rows | MB unique weights per committed token | committed tokens per GPU ms |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 482 | 4.66 | 1.67 | 22.3 | 34.7 | 0.64 | 0.40 | 412 | 0.72 |
| 2 | 181 | 9.69 | 1.86 | 41.7 | 66.7 | 0.63 | 0.46 | 388 | 1.14 |
| 3 | 366 | 13.18 | 2.04 | 51.7 | 85.9 | 0.60 | 0.51 | 357 | 1.33 |
| 4 | 63 | 14.84 | 2.14 | 55.5 | 94.7 | 0.59 | 0.53 | 344 | 1.31 |
| 5 | 392 | 21.73 | 2.29 | 76.0 | 125.9 | 0.60 | 0.56 | 319 | 1.57 |
| 6 | 2859 | 26.26 | 2.45 | 85.9 | 143.0 | 0.60 | 0.59 | 302 | 1.73 |

spec_probe2 kinds at concurrency 6: 3.52 rows per expert, measured/model 0.44, 196 MB per committed token, 2.30 tokens per GPU ms.
GPU ms = window_ms + draft_ms. Model U(R) is DraftCost's independent-uniform union E(1-(1-k/E)^R), E=256, k=8.

Findings:
- The measured union is 0.44-0.65 of the uniform model at every width. Rows of one sequence (a slot's drafts) and of concurrent requests share experts well beyond chance, so DraftCost's U(R) overprices draft rows. LV-02B A1 replaces U(R) with this measured table.
- Padded rows: 0. Graphs are exact-R and `trimmed` was 0 in all 9,569 windows.
- Group splits: 0. GroupPolicy cut no round into more than one group (corpus 0/4343, probe 0/5226), so no round reads the same experts twice across groups. `whatif` finds nothing to merge (bytes saved 0).

## What-if: choosing which ready slots verify together

Token routing is fixed, so reordering tokens cannot change a union. The only freedom left is which ready slots join a round. Every round already verifies all ready slots in one group. Removing slots from a round raises unique weight bytes per committed token (412 MB at one slot against 302 MB at six) and lowers committed tokens per GPU ms (0.72 against 1.73). Any skip policy (fairness bound N rounds) therefore moves away from the measured optimum. Admission is not the limiter either: the corpus ran at concurrency 6 in 2859 of 4343 windows.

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
