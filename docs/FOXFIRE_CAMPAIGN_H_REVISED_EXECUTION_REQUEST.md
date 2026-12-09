# Foxfire Campaign H: revised execution request (targeted re-freeze)
> **SUPERSEDED OPERATIONS (2026-12-09): this document implements production protection (windows, deadman, restoration, authorization or manual markers) that the owner removed on 2026-12-09. It is kept as historical evidence of how earlier results were produced. Do not treat it as a requirement and do not reuse it; see docs/OPERATING_POLICY.md and docs/SUPERSEDED_OPERATIONS.md.**
**Status: NOT AUTHORIZED.**
No authorization is recorded, no GPU or engine ran, Inkling was not stopped, nothing is pushed. The owner approved the 11,200 s ceiling and the revised scope; that is budget approval, not execution approval. This request asks for final approval of the identities below. It supersedes `docs/FOXFIRE_CAMPAIGN_H_FINAL_EXECUTION_REQUEST.md` (host manifest `149abbd6...`), which stays as the record of the first freeze.
`tests/wildfire/test_foxfire_campaign_h_revised_request.py` binds this text to `results/wildfire/campaign-h/host/ch-host-frozen-plans.json`.
## 1. Revised complete host manifest
| Item | SHA-256 |
|---|---|
| Host manifest `/var/lib/foxfire/stage/ch-host-frozen-plans.json` (freeze exit 0, 332 s) | `1d31542c70fa8afcb95da33fbba4335198d772d13bdd1bc61a614507ffd6797a` |
| CPU manifest `results/wildfire/gridlock-h/frozen-plans.json` | `9ce107870ee3c66e8e3619c05a6cfb1b933f0c040216f8c9f291b13e62e92db7` |
| Archive `foxfire-repo-166921d.tar` (git archive of commit 166921d, built twice, identical) | `eb17a1be560ab15ad83dbfe32249aec36a9aadc8467181bb8870a3c36552640d` |
| Installed tree digest `/var/lib/foxfire/repo` (a CPU extraction gives the same value) | `1f5b49e40c1219bc0547254338c60190928da6413c5cfa3b276284edd67e3055` |
| `ch-authorize.sh` (rebound) | `2fc4f96662ae6f628dd0d756250aaf629184cd75675beba45bced3aca87f2143` |
| `ch-window.sh` (rebound) | `a30264304c67dd99537f9b456b4e983065080bb5a1f7bc08165326e0400f7a38` |
Unchanged and re-hashed in full on esnixi: controller `tools/wildfire/campaign.py` `d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5`; `qwen4-campaign.sh` `df6313e7f012c224ab421518cdb28b528bdefd38a64ab8d5e1f073a2a89cb791`; `qwen4-window.sh` `9fc19509043d3d7580607b664e5d799ee157971573800395f0d0b3626cba970d`; restoration verifier `6af6d3638cd87fcc6773d48f7dcab6c8df1cf5ef97a826cd21e9618c3d0de744`; `window_evidence.py` `374c02272aed9e6eb0add75c519b99534574ad157f23c6e3436b495c095602a9`; `campaign.env` `9da950a9a43b4a38bfafba261a73819bb9c3142e233b4a6d39d78ec65e60727a`; stage templates `ch-authorize.sh` `e776bae87462fbaf2f0b53e794c2f878f3ae6c293218a2a844e0bc6eea554ad7` and `ch-window.sh` `9d10f703b053a450b26a8be95d30548963842aa96e80c74d9538d4e1236cb7f9`; engine UPGL `19c488ac6c256df2ba7d90928ef08af8b99bda0ca2493bc46aec4965f56d43ca` (`nix-store --verify-path` rc 0; no engine rebuild, no new engine identity); engines A, UP, UPDF and UPDIAG as before; host ledger `e8e88e0fc7ebe1d8b7ae6d110c6385cde5524457d553a39eb7078722eae42703` (live equals the immutable copy, unchanged). Packs R0 and R0D are unchanged (44,442,523,556 B and 45,241,546,237 B, same mtimes; hashes `6dd4272a...` and `7782d445...` inherited, the freeze read both in full).
## 2. Plans (one window, this order)
| # | Gate | Plan | Admission | Host plan hash |
|---|---|---|---:|---|
| 1 | H-01 | `h-01-instrumentation-validation-v1` | 1,118 s | `e272c773018bf22aacfbb4fa7bdb0a5b46928b624d13c54d9d9fdac5a25428d4` |
| 2 | H-02 | `h-02-dflash2-natural-gate-v1` | 668 s | `5236eef5fb10babaf1fa7bd51d78d0d3a2085dfbf624be337698738b9fe4d14c` |
| 3 | H-03 | `h-03-first-draft-capture-v1` | 638 s | `7df12246b7f245b31b86492bc9d5f19edee0f484414862ccccc6e2f5e59b4426` |
| 4 | H-04 | `h-04-concurrency-s0-v1` | 2,808 s | `5ddeb09ede913573424f4a7c17a6298afa667ee01fe4a67afb1c169c83a07040` |
| 5 | H-05 | `h-05-concurrency-mtp2-v1` | 2,978 s | `8228ecd7bd126de42f16d7caf8f5b14275a02d146ad4f314620edf823105f103` |
| 6 | H-06 | `h-06-mtp-8k-corrected-v1` | 968 s | `eec1eb0f9ff84c37bf7a75688619b919c16c720b7c6d88becb5a07ec2b8a4c38` |
| 7 | H-07 | `h-07-mtp-128k-corrected-v1` | 798 s | `ecc311cf6440c4da17310a377e00f56e2d0383d1938d5865e51f9f3891cb285a` |
| 8 | H-08 | `h-08-level6-confirmation-v1` | 838 s | `8d567ab7728b8d3d0ece66b0c4a92f7a7d7ee5b820ef6479d10b65b9b59ba698` |

