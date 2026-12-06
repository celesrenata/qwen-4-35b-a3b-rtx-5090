# Campaign H final staging verification (read-only, esnixi, 2026-12-06)

No GPU use, no engine run, Inkling not stopped, no authorization recorded, nothing restaged. The ledger step restaged nothing, so the recorded identities are the ones compared below.

## 1. Identities re-hashed on esnixi (full SHA-256)
| Item | Value | Recorded = host |
|---|---|---|
| Host manifest `/var/lib/foxfire/stage/ch-host-frozen-plans.json` | `149abbd64db8e7b8c107c4081b8a6b09cf4659866fb9db1837dc89c7b86ab135` | MATCH |
| Archive `/root/foxfire/foxfire-repo-7a7ea9f.tar` (also `.foxfire-archive-sha256` marker) | `02b90956dddd1212cf258f6c228c1d7e2e7d04acd8240af20a2ca1b8c6742797` | MATCH |
| Installed tree digest `/var/lib/foxfire/repo` (ledger and marker excluded) | `47f18683f8cfbe364ddf6d6ca1e5d18b60d06c9d6ed4def17287cfa61156c05b` | MATCH |
| Controller `tools/wildfire/campaign.py` | `d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5` | MATCH (also = `git show 7a7ea9f:` copy) |
| Wrapper `tools/deploy/qwen4-campaign.sh` | `df6313e7f012c224ab421518cdb28b528bdefd38a64ab8d5e1f073a2a89cb791` | MATCH |
| Window script `tools/deploy/qwen4-window.sh` | `9fc19509043d3d7580607b664e5d799ee157971573800395f0d0b3626cba970d` | MATCH |
| Restoration verifier `tools/deploy/foxfire-restoration-verify.sh` | `6af6d3638cd87fcc6773d48f7dcab6c8df1cf5ef97a826cd21e9618c3d0de744` | MATCH |
| Evidence module `tools/wildfire/window_evidence.py` | `374c02272aed9e6eb0add75c519b99534574ad157f23c6e3436b495c095602a9` | MATCH |
| `ch-authorize.sh` (bound) | `2fd58307238bf1e0b4c9b71c820fa3299e7b23b709a6185811dfaa775dd5a9c4` | MATCH |
| `ch-window.sh` (bound) | `c357def39130c782b27daf927b749551f592a1ed0550999e0471bc5a7ef3993f` | MATCH |
| `campaign.env` | `9da950a9a43b4a38bfafba261a73819bb9c3142e233b4a6d39d78ec65e60727a` | MATCH |
| Engine A `bin/basalt` | `2a4a5a79920ab250a1896b358d7673bc927714f86364044af5f1db070e2a8c7a` | MATCH |
| Engine UP | `91d60ed11deef05c25f1241d3b792dcdbb13ec00155fab7f1769d5dda8e4f90b` | MATCH |
| Engine UPDF | `1aa0d213d6e15c1901b73439494f069c26e66f3939c513f4fd08a52c0a6c4aa5` | MATCH |
| Engine UPDIAG | `3c730a72e780b01ea154b8f99180c57fee0c3dfedb6b7b1cc68a83abb3c59230` | MATCH |
| Engine UPGL (`/nix/store/zaykqkfp31vh6q4hk0mi6fgpqh9clfhq-basalt-qwen4-upstream-gridlock-0.6.2`) | `19c488ac6c256df2ba7d90928ef08af8b99bda0ca2493bc46aec4965f56d43ca` | MATCH; `nix-store --verify-path` rc 0 |
| Pack R0 (44,442,523,556 B, full-file hash) | `6dd4272abd94d718be6436c9ebd5400fd3cc23f45afe9d4b64b940a0303f45aa` | MATCH (prefix 6dd4272a) |
| Pack R0D (45,241,546,237 B, full-file hash) | `7782d445f57e83cc30bf918ac26b823394cfed8b81aae50e16941c35a0952141` | MATCH (prefix 7782d445) |
| Host ledger (live = immutable copy) | `e8e88e0fc7ebe1d8b7ae6d110c6385cde5524457d553a39eb7078722eae42703` | MATCH, unchanged |

Pack hashes were computed with `nice -n 19 ionice -c3 sha256sum` (output in `/tmp/ch-pack-hash.out` on the host; the file is outside the repo and stage).

### Eight host plan hashes (from the host manifest; each also appears in the committed request and host manifest copy)
| # | Plan | Admission | `plan_sha256` | Match |
|---|---|---:|---|---|
| 1 | h-01-instrumentation-validation-v1 | 1,088 s | `cad6f8a6d3c68ad8ad3e5ce1c9c6fdd76dd95577145a8bc14e212d52d5fab9f8` | MATCH |
| 2 | h-02-dflash2-natural-gate-v1 | 638 s | `6882b175997b578309794982b4078936761139a45bd6fc46cbd3be157947026e` | MATCH |
| 3 | h-03-first-draft-capture-v1 | 608 s | `a723f3316a3f40ce3be1690c48bf0334a5806201c10c3c9afff6c3f67a7a8124` | MATCH |
| 4 | h-04-concurrency-s0-v1 | 3,048 s | `bc59f5323dee1bed1763da556fc89a299c8ec6eb6c8cc160e5e3c7f2bd7364a9` | MATCH |
| 5 | h-05-concurrency-mtp2-v1 | 1,928 s | `03b9ca83e983e8395a806d2b3607e38018076dc5c5b5d895f1f4c476ae89daca` | MATCH |
| 6 | h-06-mtp-8k-corrected-v1 | 968 s | `7acafe070808879feec83a0e83940f681fc8737c8011ded8df09b0871af80e70` | MATCH |
| 7 | h-07-mtp-128k-corrected-v1 | 798 s | `1230367e9ee0e3c2670a093bf2213141f9f058d3d0a2bcbbc656f5dbf9e66a1c` | MATCH |
| 8 | h-08-level6-confirmation-v1 | 838 s | `7b1d84bcc2df89115cb88e7540a14b53a2d820e96fed614d100547a66b6f7d28` | MATCH |

