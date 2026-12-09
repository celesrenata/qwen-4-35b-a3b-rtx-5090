# Foxfire Campaign H: final execution request
> **SUPERSEDED OPERATIONS (2026-12-09): this document implements production protection (windows, deadman, restoration, authorization or manual markers) that the owner removed on 2026-12-09. It is kept as historical evidence of how earlier results were produced. Do not treat it as a requirement and do not reuse it; see docs/OPERATING_POLICY.md and docs/SUPERSEDED_OPERATIONS.md.**
**Status: NOT AUTHORIZED.**
> Superseded by the targeted re-freeze: see `docs/FOXFIRE_CAMPAIGN_H_REVISED_EXECUTION_REQUEST.md`. This text describes the first freeze (host manifest `149abbd6...`, kept in `results/wildfire/campaign-h/host-superseded-149abbd6/`).

No authorization is recorded, no GPU was used, nothing is pushed. This request needs the owner's explicit approval of the 11,200 s outage ceiling before any authorization is recorded or the window launches.

## 1. Identities (full SHA-256, re-hashed on esnixi, all match the recorded values)
| Item | SHA-256 |
|---|---|
| Host manifest `/var/lib/foxfire/stage/ch-host-frozen-plans.json` | `149abbd64db8e7b8c107c4081b8a6b09cf4659866fb9db1837dc89c7b86ab135` |
| Archive `foxfire-repo-7a7ea9f.tar` | `02b90956dddd1212cf258f6c228c1d7e2e7d04acd8240af20a2ca1b8c6742797` |
| Installed tree digest `/var/lib/foxfire/repo` | `47f18683f8cfbe364ddf6d6ca1e5d18b60d06c9d6ed4def17287cfa61156c05b` |
| Controller `tools/wildfire/campaign.py` | `d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5` |
| Wrapper `tools/deploy/qwen4-campaign.sh` | `df6313e7f012c224ab421518cdb28b528bdefd38a64ab8d5e1f073a2a89cb791` |
| Window script `tools/deploy/qwen4-window.sh` | `9fc19509043d3d7580607b664e5d799ee157971573800395f0d0b3626cba970d` |
| `ch-authorize.sh` (bound) | `2fd58307238bf1e0b4c9b71c820fa3299e7b23b709a6185811dfaa775dd5a9c4` |
| `ch-window.sh` (bound) | `c357def39130c782b27daf927b749551f592a1ed0550999e0471bc5a7ef3993f` |
| `campaign.env` | `9da950a9a43b4a38bfafba261a73819bb9c3142e233b4a6d39d78ec65e60727a` |
| Restoration verifier `foxfire-restoration-verify.sh` | `6af6d3638cd87fcc6773d48f7dcab6c8df1cf5ef97a826cd21e9618c3d0de744` |
| Evidence module `window_evidence.py` | `374c02272aed9e6eb0add75c519b99534574ad157f23c6e3436b495c095602a9` |
| Engine A | `2a4a5a79920ab250a1896b358d7673bc927714f86364044af5f1db070e2a8c7a` |
| Engine UP | `91d60ed11deef05c25f1241d3b792dcdbb13ec00155fab7f1769d5dda8e4f90b` |
| Engine UPDF | `1aa0d213d6e15c1901b73439494f069c26e66f3939c513f4fd08a52c0a6c4aa5` |
| Engine UPDIAG | `3c730a72e780b01ea154b8f99180c57fee0c3dfedb6b7b1cc68a83abb3c59230` |
| Engine UPGL (`/nix/store/zaykqkfp31vh6q4hk0mi6fgpqh9clfhq-basalt-qwen4-upstream-gridlock-0.6.2`; `nix-store --verify-path` rc 0) | `19c488ac6c256df2ba7d90928ef08af8b99bda0ca2493bc46aec4965f56d43ca` |
| Pack R0 (44,442,523,556 B, full-file hash) | `6dd4272abd94d718be6436c9ebd5400fd3cc23f45afe9d4b64b940a0303f45aa` |
| Pack R0D (45,241,546,237 B, full-file hash) | `7782d445f57e83cc30bf918ac26b823394cfed8b81aae50e16941c35a0952141` |
| Host ledger (live = immutable copy, unchanged) | `e8e88e0fc7ebe1d8b7ae6d110c6385cde5524457d553a39eb7078722eae42703` |