## 3. Changed artifact and plan hashes (old vs new)
| Gate | Old host plan hash | New host plan hash | Old admission | New admission | Spec |
|---|---|---|---:|---:|---|
| H-01 | `cad6f8a6d3c68ad8ad3e5ce1c9c6fdd76dd95577145a8bc14e212d52d5fab9f8` | `e272c773018bf22aacfbb4fa7bdb0a5b46928b624d13c54d9d9fdac5a25428d4` | 1,088 s | 1,118 s | changed |
| H-02 | `6882b175997b578309794982b4078936761139a45bd6fc46cbd3be157947026e` | `5236eef5fb10babaf1fa7bd51d78d0d3a2085dfbf624be337698738b9fe4d14c` | 638 s | 668 s | changed |
| H-03 | `a723f3316a3f40ce3be1690c48bf0334a5806201c10c3c9afff6c3f67a7a8124` | `7df12246b7f245b31b86492bc9d5f19edee0f484414862ccccc6e2f5e59b4426` | 608 s | 638 s | changed |
| H-04 | `bc59f5323dee1bed1763da556fc89a299c8ec6eb6c8cc160e5e3c7f2bd7364a9` | `5ddeb09ede913573424f4a7c17a6298afa667ee01fe4a67afb1c169c83a07040` | 3,048 s | 2,808 s | changed |
| H-05 | `03b9ca83e983e8395a806d2b3607e38018076dc5c5b5d895f1f4c476ae89daca` | `8228ecd7bd126de42f16d7caf8f5b14275a02d146ad4f314620edf823105f103` | 1,928 s | 2,978 s | changed |
| H-06 | `7acafe070808879feec83a0e83940f681fc8737c8011ded8df09b0871af80e70` | `eec1eb0f9ff84c37bf7a75688619b919c16c720b7c6d88becb5a07ec2b8a4c38` | 968 s | 968 s | unchanged |
| H-07 | `1230367e9ee0e3c2670a093bf2213141f9f058d3d0a2bcbbc656f5dbf9e66a1c` | `ecc311cf6440c4da17310a377e00f56e2d0383d1938d5865e51f9f3891cb285a` | 798 s | 798 s | unchanged |
| H-08 | `7b1d84bcc2df89115cb88e7540a14b53a2d820e96fed614d100547a66b6f7d28` | `8d567ab7728b8d3d0ece66b0c4a92f7a7d7ee5b820ef6479d10b65b9b59ba698` | 838 s | 838 s | changed |

