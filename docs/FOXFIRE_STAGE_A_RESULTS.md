# FOXFIRE Stage A results: evidence repair and timing audit

Base commit `ffedbb9`. CPU only. `tools/wildfire/campaign.py` is unchanged (sha256 `d37f3add...fe02f5`).

## Checks
| command | exit | result |
|---|---:|---|
| `bash tools/wildfire/run_checks.sh` (pytest) | 0 | 1417 passed, 2 skipped |
| `bash tools/wildfire/run_checks.sh` (deploy shell tests) | 0 | passed 18, failed 0 |
| `bash tools/wildfire/run_checks.sh` (overall) | 0 | `run_checks: exit=0` |
| `shasum -a 256 -c ../SHA256SUMS` in `results/campaign-g-cg-w1-r1/raw` | 0 | every original raw file OK |
| `shasum -a 256 -c ANALYSIS_SHA256SUMS` in `analysis/` | 0 | every original analysis file OK |
| `git diff --stat ffedbb9 -- results/campaign-g-cg-w1-r1/raw results/campaign-g-cg-w1-r1/analysis` (excluding `correction-1/`) | 0 | empty |

## Parser
`spec_counters.parse_done_lines` reads `[server] sN done` and batch `DONE` lines (tagged `format`). Real logs: 8K 7 of 7 lines, 128K 3 of 3, `tg` equal to client `completion_tokens` in every request; `done_gate` fail before, pass after.

## Recovered evidence
| arm | ctx | KV | spec | decode t/s (server) | result |
|---|---:|---|---:|---|---|
| GL-M8K s0 | 8192 | FP16 | 0 | 284.7 to 297.3 | recovered_no_speculation |
| GL-M128K s0 | 131072 | NVFP4 | 0 | 287.8 to 294.8 | recovered_no_speculation |

The arms differ in KV precision as well as context, so the similar rates do not establish context-length invariance under identical precision. No MTP measurement exists and none is derived. Details: `docs/CAMPAIGN_G_ANALYSIS_CORRECTION_1.md`.

## Corrected single-session rates (tok/s)
| figure | original | corrected (warmed, server decode union) | cause |
|---|---:|---:|---|
| GL-A s0 level 1 | 624.0 | 311.7 | tokens generated before the first content stamp counted in the numerator |
| GL-B s0 level 1 | 816.4 | 315.5 | same |
| GL-B MTP2 level 1 | 1,331.9 | 448.5 | same |
| warm single request | 283 | 311.7 decode, 282.6 whole request | whole-request interval includes prefill and thinking-phase time |

Cold initialization (7.8 to 8.5 s, inferred) is a separate column. Reconciliation of every numerator and denominator: `docs/GRIDLOCK_TIMING_AUDIT.md`.
