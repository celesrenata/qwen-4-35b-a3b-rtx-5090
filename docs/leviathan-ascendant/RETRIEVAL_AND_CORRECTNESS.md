# Retrieval and correctness (LEVIATHAN ASCENDANT, Phase V)

Accepted trade-off (owner): E4 703/720 and 704/720 are accepted for the FP8 arms. This document does not claim FP8 is numerically equivalent to FP32. It records what the E4 data say, so the residual risk is stated rather than hidden.

## 1. Reconciling the 128K denominators

The earlier shorthand "FP32 267/267" was wrong. E4 pairs 720 slots (30 + 60 seeds at 128K and 32K batches, three projects per prompt). At 128K there are 90 prompts and **270 slots**. The FP32 reference arm gets **267 of 270** there (three slots fail: seed 2013 `spruce`, seed 2053 `raven`, seed 2054 `sable`). Every FP32-indexer arm of this campaign (R0 267, R1 267, FP32 H 267) matches the reference slot for slot at 128K. The FP8 arms score **261 of 270**.

| Context | Slots | Reference ok | FP8 (fp8b) ok | Reference-only ok | FP8-only ok | One-sided McNemar p |
|---|---|---|---|---|---|---|
| 32K | 360 | 354 | 355 | 4 | 5 | 0.746 |
| 128K | 270 | 267 | 261 | 7 | 1 | 0.035 |
| 256K | 90 | 87 | 87 (fp8b) / 88 (F8-H) | 2 / 1 | 2 / 2 | 0.69 / 0.875 |
| all | 720 | 708 | 703 (fp8b) / 704 (F8-H) | 13 / 12 | 8 / 8 | 0.25 |

The net 128K difference is six slots (7 lost, 1 gained). The fp8b screen and the F8-H run produce the **same eight discordant slots**. They share numerics and greedy decoding, so the second run is a determinism check and not an independent replication.

## 2. The eight discordant 128K slots

| Seed | Project | Needle depth | Reference | FP8 miss kind |
|---|---|---|---|---|
| 18 | indigo | 0.55 | ok | decoy code |
| 2004 | spruce | 0.85 | ok | decoy code |
| 2009 | indigo | 0.29 | ok | other |
| 2022 | spruce | 0.23 | ok | other |
| 2025 | iris | 0.86 | ok | decoy code |
| 2039 | willow | 0.20 | ok | decoy code |
| 2052 | glacier | 0.24 | ok | other |
| 2054 | sable | 0.25 | reference failed (decoy) | FP8 ok |

