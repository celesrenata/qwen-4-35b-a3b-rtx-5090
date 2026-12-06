# Operation FOXFIRE BREAKTHROUGH: final report

Range: `ffedbb9..0f57e16` (five stage commits: ab10666 A, 96f6176 B, 06fe76d C, fa1f797 D, 7a7ea9f and 0f57e16 E). No push.

**Status: NOTHING IS AUTHORIZED. Returned for authorization.** No GPU run, engine run, production interruption, production benchmark traffic, promotion, driver, routing or publishing change happened. Campaign H and the Inkling benchmark are both marked NOT AUTHORIZED.

**DFlash2 decision: REPAIR.** It rests on the G-01 logs read offline. The draft log has 17 windows (15 wider than 1, 97 offered, 90 accepted, acc=93%). The proposal log has 1 record. `batch_round.cpp` writes the `W` line and never calls `proposal_record`, because patch 0013 covers only the solo loop. This is a logging gap, not a drafter defect. No natural DFlash2 window with verifier consumption exists yet (the gate requires at least 3), so PROCEED is not supported. INCONCLUSIVE does not fit because the cause is identified. The repair (patch 0016) has not run on a GPU.

**Reviews:** A, B, C, D and E are all APPROVED with no blockers. No stage had a non-approved review. The reviewers read source, diffs and commit messages and did not rerun the suites.

**Rerun or inherited:** "Rerun" means I reran it for this report. "Inherited" means the value comes from the stage notes and commits and was not recomputed here.

## 1. Corrected Campaign G metrics (inherited, Stage A, offline)
- Warmed single-session server decode, counting only tokens generated after the first content stamp: GL-A s0 311.7, GL-B s0 315.5, GL-B MTP2 448.5 tok/s.
- Single-session MTP2 visible-token counts are approximate because streaming events coalesce.
- Concurrency: the 2-session aggregate in GL-A s0 is about 80 tok/s, against 282.6 tok/s for one warm single request (an n=1 baseline).
- Campaign G shows a plateau starting at two sessions. It does not show that host synchronization causes it.
- The corrections are append-only, in `results/campaign-g-cg-w1-r1/analysis/correction-1/`. The generator is `tools/wildfire/campaign_g_reprocess.py`. Output is under `analysis/correction-1/` rather than `analysis/` itself, a disclosed harmless deviation. Raw evidence is untouched, and `campaign.py` is unchanged (sha d37f3add...).
- The parser reads `[server] sN done` and keeps batch `DONE` lines, with fixtures that are byte copies of the real logs.

## 2. Recovered no-speculation evidence (inherited, Stage A)
| arm | ctx | KV | requests | decode t/s (server) | prefill t/s | ttft s | done gate original / reparsed |
|---|---:|---|---:|---|---|---|---|
| GL-M8K s0 | 8192 | FP16 | 7 | 284.7 to 297.3 | 3021 to 4154 | 1.9 to 2.5 | fail / pass |
| GL-M128K s0 | 131072 | NVFP4 | 3 | 287.8 to 294.8 | 3361 to 3406 | 38.3 to 38.9 | fail / pass |

- Each arm met these checks: banner spec=0, tg equal to client completion_tokens, pp equal to client prompt_tokens, finish reason matched, HTTP 200, clean shutdown.
- **The 8K arm used FP16 KV and the 128K arm used NVFP4 KV.** The similar rates are encouraging. They do not establish context-length invariance under identical precision, because context and precision changed together.
- No 8K or 128K MTP measurement exists. None was derived. Both are rerun in H-06 and H-07.

## 3. Anomalous decode-active rates (inherited, Stage A)
The 624, 816.4 and 1331.9 tok/s figures divide all completion tokens by the interval from the first content stamp to the end. The thinking tokens are generated before that stamp. The count of tokens minus events equals the budget plus 16. That puts about half the numerator outside the denominator. Corrected, the rates are 311.7, 315.5 and 448.5 tok/s. The 283 tok/s figure is the whole-request rate of the warm burst-1 request (512 tokens in 1.811 s). Its decode-only rate is 311.7. About 8 s of cold initialization (7.8 to 8.5 s) sits before the server timers. Whether it is initialization or admission is undetermined. Details: `docs/GRIDLOCK_TIMING_AUDIT.md`.

