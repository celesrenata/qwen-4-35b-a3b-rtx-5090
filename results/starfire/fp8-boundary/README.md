# FP8 selection divergence · January 1, 2027

**The observed boundary divergence is explained by E4M3 rounding and the optional wider selection budget.** No storage or reader defect was detected in the tested migration. Keep shared N64 as the STQ baseline and keep the FP8 indexer experimental. No runtime patch or deployment change was made.

## Why the difference starts here

The selector admits 512 complete blocks of four cells and always includes the unfinished tail. From 2,049 through 2,051 cells the extra one to three cells are still in that tail. At **2,052 cells (zero-based position 2,051)**, 513 full blocks compete for 512 places. With x1, rounding can change which block is excluded. With x2, verification can retain all 513. Prompt selection stays at x1.

At that position, layer 3 of the first watched stream reported 512 selected blocks for fp1 and 513 for fp2 despite the same unrounded block-1 score, 52.2104. Rounding changed the score to 51.5125. It did not change membership of that particular block at this row. Across the watch run, x1 rounding changed block-1 membership in 19 of 950 records. The two x1 boundary windows first changed output at positions 2,054 and 2,052. The x2 comparison to standard FP32 first changed at 2,051 in both windows. No observed earlier output drift.

## Causal check

The isolated control applies E4M3 rounding at the pooled-key writes while keeping FP32 storage and readers. At each budget the rounded control and byte-backed migration produced identical full-vocabulary score files for **1,664 ordinary rows and 256 separately instrumented rows**. Each row contains 248,320 log probabilities. The paired watch records were also identical, including scores, ranks, cutoffs and membership. All 5,700 records met the expected width, block-count and watched-membership rules. The original six score-file comparisons reproduced the previous campaign exactly.

Changing only the budget on unrounded FP32 changed 56 of the original 320 top picks. The old x2 comparison combined that effect with rounding. The diagnostic resolves the observed effect on these paths. It cannot rule out unrelated bugs or test unobserved workloads.

## Broader validation

The seven additional Firebreak workload streams contributed 1,344 teacher-forced positions. The original 320 and watch diagnostics are excluded from this table. KL is reference to candidate. PPL is candidate perplexity divided by reference perplexity.

| Reference → candidate | Same top pick | Mean KL | PPL ratio |
|---|---:|---:|---:|
| FP32 x1 → FP8 x1 | 1,053 | 0.9843 | 1.0168 |
| FP32 x2 → FP8 x2 | 1,107 | 0.7843 | 1.0255 |
| FP32 x1 → FP32 x2 | 1,056 | 1.0605 | 1.0100 |
| FP32 x1 → FP8 x2 | 1,019 | 1.1492 | 1.0357 |

FP32 x1 predicted 418 actual next tokens correctly, FP8 x1 predicted 412 and FP8 x2 predicted 416. The overall PPL direction is sensitive to which streams are included. At the 16,384 start, the 448 rows alone showed PPL increases of 23.77% and 21.04% versus FP32 x1. Dropping each stream in turn still left increases of at least 13.21% and 10.30%, respectively. These are correlated prompt continuations. The seven streams do not establish general coding quality or long-context accuracy.

**Engineering decision.** Keep the reference path. The diagnostic patch is for attribution only. Increasing the budget is not a reliable remedy. Prioritize independent long-context retrieval and coding completions at 16K and above, and compare routing overlap at fixed budget before changing selection policy. Use the byte-versus-rounded test as a regression gate separately from model quality.

[Method and build](METHOD.md) · [Score summary](summary.txt) · [Depth sensitivity](sensitivity.txt) · [Watch audit](traces.txt) · [Prior run checks](provenance.txt) · [Full row comparisons](rows.csv) · [Offline verification](verify.sh)

All GPU work completed in the queue. The automatic resume and live inference check passed. The original worktrees and serving configuration were preserved.
