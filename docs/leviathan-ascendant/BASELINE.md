# Baseline
Reference configuration and numbers as given in `DIRECTIVE.md` (deployed `crown-rc2-pf8192`: rc2 `54917840…`, R0M-KV `713ac2fb…`, 6 x 149,504, NVFP4 KV, FP32 indexer, DFlash2 depth 8, `--prefill 8192`, PROMPT_WHOLE, 10,240 experts; Profile H `crown-rc2-hc16x256k` qualified).
## Matched re-measurement (same day, same card, interleaved with the candidate)
Jobs `20261213-225924` and `-225926` (`f8d-c2`, `f8d-c4`): the deployed engine and line, corpus runs "Rp2-r5/r6" (the historical runs are Rp r1 to r4).
| | Rp r1 to r4 (historical) | Rp2 r5 | Rp2 r6 |
|---|---|---|---|
| validated | 147 x4 | 147 | 147 |
| wall s | 333.0 to 335.1 | 331.5 | 335.8 |
| validated tasks/GPU-h | 1,582.6 (median) | 1,596.4 | 1,576.0 |
| completion tokens | 71,896 | 71,896 | 71,896 |
Stream probe on the same engine (`results/foxfire/stream_Rp2.json`): single 715.7 tok/s (historical 703.5), aggregate 829.9 / 1,178.6 / 1,297.0 at 2 / 4 / 6, prefill 21.2K to 32.3K (8K), 37.8K to 38.4K (32K), 37.1K (100K). The matched controls sit within 2 % of the historical values, so the matched numbers are used for ratios below and the historical ones for the reference table.
Profile H (FP32) reference numbers are those of `docs/phoenix/CAPACITY_PROFILE.md` (corpus 147 x3, 400 to 402 s, 1,320 tasks/GPU-h, E4 706/720, stream single 705.2, aggregate 789 / 1,142 / 1,302).
Native single-stream decode (332.4 tok/s, historical) was not re-measured: no candidate decision depends on it, and `cr14_stream` does not run a spec-0 arm in this configuration.
## GPU ledger
By the runner log, GPU jobs from 2026-12-13 09:00 to the start of this campaign total 8.81 h, of which part is CROWN CR-15 closeout work preceding PHOENIX; the owner's own count (about 4.2 h left of 12) is used as the budget. Per-phase spending is reported in `FINAL_REPORT.md`.