## 4. Scheduler instrumentation (inherited, Stage C; not run)
- Series `patches/basalt/series.upstream-gridlock`, engine key UPGL: patches 0015 (scheduler events), 0016 (DFlash2 reasons and the batch-round proposal log), 0017 (expert routing counters, perturbing) and 0018 (dump status).
- Patch 0015 uses a header-only ring of 16,384 records (53.6 MiB host) with a writer thread. Categories: `iter,rows,graph,state,prefill,sync,kpath,expert`. It adds no CUDA call and no new synchronization. It wraps existing syncs with `BASALT_SCHED_SYNC`.
- Patch 0017 adds a counting kernel and one copy per MoE layer. It is off unless `expert` is named. It is used for token-id comparison only, never for throughput.
- The off control is the same binary with the variables unset. The throughput floor is 0.97. The analysis tool is `tools/wildfire/sched_events.py`.
- The prefill sync reason is reserved but not tagged at any site. Prefill work is recorded as `prefill_tokens`.
- Stage B also delivered a parallel analyzer with byte-identical parity on recorded traces (5,123 and 1,707 iterations), interval-algebra critical-path decomposition (host wait overlapping GPU work versus exposed, with bounds) and a profiling gate (60 s window, 0.80 ratio). No removal of synchronization is recommended.
- **Unproven:** runtime behavior, overhead and output neutrality of the instrumentation. They need a GPU window.
- Engine identity: UPGL `/nix/store/zaykqkfp31vh6q4hk0mi6fgpqh9clfhq-basalt-qwen4-upstream-gridlock-0.6.2`, `bin/basalt` sha256 `19c488ac6c256df2ba7d90928ef08af8b99bda0ca2493bc46aec4965f56d43ca`. ctest passed 106/106. Earlier engine identities are unchanged.

## 5. Expert routing and batching source audit (inherited, Stage C; source-derived)
- With full residency, the pin's device-planned MoE tail is off (`expert_resources.cpp:75`). Experts use `native_router_plan` and `native_expert_grouped`. NVFP4 at 2048 x 512 uses integer-dot "multi" kernels (`iq_kernels.cu:3239`, `:3292`) with no Tensor Cores. The MMA kernels need n_embd 2304 and n_ff 1152. One kernel family serves every row count, with geometry `grid.y = R*K`.
- Going from 1 to 2 sessions changes the following:
  - the solo graph becomes the batch graph (a new capture per row count);
  - the GDN mid chain becomes a seg-split recurrence;
  - the FP16 KV QSA prelude changes;
  - the head is screened to exact.
- Above 8 packed rows (MTP2 from 3 sessions), the head uses `q80p_mmvq` and the fused GDN recurrence is off. Per-slot rows cap at 5 for 2 to 5 sessions and at 3 from 6.
- Labels in `docs/FOXFIRE_DISPATCH_PATH_AUDIT.md`: `source-derived`, `needs scheduler events`, `needs graph-node trace`. Residency is distinguished from reuse. No replacement kernel was built.

## 6. DFlash2 zero-proposal investigation (inherited, Stage C)
- Cause as in the decision above. Patch 0016 records eligibility, feature-history rows, suppression, early termination, confidence rejection (`draft_keep`) and submission.
- The natural workload `dflash2-natural.json` has four coding tasks, greedy decoding, no forced proposals, and a floor of 24 draft calls. The gate needs 3 natural windows with verifier consumption. A PROCEED, REPAIR or INCONCLUSIVE decision function is tested.
- The first-draft tensor dump and NumPy comparison are prepared as H-03. They have not run. R0 and R0D are untouched.

## 7. Diagnostic VRAM budget, G-02 (inherited, Stage C)
| item | MiB |
|---|---:|
| free after weights and slot sessions | 28,897.3 |
| hc8 copies | -347.0 |
| BF16 drafter weights | -753.7 |
| drafter ring set | -10.3 |
| drafter two lanes | -280.0 |
| not attributed (difference of two log lines) | -411.2 |
| free at cache sizing | 27,095.0 |
| expert tier, 10,240 slots | -17,280.6 |
| safety reserve (not lowered) | -1,024.0 |
| held back for later loads | -158.0 |
| **margin** | **+8,632.5** |

