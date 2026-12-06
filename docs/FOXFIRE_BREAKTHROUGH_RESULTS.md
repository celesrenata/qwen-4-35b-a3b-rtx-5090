# FOXFIRE BREAKTHROUGH: results and request for authorization
Base `ffedbb9`. The answers below follow the "Required return" of the directive in order. Every item points at the document or file that holds the evidence. **No GPU execution, production interruption, production benchmark traffic, promotion, driver, NixOS, routing, OmniRoute or profiling-permission change, publishing or push occurred in this workflow.** The only host actions were read-only checks and the staging described in item 10 (archive install, one `nix copy` of an engine closure, three lines in `campaign.env`, `campaign.py freeze`, bound stage scripts).
Status: **NOT AUTHORIZED.** Campaign H waits for the owner (`docs/FOXFIRE_CAMPAIGN_H_HOST_FROZEN_AUTHORIZATION_REQUEST.md`).
## 1. Corrected Campaign G metrics
Stage A (`docs/FOXFIRE_STAGE_A_RESULTS.md`, `docs/CAMPAIGN_G_ANALYSIS_CORRECTION_1.md`, files under `results/campaign-g-cg-w1-r1/analysis/correction-1/`, original evidence untouched). The server-mode done-line `[server] sN done` is now parsed (batch `DONE` lines still are); real Campaign G logs are fixtures (8K 7 of 7 lines, 128K 3 of 3). Single-session rates, warmed, server decode over the union of active intervals:
| figure | original (tok/s) | corrected |
|---|---:|---:|
| GL-A s0 level 1 | 624.0 | 311.7 |
| GL-B s0 level 1 | 816.4 | 315.5 |
| GL-B MTP2 level 1 | 1,331.9 | 448.5 |
| warm single request | 283 | 311.7 decode (282.6 whole request) |
## 2. Recovered 8K and 128K no-speculation evidence
| arm | context | KV | decode tok/s (server) | status |
|---|---:|---|---|---|
| GL-M8K s0 | 8,192 | FP16 | 284.7 to 297.3 | recovered, no speculation |
| GL-M128K s0 | 131,072 | NVFP4 | 287.8 to 294.8 | recovered, no speculation |
The 8K arm used FP16 KV and the 128K arm NVFP4 KV. The similar rates are encouraging; they do not establish context-length invariance under identical precision. No MTP measurement was recovered and none was invented. Campaign H plan H-06 adds an 8K NVFP4 pair (s0 and MTP 2) so the comparison can be made at one precision.
## 3. Explanation of the anomalous decode-active rates
`docs/GRIDLOCK_TIMING_AUDIT.md`. The numerator was all `completion_tokens` (512), including thinking tokens the server generated before the first visible stream event; the denominator started at the first visible event (first stamp to end). Dividing 512 tokens by 0.82 s gave 624. 512 tokens over the whole 1.81 s request give 283, the warm single-request observation. The server's own decode rate for the same request is 311.7 tok/s. The 816 and 1,332 figures have the same cause. Cold initialization (about 8 s before the server's timers; cause between initialization and admission undetermined) is a separate column. MTP visible-token counts are approximate because events coalesce.
## 4. Scheduler instrumentation implementation
`docs/FOXFIRE_SCHEDULER_INSTRUMENTATION.md`, `docs/FOXFIRE_STAGE_C_RESULTS.md`. Engine UPGL (`patches/basalt/series.upstream-gridlock`: patches 0015 to 0018 on UPDF), environment-gated categories `iter, rows, graph, state, prefill, sync, kpath, expert` via a preallocated ring and a writer thread; no CUDA call in any hook, no per-token write. Off control: the same binary with the variables unset. The expert category (0017) adds one kernel per MoE layer, so it is labelled perturbing, compared on token ids only, never used for a throughput claim. Analysis: `tools/wildfire/sched_events.py` (control verdict: tokens, proposal content, width histogram, throughput floor 0.97 for host-side arms). Built and unit-tested on gremlin-1 (106 of 106 ctest), never run on a GPU. Campaign H plan H-01 runs the controls.
## 5. Expert routing and batching source audit
`docs/FOXFIRE_TENSORFIRE_EXPERT_AUDIT.md`, `docs/FOXFIRE_UPSTREAM_BATCHING_AUDIT.md`, `docs/FOXFIRE_DISPATCH_PATH_AUDIT.md`. In a fully resident run the pin's device-planned MoE tail is off; experts run `native_router_plan` plus `native_expert_grouped`, NVFP4 at 2048 x 512 on integer-dot kernels (no Tensor Cores), one kernel family for every row count, geometry `grid.y = R * K`. Going from one to two sessions changes the solo graph to a batch graph (new capture per row count), the GDN mid chain to a segment-split recurrence, the QSA prelude for FP16 KV, and the head from screened to exact; above 8 packed rows the head uses `q80p_mmvq` and the fused GDN recurrence turns off. All of this is source-derived and labelled `needs scheduler events` or `needs graph-node trace`; nothing measured yet decides the bottleneck, so no replacement kernel is proposed. Stage B (`docs/FOXFIRE_STAGE_B_RESULTS.md`): 98.3 % (no speculation) and 98.9 % (MTP 2) of host synchronization time overlaps GPU execution, so the reported 29.5 % and 72 % shares are mostly waits on useful work; no synchronization removal is recommended.
## 6. DFlash2 zero-proposal investigation
`docs/FOXFIRE_DFLASH2_ZERO_PROPOSAL_INVESTIGATION.md`. G-01 reported one proposal-log line while its draft log shows 17 windows (15 wider than 1, 97 drafts offered, 90 accepted, 93 %). Cause: `batch_round.cpp` writes the `W` line and never calls `proposal_record` (patch 0013 covers only the solo loop). **G-01 verdict: REPAIR** (log coverage gap, not a drafter defect; no natural window yet). UPGL records eligibility, feature-history rows, suppression, early termination, confidence rejection and submission, and the batched-round proposal log. **G-02 verdict: REPAIR** of the cell: no capture happened because `--no-capture --no-pool` leaves the verifier without its expert tier. Campaign H plans H-02 (at least three natural windows, no forced proposal) and H-03 (first-draft dump plus offline independent NumPy replay) decide PROCEED, REPAIR or INCONCLUSIVE. F-03 and F-04 stay HELD.
## 7. Explicit diagnostic VRAM budget
`docs/FOXFIRE_G02_VRAM_BUDGET.md`. `--expert-cache auto` did not fail on VRAM: it resolved to 10,240 slots; the refusal is `lifecycle.cpp:143` (`hits.d_res == nullptr`) because `token_path.cpp:235-236` fills the table only with capture and the pool on. Corrected cell: no `--no-capture`/`--no-pool`, explicit `--expert-cache 10240`, default reserve, context 4,096.
| item | MiB |
|---|---:|
| free after weights and slot sessions | 28,897.3 |
| hyper-connection copies | -347.0 |
| BF16 drafter weights | -753.7 |
| drafter ring set (1 session) | -10.3 |
| drafter two lanes | -280.0 |
| not attributed | -411.2 |
| free at cache sizing | 27,095.0 |
| expert tier, 10,240 profile slots | -17,280.6 |
| safety reserve (not lowered) | -1,024.0 |
| held back for what loads after | -158.0 |
| margin | +8,632.5 |
## 8. Restoration-verifier lifecycle certification
`docs/FOXFIRE_RESTORATION_VERIFIER.md`, `docs/FOXFIRE_STAGE_D_RESULTS.md`. `arm` starts before production is stopped, records the pre-window snapshot, observes the exact launch and termination, verifies the restored service independently and writes a `foxfire-restoration-verdict/1` verdict; the bound stage scripts refuse (exit 1, nothing changed) unless `check-armed` passes. The watcher, deadman and `restore-prod` are independent and unchanged. `preflight.check_restoration_helper` returns no errors. Campaign G is not certified; no snapshot was generated for it afterwards. Controller `tools/wildfire/campaign.py` is unchanged (sha256 `d37f3add...fe02f5`), as are `qwen4-campaign.sh` and `qwen4-window.sh`; the new gate lives in the new `ch-*.sh` scripts.
## 9. CPU test results and exit codes
| command | exit | result |
|---|---:|---|
| `bash tools/wildfire/run_checks.sh` (pytest, foreground) | 0 | 1571 passed, 2 skipped (427 s) |
| `bash tools/wildfire/run_checks.sh` (deploy shell tests) | 0 | passed 23, failed 0 |
| `bash tools/wildfire/run_checks.sh` (overall) | 0 | `run_checks: exit=0` |
| pytest Campaign H subset (test_campaign_h, test_campaign_h_rules, test_foxfire_campaign_h_request, test_foxfire_inkling_docs, test_verifier_gate, test_preflight*, test_runtime_gates, test_campaign_g, test_agent_load) | 0 | all passed |

