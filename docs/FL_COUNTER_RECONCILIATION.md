# FIRST LIGHT counter reconciliation

`docs/FL01_RESULTS.md` line 32 (the MTP row) reads: `29 rounds of 4, 27 of 29 drafts accepted (0.931), 1.93 tokens per round; accepted per round 0:4, 1:24, 3:1`. The raw lines are in `results/firstlight/fl-01-r2/fl-01/greedy_run_1.stdout` (run 2 is identical apart from timing). Fixtures: `tests/wildfire/fixtures/fl01_greedy_run_*.stdout`, parser `tools/wildfire/spec_counters.py`, test `tests/wildfire/test_spec_counters.py`. `results/firstlight/` and FL01_RESULTS.md are not edited; this file is the correction.

## Raw lines (`greedy_run_1.stdout`, lines 1-5 and 14-15)

```
speculation              29 rounds of 4, drafts accepted 27 of 29 (0.931), 1.93 tokens per round
window sizes             T1:2 T2:26 T3:0 T4:1  (cumulative draft rule)
suffix drafts            1 windows, drafts accepted 3 of 3
accepted per round       0:4 1:24 2:0 3:1
mtp                      0.570 ms/round drafting (28 rounds), MTP prompt 12.0 ms, 279 MiB of VRAM
output  : 760 1156 ... 22892 13 248046          (55 ids, the last is <|im_end|>)
decode                   55 tokens in 213.1 ms  ->  258.07 tok/s
```

## Findings

| Statement in FL01_RESULTS.md | What the engine counts | Source |
|---|---|---|
| `29 rounds of 4` reads as windows of 4 tokens | `4` is the verifier width `o.spec`, not the window size. `--spec 2` plus prompt lookup becomes `mtp_max_t = 2`, `spec = 4`. The windows were `T1:2 T2:26 T4:1`: 2 one-token, 26 two-token, 1 four-token | `cli/options.cpp:161-166`, `cli/report.cpp:99-105`, log line `basalt verify: window up to 4 tokens` |
| `27 of 29 drafts accepted` | correct, but it mixes two drafters: 29 drafts offered = 26 (MTP, 26 windows of T2) + 3 (lookup, 1 window of T4). Accepted 27 = 24 + 3. MTP accepted 24 of 26 (0.923); lookup 3 of 3 | `window sizes` and `suffix drafts` lines; `decode.cpp:306-309` |
| `accepted per round 0:4, 1:24, 3:1` skips 2 | no inconsistency. The histogram has `o.spec` = 4 buckets (0 to 3 drafts accepted). The 4 rounds with 0 accepted are the 2 one-token windows (no drafts) and 2 rejected two-token windows; the 24 with 1 accepted are accepted two-token windows; the 1 with 3 is the lookup window. 24 x 1 + 1 x 3 = 27 | `decode.cpp:308`, `report.cpp:109-111` |
| `1.93 tokens per round` | the engine's number is `(drafts_ok + rounds) / rounds = (27 + 29) / 29 = 56 / 29 = 1.931`. It counts all `a+1` tokens of every window. Only 55 tokens were delivered, because the last window ended at EOS (`248046`) with one token after it that was not pushed. Delivered tokens per round: 55 / 29 = **1.897**. | `report.cpp:101-102`, `decode.cpp:312-319`, `output  :` has 55 ids |
| the decode figure `55 tokens in 213 ms, 258 tok/s` | consistent: 55 delivered tokens over 29 rounds. The 258 tok/s is delivered tokens over the loop's total time; the loop includes the first window (the prompt's last token), which is one of the 29 rounds | `decode.cpp:318,333` |
| `0.57 ms per round drafting` | per drafter call. The drafter ran 28 times for 29 windows because the round that ends in EOS `break`s before `mtp.draft` (`decode.cpp:319` before `:324`); the figure is not per round | `report.cpp:147-148`, `decode/mtp/draft.cpp:181-182` |

## Corrected table

| Counter | FL-01 greedy run (identical in runs 1 and 2) |
|---|---:|
| verification calls | 29 |
| verifier width (capacity) | 4 |
| windows by width | T1: 2, T2: 26, T3: 0, T4: 1 (mean width 58 / 29 = 2.00) |
| MTP proposals / accepted | 26 / 24 |
| prompt-lookup proposals / accepted | 3 / 3 (one window) |
| proposals / accepted / rejected | 29 / 27 / 2 |
| bonus tokens | 29 (one per window) |
| committed (engine) | 56 = 27 + 29 |
| EOS-truncated windows | 1 (1 token not delivered) |
| delivered | 55 = 27 + 29 - 1 |
| tokens per round, engine / delivered | 1.931 / 1.897 |
| drafter calls | 28 (0.570 ms per call; 0.576 in run 2) |

The load step (`fl01_load.stdout`) is one round: `T1:1`, 0 drafts, 1 committed, 1 delivered.

## Invariants checked by `spec_counters.py`

`delivered = accepted + bonus - eos_truncated` (reported as `eos_truncated_tokens = committed - delivered`, a negative value is a violation); windows sum to `rounds`; accepted-per-round sums to `rounds`; `sum(a * n_a) = drafts accepted`; `sum((T-1) * n_T) = drafts offered`; no window wider than the verifier; the engine's `tokens per round` equals `(accepted + rounds) / rounds`. The test mutates a fixture and asserts the violations are reported.

## Consequence for later results

Report delivered tokens per round beside the engine's, and report MTP and lookup acceptance separately. The two sources differ in kind: 0.923 for MTP, a lookup window of 4 that was fully accepted once. One window says nothing about the lookup rate (`docs/SPECTRE_PROMPT_LOOKUP.md`).