- `--expert-cache auto` resolved to 10,240 and pre-filled. The refusal comes from `lifecycle.cpp:143` (`d_res == nullptr`). `token_path.cpp:235-236` fills the table only with capture and the pool on, and G-02 used `--no-capture --no-pool`. The "no VRAM" message was misleading.
- The corrected H-03 cell has no `--no-capture` or `--no-pool`, uses an explicit `--expert-cache 10240` and the default reserve, and sets context to `max(4096, ceil((prompt+max_new+72)/2048)*2048)`. That is 4,096 for this workload. Residency is proved by three engine lines.
- The 411 MiB gap is not attributed.

## 8. Restoration-verifier lifecycle certification (inherited, Stage D; verified by tests, not on the host)
| requirement | mechanism |
|---|---|
| 1 starts before production is stopped | `arm` refuses a late start. `ch-window.sh` and `ch-authorize.sh` refuse unless `check-armed` passes. |
| 2 pre-window snapshot | taken before the loop starts. The record binds snapshot hash and time. |
| 3 and 4 exact launch and termination | log events `launched`, `armed_seen`, `armed_removed`. Missing evidence gives `REFUSED_NO_EVIDENCE`. |
| 5 independent restoration check | existing checks unchanged. Any failure gives `RESTORE_FAILED`. |
| 6 machine-readable verdict | schema `foxfire-restoration-verdict/1`, validated and written atomically. |

- The gate sits in new `ch-*.sh` scripts. Frozen `campaign.py` (d37f3add...), `qwen4-campaign.sh` (df6313e7...) and `qwen4-window.sh` (9fc19509...) are unchanged. The watcher, deadman and existing restoration stay independent.
- Campaign G stays uncertified. No snapshot or verdict was generated for it.
- Read-only production health checks: HEALTHY on 2026-12-06 at 03:46Z and at 06:39Z. `inkling2-rtx.service` MainPID 498992 was unchanged throughout, ExecStart identity `d1d79869788401f4`, and `/v1/models` returned 200. Neither check certifies Campaign G.
- The lifecycle has never run against a real window.

## 9. CPU test results (RERUN now, foreground, at HEAD 0f57e16)
`bash tools/wildfire/run_checks.sh` returned **exit 0**.
- pytest: **1571 passed, 2 skipped**, exit 0, 421.56 s.
- deploy shell tests (`tests/deploy/test_campaign.sh`): **passed 23, failed 0**, exit 0.
- Final line: `run_checks: exit=0`.
- Earlier background runs showed 4 failures in `tests/quantize/test_firstlight.py`. The cause is that a backgrounded job starts with SIGINT ignored, which those SIGTERM-forwarding tests rely on. The file passes in the foreground (18 passed). The recorded results are foreground runs.
- Earlier per-stage results (inherited): A 1417 passed, B 1452, C 1498 with ctest 106/106, D 1535, E 1571.

## 10. New host-frozen plan identities and maintenance budgets (inherited, Stage E; verified on esnixi at freeze time, not rerun)
Campaign `foxfire-gridlock-h-v1`, engine UPGL (identity in section 4). Admission is the per-plan time limit in seconds.

| Gate | Plan id | Admission s | Host plan_sha256 |
|---|---|---:|---|
| H-01 | `h-01-instrumentation-validation-v1` | 1088 | `cad6f8a6d3c68ad8ad3e5ce1c9c6fdd76dd95577145a8bc14e212d52d5fab9f8` |
| H-02 | `h-02-dflash2-natural-gate-v1` | 638 | `6882b175997b578309794982b4078936761139a45bd6fc46cbd3be157947026e` |
| H-03 | `h-03-first-draft-capture-v1` | 608 | `a723f3316a3f40ce3be1690c48bf0334a5806201c10c3c9afff6c3f67a7a8124` |
| H-04 | `h-04-concurrency-s0-v1` | 3048 | `bc59f5323dee1bed1763da556fc89a299c8ec6eb6c8cc160e5e3c7f2bd7364a9` |
| H-05 | `h-05-concurrency-mtp2-v1` | 1928 | `03b9ca83e983e8395a806d2b3607e38018076dc5c5b5d895f1f4c476ae89daca` |
| H-06 | `h-06-mtp-8k-corrected-v1` | 968 | `7acafe070808879feec83a0e83940f681fc8737c8011ded8df09b0871af80e70` |
| H-07 | `h-07-mtp-128k-corrected-v1` | 798 | `1230367e9ee0e3c2670a093bf2213141f9f058d3d0a2bcbbc656f5dbf9e66a1c` |
| H-08 | `h-08-level6-confirmation-v1` | 838 | `7b1d84bcc2df89115cb88e7540a14b53a2d820e96fed614d100547a66b6f7d28` |