Order is unchanged (H-01 ... H-08). Admissions sum to 9,914 s (computed from the host manifest).

## 2. Budget itemization (9,914 s to 10,154 s)
Sources: `tools/wildfire/gen_campaign_h.py` (`make`, `window_cap`), `gen_campaign_f.reserve_s()`, `gen_campaign_o.START_MARGIN_S`, `campaign.py` (`reserve_s`, `plan_budget`, `admission`).

| Component | Seconds | Source |
|---|---:|---|
| Sum of the eight plans' full admissions | 9,914 | each `plan_budget.total_s` = est + 60 allowance + 30 kill grace + 60 release + monitor slack |
| Restoration reserve = `restore_s` 180 + `kill_grace_s` 30 | 210 | `Controller.reserve_s`; manifest `budgets.restore_s`, `budgets.kill_grace_s` |
| Start margin (stop, validate, T0 before first admission) | 30 | `gen_campaign_o.START_MARGIN_S = 30` |
| Worst-case outage (`core_worst_case_admission_s`) | **10,154** | 9,914 + 210 + 30; gap of 240 = 210 + 30, as expected |

Independence of the reserve: `Controller.reserve_s` returns `budgets.restore_s + budgets.kill_grace_s` and reads no plan field. `plan_budget.total_s` contains no restore term. `admission()` requires `remaining() - reserve_s >= plan total_s` (line 339), and the spawn recheck and in-run tail check (lines 392, 410, 429) subtract the same reserve. A plan therefore runs only when its own full budget fits before the reserve, and no plan can spend it. The 30 s start margin is generator-side only. The controller does not subtract it, because the deadline is T0 + 11,200 s and `ch-window.sh` spends the margin before T0.

## 3. Ceiling derivation
`window_cap(total)`: `need = 9,914 + reserve_s()` where `reserve_s() = 180 + 30 + 30 = 240`, so need = 10,154. `MARGIN = 0.10`: 10,154 x 1.10 = 11,169.4. `ceil(11,169.4 / 100) x 100 = 11,200`. Slack = 11,200 - 10,154 = 1,046 s (`core_slack_s`). `ch-window.sh` passes 11,200 literally to `qwen4-campaign.sh run "$M" 1 11200`; the manifest's `max_outage_s` and `cap.used_s` are 11,200. Expected outage: manifest `expected_s` 4,094 s + 210 s reserve = 4,304 s (est_s is half of worst-case timeouts, an assumption until measured).

## 4. Verifier arming gate (no GPU, Inkling untouched)
- CPU tests at HEAD (tools identical to the staged tree): `tests/wildfire/test_verifier_gate.py` + `tests/wildfire/test_restoration_lifecycle.py`: 37 passed. `tests/deploy/test_campaign.sh`: passed 23, failed 0, including "no arm record: the window refuses (exit 1) before reaching qwen4-campaign.sh", "verifier loop died after arming: the window refuses", "helper differing from its bound hash is refused", and "template carries the arm gate directly before its exec".
- Host dry check (read-only): `foxfire-restoration-verify.sh check-armed /var/lib/foxfire/stage/ch-arm-record-w1.json <manifest> 1` with the staged helper printed `check-armed: NOT ARMED: arm record or manifest unreadable`, rc 2. No arm record exists and `/run/qwen4-window/` holds only `lock`. In both bound scripts the gate sits after all identity checks and before the final `exec`; `bash -n` passes on `ch-window.sh`. I deliberately did not run `ch-window.sh` or `ch-authorize.sh` themselves, since a gate defect would have stopped Inkling or recorded authorizations.
- Result: an unarmed launch is refused (exit 1 from the window script, rc 2 from the verifier).

## 5. Read-only Inkling health (esnixi)
- `inkling2-rtx.service` active/running, MainPID 498992, NRestarts 0, started 2026-12-05 18:24:06 PST (unchanged from the staging record).
- ExecStart identity `d1d79869788401f4` (= recorded). Engine child PID 499495 (`basalt-inkling2-ratfire-pool-0.5.7`), 18,548 MiB.
- GET `/v1/models` on 127.0.0.1:18081: HTTP 200. No chat completion sent (it would be production traffic).
- GPU: 7 % util, P8, 19,562 / 32,607 MiB used. One compute process.
- `qwen4-window-deadman.timer`, `foxfire-fl-watch`, `foxfire-fl`: inactive (expected, no window). No nsys/ncu/experimental basalt process. `perf_event_paranoid` 2.

## 6. Outcome
All identities match; ledger unchanged; the arming gate refuses unarmed launch; production is healthy. No blocker.
