# S0.32 results • 29 December 2026

Keep the original FOXFIRE release. S0.32 implemented confidence- and graph-aware group trimming with selective prewarming. The first wave after READY improved in all 21 concurrent cells. Across 28 cells pooled decode rose from 780.17 to 908.42 tokens/s (+16.44%). The second wave gained 3.46%. The third wave was effectively flat at 991.26 versus 990.22 tokens/s (−0.10%). Third-wave 1K × 4 dropped 15.9% with zero captures in both builds and 563 accepted drafts in both. No unique cause established. Avoid global promotion on a single sample per state.

The 56 independent launches covered 168 waves and 89,266,176 cold prompt tokens. Every one of 609 generated sequences matched stock. Runtime batch captures fell from 759 to 63 on the first pass and 41 to 6 on the third. Startup increased from 6.060 to 6.394 seconds on average. Cold submission-through-completion time totaled 672.89 vs 667.59 seconds. Including process launch this became 842.58 vs 846.62 seconds. Over the full three passes with startup stock took 2163.37 vs 2169.19 seconds of measured time.

See METHOD.md, matrix.csv, totals.txt, results.txt and foxfire-s032.patch. Source patch dry-run checked against S0.14/base. All production changes were temporary. The guarded outage lasted 1h 15m 47s and the original Basalt SHA-256 was confirmed after restore. See restored.txt and smoke.txt.