Artifacts: host manifest `149abbd64db8e7b8c107c4081b8a6b09cf4659866fb9db1837dc89c7b86ab135` to `1d31542c70fa8afcb95da33fbba4335198d772d13bdd1bc61a614507ffd6797a`; CPU manifest `a73534fb411b98858c93acad46e6de54360dc85dcbd7b599975bb9622ebced2f` to `9ce107870ee3c66e8e3619c05a6cfb1b933f0c040216f8c9f291b13e62e92db7`; archive `02b90956...` to `eb17a1be...`; tree `47f18683...` to `1f5b49e4...`; `ch-authorize.sh` `2fd58307...` to `2fc4f966...`; `ch-window.sh` `c357def3...` to `a3026430...`. New files: `h_evidence.py` `7ac14a23650f7f761295c50438f8dba7a72c04bf048299a8ec47b5ebef8619ce`, `dflash2_reconcile.py` `1d4a1c482fafb6e7b9ed2faa6cb6894c881243cdb4e0e281957e210441e29c67`, `vram_measure.py` `ce8fc0bd19354ecac2831d3461139dda2bde674bdcf4c9793db81a46f0e36fe2`, `dispatch_families.py` `f2232fd5e3e5f45a6b546a71897b8059146d674e12ecb0b351f8e52279c4ef3d`; changed: `preflight.py` `0a7220ce...`, `profiling_plan.py` `fe55c239...` and the two Campaign H generators. H-06 and H-07 keep their specs; their host plan hashes changed only because `preflight.py` is a hashed input of every plan.
## 4. Final experiment order and budgets
- **H-01** (admission 1,118 s): `h01-off-mtp2-upgl` 270 s, `h01-host-mtp2-upgl` 270 s, `h01-expert-mtp2-upgl` 270 s, `h01-verdict` 30 s
- **H-02** (admission 668 s): `h02-natural-gate-upgl-prov` 60 s, `h02-natural-gate-upgl` 270 s, `h02-natural-gate-upgl-repr` 30 s, `h02-natural-gate-upgl-reconcile` 30 s
- **H-03** (admission 638 s): `h03-first-draft-upgl-prov` 60 s, `h03-first-draft-upgl` 240 s, `h03-first-draft-upgl-repr` 30 s, `h03-first-draft-upgl-vram` 30 s
- **H-04** (admission 2,808 s): `h04-conc-s0-expert-upgl` 190 s, `h04-conc-s0-host-upgl` 190 s, `h04-conc-s0-off-upgl` 270 s, `h04-ctl-s0-l1-upgl` 170 s, `h04-trace-s0-l1-upgl` 260 s, `h04-node-s0-l1-upgl` 260 s, `h04-ctl-s0-l2-upgl` 170 s, `h04-trace-s0-l2-upgl` 260 s, `h04-node-s0-l2-upgl` 260 s, `h04-ctl-s0-l4-upgl` 190 s, `h04-trace-s0-l4-upgl` 280 s, `h04-labels` 30 s
- **H-05** (admission 2,978 s): `h05-conc-mtp2-expert-upgl` 160 s, `h05-conc-mtp2-host-upgl` 160 s, `h05-conc-mtp2-off-upgl` 220 s, `h05-ctl-mtp2-l1-upgl` 160 s, `h05-trace-mtp2-l1-upgl` 250 s, `h05-node-mtp2-l1-upgl` 250 s, `h05-ctl-mtp2-l2-upgl` 180 s, `h05-trace-mtp2-l2-upgl` 270 s, `h05-node-mtp2-l2-upgl` 270 s, `h05-ctl-mtp2-l4-upgl` 190 s, `h05-trace-mtp2-l4-upgl` 280 s, `h05-node-mtp2-l4-upgl` 280 s, `h05-labels` 30 s
- **H-06** (admission 968 s): `h06-8k-mtp2-fp16-upgl` 230 s, `h06-8k-s0-nvfp4-upgl` 230 s, `h06-8k-mtp2-nvfp4-upgl` 230 s
- **H-07** (admission 798 s): `h07-128k-mtp2-nvfp4-upgl` 520 s
- **H-08** (admission 838 s): `h08-conc6-s0-host-upgl` 300 s, `h08-conc6-mtp2-host-upgl` 230 s, `h08-compare` 30 s