Note: two earlier `run_checks.sh` attempts were started in the background (`nohup ... &`) and showed 4 failures in `tests/quantize/test_firstlight.py` (SIGTERM-forwarding tests: `killed_after_grace` true). Cause: a background job starts with SIGINT ignored, which those tests rely on. The same file fails when started in the background and passes in the foreground (18 passed), independent of this stage's changes. The recorded result is the foreground run.
Other commands: `gen_campaign_h.py` exit 0 (it runs `preflight.certify` on every cell and the manifest) and `--check` exit 0; `bash tests/deploy/test_campaign.sh` 23 passed, exit 0; gremlin-1 `nix build .#basalt-upstream-gridlock` and its `-cpu-tests` exit 0 (106 of 106 ctest, Stage C). On esnixi: `nix-store --verify-path` exit 0 for all five engines, `campaign.py freeze` exit 0 (299 s), `qwen4-campaign.sh validate` window 1 exit 1 with only `no unconsumed authorization` for the eight plans (expected before authorization), both bound scripts' identity checks exit 0.
## 10. Campaign H: host-frozen plan identities and maintenance budget
Campaign `foxfire-gridlock-h-v1`, host manifest `/var/lib/foxfire/stage/ch-host-frozen-plans.json` sha256 `149abbd64db8e7b8c107c4081b8a6b09cf4659866fb9db1837dc89c7b86ab135`, archive `foxfire-repo-7a7ea9f.tar` sha256 `02b90956dddd1212cf258f6c228c1d7e2e7d04acd8240af20a2ca1b8c6742797`, tree digest `47f18683f8cfbe364ddf6d6ca1e5d18b60d06c9d6ed4def17287cfa61156c05b`. One window (owner: outages do not matter, group everything): derived absolute outage ceiling 11,200 s (sum of full admissions 9,914 s + 240 s reserve and margin, +10 %, rounded up to 100 s); worst case 10,154 s; expected 4,304 s (an assumption until measured). Plans are separately authorized and single-use; the order is the priority order.
| Gate | Plan id | Admission | Host plan_sha256 |
|---|---|---:|---|
| H-01 | `h-01-instrumentation-validation-v1` | 1,088 s | `cad6f8a6d3c68ad8ad3e5ce1c9c6fdd76dd95577145a8bc14e212d52d5fab9f8` |
| H-02 | `h-02-dflash2-natural-gate-v1` | 638 s | `6882b175997b578309794982b4078936761139a45bd6fc46cbd3be157947026e` |
| H-03 | `h-03-first-draft-capture-v1` | 608 s | `a723f3316a3f40ce3be1690c48bf0334a5806201c10c3c9afff6c3f67a7a8124` |
| H-04 | `h-04-concurrency-s0-v1` | 3,048 s | `bc59f5323dee1bed1763da556fc89a299c8ec6eb6c8cc160e5e3c7f2bd7364a9` |
| H-05 | `h-05-concurrency-mtp2-v1` | 1,928 s | `03b9ca83e983e8395a806d2b3607e38018076dc5c5b5d895f1f4c476ae89daca` |
| H-06 | `h-06-mtp-8k-corrected-v1` | 968 s | `7acafe070808879feec83a0e83940f681fc8737c8011ded8df09b0871af80e70` |
| H-07 | `h-07-mtp-128k-corrected-v1` | 798 s | `1230367e9ee0e3c2670a093bf2213141f9f058d3d0a2bcbbc656f5dbf9e66a1c` |
| H-08 | `h-08-level6-confirmation-v1` | 838 s | `7b1d84bcc2df89115cb88e7540a14b53a2d820e96fed614d100547a66b6f7d28` |
What each plan measures: H-01 off, host-side and expert-counter instrumentation controls; H-02 BF16 DFlash2 natural proposals (at least 3 windows); H-03 first-draft capture with `--expert-cache 10240`, context 4,096; H-04 and H-05 concurrency 1, 2, 4 without speculation and with MTP 2 (matched per-sequence prompt and 512-token budget, fp16 KV, 8,192 context, 10,240-slot residency, three instrumentation arms, a bounded Nsight pair at level 2 judged against the 0.80 ratio); H-06 and H-07 corrected 8K and 128K MTP 2 plus the 8K NVFP4 pair; H-08 level 6 confirmation. Not rerun: 8K and 128K s0, Campaign G's GL-A and GL-B accounting (recovered offline). Concurrency cells use short prompts because 8K prefill (2.5 s per prompt) staggers the sessions beyond the 1.7 s decode of 512 tokens, so their decode intervals could not overlap; the `decode-overlap` gate requires at least 0.80.
Decisions made without asking (recorded in the manifest and the ledger): one window with a derived cap; plan order; UPGL copied to esnixi by `nix copy` from gremlin-1; the host's live ledger kept (743,621 B, 153 entries) because it holds Campaign G's authorizations and runs and the CPU ledger lacks them (not merged); `engine-UPGL.json` CLI table copied from UPDF (the patches add no option).
Open before a run: owner authorization after arming the verifier; unproven until the window: every runtime behaviour of UPGL and its overhead, natural DFlash2 proposals, the 4,096-token context, the Nsight interval placement.
Read-only production check after staging: `.agents/tasks/foxfire-breakthrough/notes/health-check-2.md` (healthy, MainPID 498992 unchanged).