## 2. Plans (one window, this order)
| # | Gate | Plan | Admission | Host plan hash |
|---|---|---|---:|---|
| 1 | H-01 | `h-01-instrumentation-validation-v1` | 1,088 s | `cad6f8a6d3c68ad8ad3e5ce1c9c6fdd76dd95577145a8bc14e212d52d5fab9f8` |
| 2 | H-02 | `h-02-dflash2-natural-gate-v1` | 638 s | `6882b175997b578309794982b4078936761139a45bd6fc46cbd3be157947026e` |
| 3 | H-03 | `h-03-first-draft-capture-v1` | 608 s | `a723f3316a3f40ce3be1690c48bf0334a5806201c10c3c9afff6c3f67a7a8124` |
| 4 | H-04 | `h-04-concurrency-s0-v1` | 3,048 s | `bc59f5323dee1bed1763da556fc89a299c8ec6eb6c8cc160e5e3c7f2bd7364a9` |
| 5 | H-05 | `h-05-concurrency-mtp2-v1` | 1,928 s | `03b9ca83e983e8395a806d2b3607e38018076dc5c5b5d895f1f4c476ae89daca` |
| 6 | H-06 | `h-06-mtp-8k-corrected-v1` | 968 s | `7acafe070808879feec83a0e83940f681fc8737c8011ded8df09b0871af80e70` |
| 7 | H-07 | `h-07-mtp-128k-corrected-v1` | 798 s | `1230367e9ee0e3c2670a093bf2213141f9f058d3d0a2bcbbc656f5dbf9e66a1c` |
| 8 | H-08 | `h-08-level6-confirmation-v1` | 838 s | `7b1d84bcc2df89115cb88e7540a14b53a2d820e96fed614d100547a66b6f7d28` |

## 3. Budget
| Component | Seconds |
|---|---:|
| Eight plan admissions | 9,914 |
| Restoration reserve (`restore_s` 180 + `kill_grace_s` 30), independent of every plan budget | 210 |
| Start margin (generator side only, spent before T0) | 30 |
| Worst case | **10,154** |

The 240 s gap is the 210 s reserve plus the 30 s margin. The controller admits a plan only if the remaining time minus the 210 s reserve covers its full budget, so no plan can spend the reserve.

Ceiling: 10,154 x 1.10 = 11,169.4, rounded up to the next 100 s = **11,200 s** (slack 1,046 s). Expected outage is 4,094 s plus the 210 s reserve = 4,304 s. The expected figure assumes `est_s` is half of each worst-case timeout, which no window has measured. **The 11,200 s ceiling needs explicit owner approval.**

## 4. Ledger reconciliation
- Local ledger `a1263ee2debddfef44e80540ef924948203acb9e94fa1d2480a436869c6d741c` (117 entries) and host ledger `e8e88e0fc7ebe1d8b7ae6d110c6385cde5524457d553a39eb7078722eae42703` (153 entries) have diverged. Neither is a byte prefix of the other. Both are preserved unmodified as read-only copies; nothing was merged.
- The first 115 entries are identical. Local has 2 extra CPU run entries with no authorization. The host has 38 extra entries: 12 Campaign G authorizations, 12 consumptions and 12 runs, plus authorizations for f-03 and f-04.
- Single-use integrity holds: no duplicate ids, no double consumption, every Campaign G authorization consumed exactly once.
- No `gpu:h-*` authorization exists in either ledger. Outstanding on the host: q-03, q-04 (old) and f-03, f-04 (held Campaign F, stay unauthorized).
- The host ledger is the execution authority, so Campaign H authorizations are recorded there.

## 5. Health check (read-only, no chat completion sent)
- `inkling2-rtx.service` active, MainPID 498992, NRestarts 0, ExecStart identity `d1d79869788401f4`. `/v1/models` on port 18081 returned HTTP 200.
- GPU 7 % utilisation, P8, 19,562 of 32,607 MiB used, one compute process.
- Deadman timer, watcher and `foxfire-fl` are inactive. No profiling process runs.
- Arming gate: `check-armed` on the host prints NOT ARMED (rc 2) and no arm record exists. The independent verifier must arm before production is stopped. CPU tests: 37 passed, and 23 passed with 0 failed in `tests/deploy/test_campaign.sh`.

## 6. Remaining blockers and gaps
No technical blocker. Open item: owner approval of the 11,200 s ceiling. Campaign F window 2 (DFlash2 performance F-03/F-04) remains HELD.

Gaps, to be stated in results (closing them needs a re-freeze with new identities):
- Trace exists only at level 2 with s0, so bandwidth, routed expert time, host-sync overlap and critical path are unavailable at levels 1 and 4 and for MTP 2.
- No source for GDN mid-layer, attention prelude or output-head dispatch changes. The engine log is not declared as evidence for the integer-dot vs Tensor Core family.
- No tool measures H-03 free VRAM or attributes the 411 MiB. The 8.6 GiB headroom stays derived.
- No mechanical link from an H-01 failure to diagnostic-only labels on later throughput. H-01's 0.97 test is a single run.
- H-02 has no reconciliation tool. Reconcile offline as in G-01 and check `from_lookup`.
- H-08 has no numeric criterion and no level-6 off arm. Thinking vs visible tokens is only inferable.
- The H-01 control text says "UP 91d60ed1" although the engine is UPGL (cosmetic, inside the frozen plan hash).
- G-01's 90/97 (92.8%, 17 windows, from_lookup 0 in all) comes from one 105-token request. It is not a throughput claim.