(Depths from `results/foxfire/e4_128k_depth.json`: replay of the probe's deterministic prompt builder.)

Observations from the existing artifacts, with `tools` replaying the probe's own deterministic prompt builder (`lv05_ctxprobe.build`):

* **One slot per seed.** The eight slots come from eight different prompts. No prompt lost more than one project. The other two projects in each prompt were answered correctly, so there is no whole-prompt failure.
* **Seven different projects**, no repeated name pattern other than indigo and spruce twice each.
* **Miss kind.** Four are the nearest decoy's code (a near-name project with a similar code), three are "other" (a code that is neither the target's nor a decoy's). A decoy answer is what a sparse selection that ranks a near-duplicate line above the true line would produce. The "other" answers are not specific to selection.
* **Prompt length.** All discordant prompts are 123.1K to 123.4K tokens. The whole 128K bucket is 123.1K to 123.5K, so length is not a discriminating variable inside the bucket.
* **Needle depth.** Depth fractions of the discordant slots: 0.20, 0.23, 0.24, 0.25, 0.29, 0.55, 0.85, 0.86. Four of the seven FP8 losses and the one FP8 gain (five of eight) fall in a 0.20 to 0.29 band that holds about 27 of the 270 slots. That window was chosen after seeing the data. At 32K the same analysis shows nine discordant slots spread over the whole range (0.04 to 0.96) with one in the 0.20 to 0.29 band.
* **Cache or partition boundary.** None of the discordant slots was tied to a boundary I could identify. The 128K runs use one server per context with `--max-running 1`, so no slot partition or loan is involved.

## 3. How much weight the p = 0.035 carries

* Three context buckets were examined, so the Bonferroni-adjusted value is about 0.105. The pooled 720-slot comparison is 12 vs 8, p = 0.25.
* The same evaluation set has been used repeatedly across PHOENIX and this campaign (FP8 original budget 693, doubled budget 703, QSA 699, FP32 arms 706 to 708). Optional stopping and repeated looks inflate a bucket-level result.
* The 0.20 to 0.29 depth cluster is post hoc and appears in one bucket only.
* The 32K and 256K buckets show no loss.

Conclusion: the evidence is consistent with a small, FP8-specific increase in near-duplicate (decoy) retrievals at about 123K tokens of context, and it is also consistent with ordinary behavioural differences. It does not establish a context-length-dependent defect, a depth sensitivity, or a boundary defect. No fix is attempted. The 128K bucket is carried as a documented residual risk: about 2.2 percentage points lower slot accuracy than FP32 (96.7 % against 98.9 %) on this synthetic needle task, with decoy-type misses.

## 4. Practical system-level effect

Corpus (185 tasks, three matched runs per arm): F8-D 148 against RC2 147, McNemar p = 1.0. The 128-K group tasks give three lost and one gained validated tasks (`toolcall-128-009` gained; `codeedit-128-004`, `toolcall-128-001`, `toolcall-128-017`, `toolcall-128-018` lost against RC2 run 1; `needle-32-000` and 32K tool calls also moved). At the task level the FP8 gains and losses cancel. The retrieval risk is therefore accepted as measured and monitored, not extrapolated into a claim of lower task accuracy.

## 5. Other correctness checks

| Check | Result |
|---|---|
| D3 (tool-call grading) F8-D, F8-H | equal to incumbent on all rows |
| D4 tool failures | identical to the incumbent: destr-009, 010, 011 `fabricated_execution` (known baseline failures, kept in the historical record). No new critical failure. |
| Corpus finish reasons F8-D | no `length` finishes, no HTTP errors, no timeouts (185 of 185 completed) |
| Reply equality, ring depth 33 vs 256 (6 requests incl. 29K-token recalls) | 6 of 6 bitwise identical |

Sections below are filled from the Phase V runs (concurrent occupied-context retrieval, cancellation, warm prefix, 512K and 1M retrieval).

## 6. Phase V: occupied-context retrieval, isolation, cancellation, warm prefix

Probe: `tools/phoenix/conc_probe.py` (job wrapper `tools/phoenix/jobs/job_conc.sh`). One server boot with the profile's own flags. Each session gets its own needle prompt (`lv05_ctxprobe.build`, distinct seeds, about 97.5 % of the slot context less 6,000 output tokens). Each reply is graded per project name (exact code only). A miss whose code belongs to another session's prompt counts as cross-session contamination. Results are in `results/foxfire/conc/`.

| Profile | Phase | Sessions × tokens | Slots ok | Contamination | Notes |
|---|---|---|---|---|---|
| F8-20 | A concurrent | 20 × about 246K | 56 / 60 | 0 | FP32 H on the same first 16 prompts: 45 / 48; F8 on those 16: 45 / 48 |
| F8-20 | B cancel 2 mid-prefill | 18 survivors + 2 fresh | 52 / 54, 5 / 6 | 0 | `end=cancelled` lines from the engine; no errors |
| F8-20 | C cold then warm | 3 × 253K | 18 / 18 | 0 | warm 0.7 to 0.9 s, 253,4xx of 253,4xx tokens cached |
| F8-12M | A concurrent | 12 × 1.005M | 30 / 36 | 0 | all misses are decoys |
| F8-12M | B cancel 2 mid-prefill | 9 graded + 2 fresh | 25 / 27, 5 / 6 | 0 | one survivor HTTP 500 from the RAM guard |
| F8-12M | C cold then warm | 2 × 1.031M | 12 / 12 | 0 | warm 1.3 and 0.9 s; 1,031,014 and 1,031,320 tokens cached |
| F8-12M | D 512K sequential | 4 × 513K | 10 / 12 | 0 | one decoy, one other |

* **Slot isolation / cross-session contamination: none observed** in 144 graded slots at 20 occupied slots and 99 at 12 occupied slots (including the first probe's earlier warm-phase reads). This is the directive's "cross-session contamination" criterion and it is not triggered.
* **Systematic failure at a context length: not shown** by these data. F8-20 at 250K matches FP32 H on identical prompts (45 / 48 each). The 128K bucket result (section 2 and 3) stays a documented watch item.
* **Prefix restore.** Warm reads of identical prompts hit the idle slot's cache at 253K and 1.03M tokens (cached counts are the engine's own `done` lines) and give the same replies. Restore from host RAM after eviction was not forced as a separate test; the 1M phase shows `KV pool: ... idle conversation ... left VRAM to RAM` lines, so eviction and re-admission happened under load, and the later reads graded without a contamination.
* **Not measured:** an FP32 comparator at 512K and 1M, FP8 vs FP32 at 64K, forced prefix restore after eviction, 24/32-session isolation (infeasible).