Priority mapping (owner section 3): 1 instrumentation qualification is H-01 and its verdict step; 2 DFlash2 natural proposals and first-draft capture are H-02 and H-03; 3 the 1 to 2 transition is the level-1 and level-2 cells of H-04 and H-05, which run before the level-4 cells; 4 concurrency 4; 5 corrected 8K and 128K MTP are H-06 and H-07; 6 six sessions is H-08. Everything fits, so no unique coverage was dropped; repetitions were cut instead (sweeps at 1 or 2 repeats per level, burst counts per trace cell chosen from Campaign G's measured burst times, H-08 bounds tightened). If a plan ran long, the controller would defer the last plans first.
Cells: `*-conc-*-off` is the uninstrumented control sweep (levels 1, 2, 4); `*-conc-*-host` runs host events through 1, 2, 4 on one server (graph capture, kernel path and sync records at each transition); `*-conc-*-expert` runs the expert counters (union, overlap, occupancy, tokens per expert, weight bytes: exact, perturbing, never a throughput claim). Per level: `*-ctl-*` is the unprofiled control (host events, isolated HOME so the engine log is kept), `*-trace-*` is the same cell under Nsight Systems with a 32 s warm-up then 10 s, graph level (timing, critical path, host sync overlap and extension), and `*-node-*` is node level (kernel names inside the graphs) at levels 1 and 2 for s0 and levels 1, 2, 4 for MTP 2. The first plan's 80 s trace delay would have missed the level-2 burst train (Campaign G: server ready at about 10 s, a level-2 burst takes 12.6 s); the new interval comes from that timeline.
## 5. Outage budgets against the 11,200 s ceiling
| Component | Seconds |
|---|---:|
| Eight plan admissions (full budgets) | 10,814 |
| Restoration reserve (`restore_s` 180 + `kill_grace_s` 30), independent of every plan budget | 210 |
| Start margin (before T0) | 30 |
| **Worst case** | **11,054** |
| Ceiling (owner, absolute) | 11,200 |
| Slack | 146 |
Expected outage by the manifest's rule (`est_s` is half of each timeout, never measured): 4,514 s plus the 210 s reserve = **4,724 s**. A second estimate from Campaign G's measured timeline (ready at 10 s, measured burst times, first burst 8.5 s slower, 60 s Nsight export) puts H-04, H-05 and H-08 at about 2,600 s instead of 2,979 s; it is unproven. The first freeze had a worst case of 10,154 s and an expected 4,304 s. The generator now refuses to build a manifest whose worst case exceeds 11,200 s. A plan is admitted only if its full budget plus the 210 s reserve fits before the deadline, so no plan can spend the reserve.
## 6. Evidence gaps and how each is closed
- Trace at levels 1, 2, 4 and with MTP 2, warmed and bounded, with matched unprofiled controls: the cells above. A graph-level trace is `quantitative` only at profiled/unprofiled >= 0.80 with a clean shutdown, else `diagnostic_only`.
- Packed verification geometry, expert union, overlap and occupancy, weight reuse and traffic, device-planned tail eligibility (`kpath`, and the engine's `device-planned MoE tail is off` line in `server.stdout`), graph capture and replay, host sync overlap and extension: scheduler events (host arm), expert counters and the trace analyzers (`gridlock_trace.py`, `gridlock_critical_path.py`). Waiting for the GPU is the `overlap` class, not avoidable sync.
- GDN mid-layer, attention prelude, output head, integer-dot vs Tensor Core experts: node-level cells plus `dispatch_families.py` (kernel name to family; no engine change, no new log line). These cells are `diagnostic_only` by declaration.
- H-03: the `vram_measure.py` step reports baseline, allocation changes, peak used, minimum free VRAM (must be >= the 1,024 MiB reserve) and the engine-reported free VRAM beside nvidia-smi's.
- H-02: the `dflash2_reconcile.py` step reports windows, offered and accepted drafts, prompt-lookup windows (must be 0), committed = accepted + windows, delivered tokens and the EOS truncation with its bound. Tested on the G-01 run: 97 offered, 90 accepted, 107 committed, 105 delivered, 2 truncated.
- H-08: numeric criterion against the unprofiled host controls of H-04/H-05. R = aggregate(6)/aggregate(4) within 0.90 to 1.10 and aggregate(4)/aggregate(2) within 0.90 to 1.10 confirms a plateau; R >= 1.25 contradicts (scaling); R < 0.90 contradicts (decline); anything else is inconclusive.
- H-01 failure: its last step writes `verdict.json`; the last steps of H-04, H-05 and H-08 read it and label every instrumented cell `diagnostic_only` when it is false, missing or unreadable. The off sweeps stay qualified. Preflight refuses to freeze a plan with instrumented cells and no such step.
- The H-01 engine identity text now names UPGL 19c488ac.
## 7. Ledger and restoration
- Both ledger histories are preserved unmodified (local `a1263ee2...`, host `e8e88e0f...`); the host ledger is the execution authority and was carried forward byte for byte. Authorizations will be recorded there only.
- Outstanding on the host: q-03, q-04 (superseded) and f-03, f-04 (held). They name no Campaign H plan or plan hash, the manifest contains none of those plans, and every older stage script on the host is bound to a different archive and refuses (read-only check of all `*-authorize.sh` and `*-window.sh`). The first-freeze `ch-*` scripts were renamed `*.superseded-149abbd6` (mode 0400). Test: `test_outstanding_f_and_q_authorizations_are_not_consumable_by_campaign_h`. Nothing was consumed or reactivated.
- `ch-window.sh` and `ch-authorize.sh` refuse unless the independent restoration verifier armed (`check-armed`; no arm record exists now). Controller, watcher and deadman recovery are unchanged and independent.
## 8. Certification
| Check | Result | Rerun or inherited |
|---|---|---|
| `bash tools/wildfire/run_checks.sh` (foreground) at commit 756e269 (this document and its test included) | exit 0; pytest 1,633 passed, 2 skipped; deploy shell tests passed 23, failed 0 | rerun |
| Campaign H preflight gate (`cli_conformance.gate`, `campaign_h_errors`, `check_manifest`) | pass for all 8 plans, 44 cells | rerun |
| Host `campaign.py freeze` | exit 0, 332 s | rerun |
| Host `qwen4-campaign.sh validate` | re-froze all 8 plans; only `no unconsumed authorization` (8 of 8) | rerun |
| All changed identities hashed in full on esnixi | all match the CPU side | rerun |
| Verifier arming gate tests (`test_verifier_gate.py`, `test_restoration_lifecycle.py`, `test_campaign.sh`) | included in the run above | rerun (code unchanged) |
| Pack content hashes, engine closures, nvidia-smi and driver identity | sizes and mtimes unchanged | inherited |
## 9. Remaining evidence limitations
- Nothing here has run on a GPU. Burst times, the 32 s interval and the 8.5 s first-burst extra come from Campaign G, not from UPGL; a miss makes a trace `diagnostic_only` or unusable. Node-level overhead is unknown; expect `diagnostic_only` for node cells and possibly graph cells.
- The kernel-name mapping comes from source function names; exported symbols are unverified, so unmapped names are listed and an absent family is not proof of absence. Integer-dot vs Tensor Core rests on those names plus the engine log in each cell's isolated HOME.
- H-04/H-05 off and expert sweeps use 1 to 2 repeats; the unprofiled controls have 2 to 13 bursts depending on level (s0 level 4: 2). H-01's host ratio is a single run of four tasks.
- The expected outage assumes `est_s` is half of each timeout.
- The 411.2 MiB VRAM row stays a difference unless the measured data attributes it; the DFlash2 diagnostics (reasons log, proposal log, dump) have no off arm.
- The H-02 reconciliation is over the whole run; the log has no per-request marker, so the EOS surplus is not attributed to a request or window.
- H-06 thinking vs visible tokens remain inferable only; F-03/F-04 DFlash2 performance stays HELD.