Spec sha256 values:
- H-01 `116fe75df00ca9b62ecf001838edee1fe3900a758c85d8baa7f74c9fbf6b69b2`
- H-02 `3e2269a9320b146672cc4517b2d70d887165a8ee714017ac84a74c7d41c68a80`
- H-03 `a0ab62961f9750ce58b51f115b973e1c83beeaf06478970cf48bdd9493012f7b`
- H-04 `23d47bcb8a3a5323ac7a849a0d35efa24501a16bacda25a4cb1a7a1eda577458`
- H-05 `f561fc04de0108b1a5d6441ee8efcc431b9da1d03956ef48bb4fcfba1fe304b8`
- H-06 `17ffdacb0afef72995a95627022cc1ed754e0c1c02d5b762374e274853ad663d`
- H-07 `fd8a89e79ce2e77b517ced432bc5587df3c6f70f1d55946ea4538c05bb97120d`
- H-08 `e230da910f5269ebd434024a0f78740f18c3abc18f9eaee939bf91e78194c959`

Manifests and staging:
- CPU manifest `results/wildfire/gridlock-h/frozen-plans.json`: sha256 `a73534fb411b98858c93acad46e6de54360dc85dcbd7b599975bb9622ebced2f`.
- Host manifest `/var/lib/foxfire/stage/ch-host-frozen-plans.json`: sha256 `149abbd64db8e7b8c107c4081b8a6b09cf4659866fb9db1837dc89c7b86ab135`. It differs from the CPU manifest only in `host_frozen` and `plan_sha256`. No host hash equals its CPU precomputed value.
- Host freeze exited 0 in 299 s. Re-validation on the host reported only "no unconsumed authorization" for all 8 plans (exit 1, as expected before authorization).
- Staged commit 7a7ea9f. Archive sha256 `02b90956dddd1212cf258f6c228c1d7e2e7d04acd8240af20a2ca1b8c6742797`. Installed tree digest `47f18683f8cfbe364ddf6d6ca1e5d18b60d06c9d6ed4def17287cfa61156c05b`.
- Bound scripts: `ch-authorize.sh` `2fd58307238bf1e0b4c9b71c820fa3299e7b23b709a6185811dfaa775dd5a9c4`, `ch-window.sh` `c357def39130c782b27daf927b749551f592a1ed0550999e0471bc5a7ef3993f`.

**Maintenance budget:** one window and one stop of `inkling2-rtx.service`, in the order H-01 to H-08.
- Cap: (9,914 s admissions + 210 s restoration reserve + 30 s start margin) x 1.10, rounded up to 100 s = **11,200 s**.
- Worst case 10,154 s, slack 1,046 s. Expected outage about 4,304 s, assuming half of each timeout.
- The single 11,200 s window follows the owner's instruction that outages do not matter. It is larger than Campaign G's 2,700 s cap. The controller is unchanged and takes the cap as an argument. It admits a plan only if its budget plus the reserve fits before the deadline.
- The request document is `docs/FOXFIRE_CAMPAIGN_H_AUTHORIZATION_REQUEST.md` and is marked NOT AUTHORIZED. The matched Inkling design and its authorization request are likewise NOT AUTHORIZED.

## Open items and caveats
- The following are unproven until a GPU window: instrumentation runtime and overhead, natural DFlash2 proposals, the 4,096-token context, and the Nsight window placement (delay 80 s, 20 s capture, level 2, eight repeats). A missed placement makes the evidence diagnostic only.
- The CPU ledger (116 entries) and the host ledger (153 entries) diverge. They were not merged. The host ledger is unchanged, sha256 `e8e88e0f...`.
- The flake checkout on 192.168.133.3 has no qwen4 engine and was not edited. Wiring the engine in there needs an owner decision.
- gremlin-1 rebooted during one test build. The cause is not investigated, and both builds were rerun and passed.
- The 411 MiB VRAM gap is unattributed. Pack hashes were not recomputed separately.
- `.agents/` is untracked in this repository, so this report is committed only if added explicitly.

**Nothing is authorized. Returned for authorization.**
