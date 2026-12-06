# Plan C offline replay under reconciler v3 (append-only correction)

This file is an append-only correction. The original WILDFIRE II Plan C gate verdict stays on record unchanged:
`wf2c-requests` exited 1 under reconciler v2 (`results/wildfire2-c-r1/analysis/c_reconcile.json`, 11 reason lines). Nothing under `results/wildfire2-c-r1/` was edited. All 101 files of `MANIFEST.sha256` verified against `raw/` before the replay.

Replay: `python tools/wildfire/c_replay.py --run results/wildfire2-c-r1/raw/run --manifest results/wildfire2-c-r1/MANIFEST.sha256 --json results/wildfire/wildfire2/flightcheck/c-replay-v3.json` (exit 0). Machine-readable result: `c-replay-v3.json`.

## Corrected offline verdict: OFFLINE_RECONCILED_NOT_PROCEED

The 11 v2 reasons came from the reconciler, not from the engine. The engine writes one logical pass as a prefill mini-pass (one window, `pass_end` batch=false) plus a decode pass (`pass_end` batch=true). v2 read these as two entries and one misplaced end. The v3 reconciler reads them as two sub-passes of one logical pass `(req, pass)`.

| Figure | Recomputed | Established |
|---|---|---|
| Requests reconciled (per-request client = server = model) | 3 of 3 | 3 |
| Delivered tokens | 844 (105 + 430 + 309) | 844 |
| Wrap-up tokens injected | 16 (request 1, between its two passes) | 16 |
| Windows, contiguous ids 0..190 | 191 | 191 |
| Window decisions (windows minus 5 prefill windows) | 186 | 186 |
| Direct-decode fallback windows | 8 (3 + 5) | counted separately |
| Accepted / offered proposals | 645 / 719 | 645 / 719 |
| Raw acceptance | 89.7% | 89.7% |
| Kept-adjusted acceptance (637 / 719) | 88.6% | 88.6% |
| Identity logging on vs off | window records and outputs identical | identical |
| Graded tasks | 3 of 3 | 3 of 3 |

All checks pass. The figures equal the established ones.

## Limitations

- One run, three requests, one engine build.
- The engine was not rerun. Log field fidelity under v3 is verified on this log only.
- Identity on/off equality comes from one pair of arms on three greedy tasks.
- A replay is not a formal PROCEED. The original gate failed, and a verdict needs the plan to execute with the corrected reconciler in its own step.

## Smallest GPU rerun for a formal PROCEED

Re-execute the existing Plan C cell set once, with reconciler v3 in `wf2c-requests`: ids-on and ids-off UPW2 arms, the three greedy coding tasks, and the repr/prov checks. No engine rebuild and no added cells. PROCEED requires `wf2c-requests` rc 0, `wf2c-compare` rc 0, and the two repr cells rc 0.
