# WILDFIRE II: Campaign H findings, preserved (directive section 1)

Recorded as listed in the directive. Source: `docs/CAMPAIGN_H_RESULTS.md` (evidence commit `ba19013`; raw evidence `results/campaign-h-ch-w1-r1/raw`, manifest `raw-manifest.sha256`, 589 files, verified unchanged). Nothing below edits the original reports, failed verdicts, authorization records or hashes.

| # | Finding | Value | Basis |
|---|---|---|---|
| 1 | 8K NVFP4 native decode (speculation off) | 312.7 tok/s median | server per-request rate, H-06, 7 requests |
| 2 | 8K NVFP4 MTP2 | 470.5 tok/s | server per-request rate, H-06 |
| 3 | 8K FP16 MTP2 | 474.7 tok/s | server per-request rate, H-06 |
| 4 | 128K NVFP4 MTP2 | 427 tok/s | server per-request rate, H-07, 3 requests |
| 5 | 128K time to first token | 38.1 s | H-07 |
| 6 | Genuine packed target verification | 97.6 to 99.3% of concurrent iterations | scheduler events, 2 or more sessions (5.4) |
| 7 | DFlash2 natural proposals | 940 recorded, 849 accepted, no prompt lookup | H-02, 227 windows (5.1) |
| 8 | Independent replay of the DFlash2 first draft | 28 of 28 draft tokens, 47 of 47 compared stages within tolerance | H-03 NumPy replay (5.2) |
| 9 | Minimum observed diagnostic free VRAM | 9,828 MiB | H-03 (5.3); campaign-wide minimum 9,810 MiB (H-02) |

Items 1 to 4 were re-derived through the canonical throughput accounting (`results/campaign-h-ch-w1-r1/analysis/correction-1/`): the server's committed-token medians are 312.7, 470.5, 474.7 and 427.0 tok/s, so they are not affected by the aggregate-window defect (the client rate of the same requests is 1.9 to 2.1 times higher and was not the quoted figure). Only the concurrency window aggregates of 5.4 were wrong, and they are corrected in the append-only correction (`docs/CAMPAIGN_H_RESULTS.md`, Correction section).

## What these findings do not establish
- **DFlash2 performance is not qualified.** Findings 7 and 8 are proposal counts and arithmetic agreement of the first draft on 2 tasks. They are not end-to-end speculative correctness, throughput, latency or task quality against direct decode and MTP2. H-02 reconciliation FAILED (1076 committed against 1082 delivered; 14 unlogged tokens after window 77 in co-merge and a 1-token overlap after window 214 in co-wordfreq; cause unknown). The H-03 PROCEED verdict is arithmetic only, within its documented scope.
- **GRIDLOCK is not resolved.** Campaign G's flat aggregate from 2 to 6 sessions (about 81 tok/s off, 125 to 130 MTP) remains after the accounting correction. Campaign H scaled at the same session counts. The cause of the difference is open (section 3 of the directive).
- **The failed restoration verdict stays failed.** The independent verifier's `RESTORE_FAILED` (exit 1, 12 of 13 checks passed, observer false positive on the `no_experimental_process` check) is not an independent certification of restoration and has not been re-run. The verdict file is unchanged.
- The 32K reference row in the progression table is a Campaign F cell on a different build and workload, not a matched measurement.
