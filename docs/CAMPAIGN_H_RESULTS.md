# Campaign H results (window 1, run `ch-w1-r1`)

Campaign `foxfire-gridlock-h-v1`, one maintenance window on esnixi, host run directory `/var/lib/foxfire/runs/ch-w1-r1`. Authorization: `.agents/tasks/foxfire-h-execute/authorization.md`. Raw evidence is under `results/campaign-h-ch-w1-r1/raw/` (gitignored). Detail documents: `results/campaign-h-ch-w1-r1/analysis/{final_analysis,traces,sass}.md`.

Scope: no push or publish, no F-03/F-04, no second window, no deployment, flake, driver or routing change. No repo code was touched, so `run_checks.sh` was not run.

## 1. Evidence identities

| Item | Identity |
|---|---|
| Approved host manifest (`ch-host-frozen-plans.json`) | `1d31542c70fa8afcb95da33fbba4335198d772d13bdd1bc61a614507ffd6797a` (the pulled copy hashes to the same value; the verifier verdict also records it) |
| Approved archive | `eb17a1be560ab15ad83dbfe32249aec36a9aadc8467181bb8870a3c36552640d` |
| Approved installed tree digest | `1f5b49e40c1219bc0547254338c60190928da6413c5cfa3b276284edd67e3055` |
| Raw manifest `results/campaign-h-ch-w1-r1/raw-manifest.sha256` | `a134a479bf1487af6bfe97e7748269894982ca4b8ad21411d3dead7dfc8c5b4d` (589 files, all verified against host hashes, 0 mismatches) |
| Final host ledger (`raw/host-ledger/QUANTIZATION_EXECUTION_LEDGER.md`) | `75eaf7e04919bb4bcdb0c9430265486f465b0dcce5b200f7fed75b34785c5282` (934,471 B, 15,694 lines) |
| Host ledger before authorization (`raw/stage/ch-ledger-pre-authorize.md`) | `e8e88e0fc7ebe1d8b7ae6d110c6385cde5524457d553a39eb7078722eae42703` (743,621 B). The first 743,621 B of the final ledger hash to this value, so the history was preserved. 24 entries were appended. |
| Host ledger after authorization, before launch | `bed388aaa83ef13ffdf0353e7dfd9769a30c9a2fbbeda2c27f65818af2f12103` (from `authorize.md`; that intermediate file was not pulled, so this value is cited and not re-verified here) |
| Controller result `raw/run/campaign-result.json` | `529833c9f543c50f710ca607e8d5fb36ad8e7546d0b7ca7a6d4547b128288972` (final, `fatal` null, `acceptance_evaluated` false, controller exit 1 because plans failed) |
| Verifier verdict `raw/stage/ch-verdict-w1.json` | `b1169b49b20d3788a3084f1e5ac1cb118ce26b0e57234670a3a6253dba1e2eb2` |
| Pre-window snapshot `ch-snapshot-w1.json` | `94a3b7c8f48a4dbb4ec7f412600f4776fd07460c462908cd50c188c83f5bda2d` |
| Window script `ch-window.sh` | `a30264304c67dd99537f9b456b4e983065080bb5a1f7bc08165326e0400f7a38` |
| Launch override record | `412290acfe3e1511c338b0a9789c55f27fc6418f73e8a7306f33d907d16a6d80` |
| Analysis documents | `final_analysis.md` `46795aa731e120017d428bc7c1fcf8da2bcfb4fe4fd7016b3254e54380c4baa8`; `traces.md` `8bfa386e060ade7f8f2781ae6b199905d29caf40e2556e2e5ed2c8ba1c63f11e`; `sass.md` `8c36e77ad782ef373b36de31fc922763fe2c3335b7f640ea59d5bacdd4a3efac` |

## 2. Authorization and consumption ledger

All 24 appended host-ledger entries are listed. Plan hashes below are the host ledger `plan_sha256` values, which equal the controller's `plan_sha256` for each plan. Authorizations were recorded 2026-12-06T09:22:55Z (UTC), approved by `celes (owner)`, single use.

| Plan | Experiment | Authorization id | Plan sha256 | Consumed (UTC) | Run entry (UTC), outcome, duration |
|---|---|---|---|---|---|
| H-01 | `h-01-instrumentation-validation-v1` | `9fb56e0ba384472883bf64dbc9025183` | `e272c773018bf22aacfbb4fa7bdb0a5b46928b624d13c54d9d9fdac5a25428d4` | 09:30:26 | 09:31:17 completed, 51.4 s |
| H-02 | `h-02-dflash2-natural-gate-v1` | `460166fec8564212a8ebf7406e324e48` | `5236eef5fb10babaf1fa7bd51d78d0d3a2085dfbf624be337698738b9fe4d14c` | 09:32:17 | 09:32:43 failed, 26.31 s |
| H-03 | `h-03-first-draft-capture-v1` | `c4518a1870674165b1e169ef8e4ed670` | `7df12246b7f245b31b86492bc9d5f19edee0f484414862ccccc6e2f5e59b4426` | 09:33:40 | 09:34:04 completed, 23.86 s |
| H-04 | `h-04-concurrency-s0-v1` | `34242c867f67495c8f08187f18dceacc` | `5ddeb09ede913573424f4a7c17a6298afa667ee01fe4a67afb1c169c83a07040` | 09:34:32 | 09:37:51 failed, 199.0 s |
| H-05 | `h-05-concurrency-mtp2-v1` | `3d6c80dee53f4649882bb5c92ddd05d8` | `8228ecd7bd126de42f16d7caf8f5b14275a02d146ad4f314620edf823105f103` | 09:38:23 | 09:41:33 failed, 190.72 s |
| H-06 | `h-06-mtp-8k-corrected-v1` | `46a197dcc5b74edfbf83beafdf781731` | `eec1eb0f9ff84c37bf7a75688619b919c16c720b7c6d88becb5a07ec2b8a4c38` | 09:42:03 | 09:43:37 completed, 94.15 s |
| H-07 | `h-07-mtp-128k-corrected-v1` | `938adaf0abf24b1fa16a40ccba9fc11e` | `ecc311cf6440c4da17310a377e00f56e2d0383d1938d5865e51f9f3891cb285a` | 09:44:07 | 09:46:16 completed, 128.37 s |
| H-08 | `h-08-level6-confirmation-v1` | `b60063ee3e8a410880ecba08c59165b1` | `8d567ab7728b8d3d0ece66b0c4a92f7a7d7ee5b820ef6479d10b65b9b59ba698` | 09:46:46 | 09:47:44 completed, 58.34 s |

- 8 authorizations, 8 consumptions, 8 run entries. Each authorization was consumed exactly once.
- Not consumed: the first-freeze Campaign H identities (host manifest `149abbd64db8e7b8c107c4081b8a6b09cf4659866fb9db1837dc89c7b86ab135`, plan hashes such as H-01 `cad6f8a6...`), the superseded Q authorizations, and the held F-03/F-04 authorizations. The appended range contains no reference to them.
- The run-entry `duration_s` (a ledger step) is shorter than the controller plan `duration_s` (which includes provenance, release and monitoring).
- The CPU-side ledger `docs/QUANTIZATION_EXECUTION_LEDGER.md` and the host ledger have separate histories and neither is a prefix of the other. Both are preserved. The host ledger is the execution authority. This repository's ledger gets one new run entry that points at this document.

## 3. Launch, outage and restoration

- Launch: the first attempt refused before anything was stopped, because the frozen `ch-window.sh` does not set `MAX_WINDOW` and the window script defaulted to 7,200 s. Owner option A: relaunch with `MAX_WINDOW=11200 bash ch-window.sh 1`. No file or hash changed. The ledger has no kind for an override note and is append-only, so the record is `raw/stage/ch-launch-w1.override.txt` (hash above).
- Window: opened 01:29:56 PST, 11,200 s, deadline 04:36:36, deadman at +11,020 s. Controller ended 01:47:45. No plan was deferred. About 10,000 s remained when H-08 was admitted. Plan durations total 1,065 s.
- **Actual outage: 1,074 s** (`outage-1796549396.txt`: t0 stop 1796549396, production down 1796549399, restore issued 1796550467, healthy and verified 1796550470). Ceiling 11,200 s, so 10,126 s under it. Production was healthy 10,126 s before the deadline. The 210 s restoration reserve was not used.
- **Independent restoration verdict: `RESTORE_FAILED`, exit 1**, left as written. 12 of 13 checks passed (`window_evidence`, `service_active`, `exec_identity`, `main_pid`, `gpu_lease`, `gpu_query`, `gpu_processes`, `gpu_memory`, `models`, `chat`, `no_armed_window`, `profiling_unchanged`). The single failure, `no_experimental_process`, matched pid 3625675, the operator's own polling shell whose command line contained `foxfire-fl`. That process no longer exists. The verifier was not re-run.
- Restoration status from direct read-only checks (`.agents/tasks/foxfire-h-execute/restoration.md`): `inkling2-rtx.service` active (MainPID 3771634), `/v1/models` returns `inkling-2-mini` loaded, ExecStart identity `d1d79869788401f4` matches the pre-window snapshot (the verifier's `exec_identity` check passed; this identity was not recomputed independently), campaign service, watcher and deadman inactive, no armed window. So production is restored, and the formal verdict is a false positive caused by the observer. I am not certifying a clean verifier pass.

## 4. Per-plan execution and evidence status

| Plan | Controller status | Duration s | Evidence |
|---|---|---:|---|
| H-01 instrumentation | evidence_complete | 78.4 | Qualified for MTP2: host arm ratio 1.0004 (465.275 to 465.475 tok/s), expert arm 0.9728 (perturbing, token ids only). Instrumented throughput is not forced to `diagnostic_only`. The non-speculative arm has no own control. |
| H-02 natural DFlash2 | **failed** | 85.6 | `reconcile` failed (committed 1076, delivered 1082, difference -6, allowed 0..28). Proposal data was recorded. |
| H-03 first draft and VRAM | evidence_complete | 80.5 | Capture, provenance, repr and VRAM checks pass. |
| H-04 non-speculative concurrency | **failed** | 227.9 | Trace cell at concurrency 1 returned 1 (server ended at the profiler's 10 s capture, 9 of 12 bursts finished). Concurrency 2 and 4 trace and control cells and kernel-enumeration cells did not run. Throughput and expert statistics at concurrency 1, 2, 4 exist. |
| H-05 MTP2 concurrency | **failed** | 221.8 | Same failure (10 of 13 bursts). At concurrency 4 the host and expert cells have decode overlap 0.69 and 0.36, below 0.80. |
| H-06 8K | evidence_complete | 124.3 | Unprofiled, n=7 per cell. |
| H-07 128K | evidence_complete | 158.6 | Unprofiled, n=3. |
| H-08 six sessions | evidence_complete | 88.1 | Three bursts per arm, two with overlap at or above 0.80. The frozen comparison is `inconclusive` for both arms because its reference cells never ran. |

Consequence: the traced 1-to-2 session transition is missing. The one trace cell per arm was rejected as `diagnostic_only` (the repo gate had labelled it `quantitative`, ratios 0.969 and 0.957; I overrode that, and both labels are in `labels-recomputed.json`).

## 5. Analysis items

### 5.1 DFlash2 proposal reconciliation (H-02): FAILED

227 windows, 940 natural proposals offered, 849 accepted (90.3%), no prompt-lookup windows, 1076 committed against 1082 delivered (-6). EOS truncation by position is +7 tokens (2+2+2+1), inside the bound. The failure comes from the proposal log not tiling the sequence: 14 tokens unlogged after window 77 in co-merge, and a 1-token overlap after window 214 in co-wordfreq. The reasons log also has 221 `window_decision` records for 227 windows. Cause of the gaps: unknown. Confidence: high on counts, high that it is an accounting gap and not excess truncation, low on cause. Acceptance 90.3% could be slightly off.

### 5.2 Independent NumPy first-draft comparison (H-03): PROCEED

4 of 4 captured calls replayed, 28 of 28 draft tokens equal the engine's, all 47 compared stages are under the 2^-7 tolerance, the worst is `l0.attn_norm` at 0.0072 (about 92% of the limit). Limits: the replay starts from the engine's own captured taps (layers 19, 23, 27, 31, 35), the top-k, selector-score and first-token stages were not dumped, and only 2 tasks are covered. Confidence: high on drafter arithmetic, medium on the tap definition. It does not show the draft is good enough to ship, which the H-02 failure leaves open.

### 5.3 GPU memory (H-03)

Total 32,607 MiB, baseline 991, weights load +21,269, first serving +386, peak 22,779, steady 22,735, **minimum free 9,828 MiB** (reserve 1,024), released at stop. Campaign-wide minimum free 9,810 MiB (H-02). Sampling every 0.5 s, so a shorter transient is not visible. Confidence: high.

### 5.4 Concurrency throughput at 1, 2, 4 and 6 sessions

Window aggregates read about 2x high in absolute terms (concurrency 1: 605 against a 297 tok/s server rate), so use the ratios.

| Sessions | Non-speculative vs 1 | MTP2 vs 1 | MTP2 / non-spec |
|---:|---:|---:|---:|
| 1 | 1.00 | 1.00 | 1.23 |
| 2 | 1.62 | 1.36 | 1.03 |
| 4 | 2.45 | 2.18 | 1.10 |
| 6 | 3.14 | 2.54 | 0.99 |

Level 6 comes from a host-event cell compared with uninstrumented references, and counts are small. Post-hoc plateau check, diagnostic only: R = agg(6)/agg(4) is 1.28 for non-speculative (still scaling) and 1.17 for MTP2 (inconclusive). Packed verification: one target call per iteration in 97.6 to 99.3% of iterations at 2 or more sessions (high confidence). Confidence in ratios: medium for non-speculative, low to medium for MTP2.

### 5.5 Expert union, occupancy, overlap and reuse (high confidence in counts)

| Case | Union per layer / entries | Reuse fraction | Unique weight bytes per iteration |
|---|---|---:|---:|
| non-spec, 1 session | 8.0 / 8 | 0 | 0.566 GB |
| non-spec, 2 sessions | 14.17 / 16 | 0.114 | 1.003 GB |
| non-spec, 4 sessions | 23.12 / 32 | 0.277 | 1.637 GB |
| MTP2, 1 session, 2 rows | 12.30 / 16 | 0.231 | 0.870 GB |
| MTP2, 4 sessions, 6 rows | 29.19 / 48 | 0.392 | 2.07 GB |

Cross-session overlap is low, rows within one MTP2 session reuse more, and the union stays under 12% of the 256 experts per layer. Estimated expert traffic is 177 to 343 GB/s, about 10 to 19% of nominal peak (low to medium confidence). Device-planned MoE was off because every expert is resident.

### 5.6 Integer-dot versus Tensor Core dispatch

The traces hold no kernel-level data (graph-level tracing, only checkpoint-copy kernels in the kernel table), so no runtime dispatch evidence exists. Static SASS (cuobjdump and nvdisasm 13.5.37, 105 cubins, 3,979 functions): decode expert and output-head kernels use integer dot `IDP.4A.S8.S8`. `mul_mat_q` (prefill MMQ) is integer Tensor Core `IMMA`. Native FP4 Tensor Core `OMMA...E2M1` exists only in 10 `prefill::fp4` GEMM functions. Which variant launched is not shown. Confidence: high on opcode class per kernel, medium that these kernels serve Qwen4 decode, low on any time share.

### 5.7 CUDA graph capture and replay

Replay covers 99.4 to 100% of iterations, no events dropped. Capture, instantiate and update cost about 0.3% of the trace, with capture repeating once per request. A 2-session batch graph captures once on first use, costing a few ms. Confidence: high.

### 5.8 Host synchronization overlap versus critical-path extension (diagnostic only, 1 session)

Host sync spans 81 to 92% of the serving span, and 99.8% of it overlaps GPU execution, so it is waiting, not avoidable overhead. GPU idle is 2.0% (non-spec) and 2.2% (MTP2). Critical-path extension upper bound is 2.0% (non-spec) and 4.0% (MTP2). Overlap versus extension at 2, 4 and 6 sessions is unobserved. No sync removal is recommended. Confidence: medium.

### 5.9 GDN, attention and output-head dispatch

Runtime separation is not possible with graph-level traces. Recorded structure: graphs for 1 to 4 rows have 229 programmatic dependent launches and 5 to 6 rows have 290. One session runs the solo path and two or more run the batch path, so the 1-to-2 transition changes graph family as well as row count, and the cost split is unmeasured. `head_screened` was false in every graph. State snapshot and restore events were 0 and commit was 1 per iteration. Static SASS: `gdn_chunk` and attention decode use HMMA; GDN gating, ab and commit kernels use no MMA; `mkmid_a3b::k_mid` mixes IDP and IMMA by instantiation; output-head kernels use IDP. Confidence: high on the static classes, none on runtime shares.

### 5.10 Performance progression (single session, decode tok/s, median)

| Context | Configuration | KV | Decode | Prefill | TTFT |
|---|---|---|---:|---:|---:|
| 8K | non-speculative | nvfp4 | 312.7 | 3.5k | 2.2 s |
| 8K | MTP2 | nvfp4 | 470.5 | 3.5k | 2.2 s |
| 8K | MTP2 | fp16 | 474.7 | 3.8k | 2.0 s |
| 32K | non-speculative | fp16 | 293.3 | 3.7k | 8.6 s |
| 32K | MTP2 | fp16 | 441.1 | 3.7k | 8.7 s |
| 128K | MTP2 | nvfp4 | 427.0 | 3.4k | 38.1 s |

The 32K rows are Campaign F cell F-05b, a different engine build, workload set and fp16 KV. They are a reference and not a matched measurement. Decode falls about 10% from 8K to 128K, prefill is flat, so time to first token grows linearly. nvfp4 against fp16 KV at 8K is within noise (-0.9% median, +2.4% token-weighted). Confidence: medium (7 requests per cell, 3 at 128K, one run).

### 5.11 H-08 against lower concurrency

The frozen criterion could not be evaluated and both arms are `inconclusive`. The post-hoc figures are in 5.4 and are diagnostic only.

### 5.12 Ranked optimization candidates

1. Concurrency-aware speculation (medium confidence). MTP2 gives +23% at 1 session and about 0% at 6, so disable it or shrink its window at high load.
2. Long-context prefill (medium that it dominates latency, low on the fix). 128K waits 38 s for the first token at about 3.4k tok/s. A native FP4 Tensor Core path exists only for prefill, and nothing shows whether it is launched.
3. Higher concurrency and batched-decode scaling (medium). Non-speculative still scales at 6 sessions, nothing was measured above 6.
4. DFlash2 as the speculation source (low to medium). 4.0 to 6.8 tokens per window against MTP2's 2.0 to 2.3, but the tasks differ and H-02 accounting failed, so it is not comparable.
5. Not worth pursuing on this evidence: host-sync removal at 1 session (at most 2 to 4%), graph overhead (about 0.3%), expert traffic (10 to 19% of peak), cross-session expert reuse (low).
6. Unresolved: whether decode experts should run on Tensor Cores instead of integer dot. It needs a kernel-level trace at 2 sessions.

## 6. Remaining evidence limitations

- Both trace cells failed, so there are no 2- or 4-session traces, no kernel-enumeration cells and no 1-to-2 GPU timeline.
- Traces are graph-level only. Dispatch evidence is static SASS.
- Frozen H-08 reference cells did not run.
- H-01 qualified only the MTP2 arm.
- H-02 reconcile failed with an unexplained 14-token log gap.
- 32K reference is cross-campaign, cross-build and cross-workload.
- The independent verifier verdict is `RESTORE_FAILED` because of an observer false positive and has not been re-run.

## Correction (2026-12-06): throughput accounting (WILDFIRE II, append-only)
The text above is unchanged. Source: `results/campaign-h-ch-w1-r1/analysis/correction-1/` (`THROUGHPUT_CORRECTION.md`, `throughput-replay.json`, `SHA256SUMS`), produced by `tools/wildfire/wildfire2_replay.py` through `tools/wildfire/throughput_accounting.py`. The H raw manifest (`raw-manifest.sha256`, 589 files) still verifies.
- **Cause of the 2x in 5.4.** Each window aggregate divided the usage completion count (512 per request: 256 reasoning tokens that the server never streams plus 256 content events) by the interval from the first content event to the end of the request. The reasoning tokens were generated before that interval began. Nothing was counted twice; the numerator and denominator described different stages. The canonical figure divides the server's committed tokens (`[server] sN done tg=`) by the server decode interval `[t_end - tg/rate, t_end]`.
- **Corrected aggregates (uninstrumented off arm, median of overlapping bursts), tok/s, original in parentheses.** Non-speculative: 1 session 302.2 (605.1), 2 sessions 461.2 (979.6), 4 sessions 685.3 (1483.1). MTP2: 386.7 (745.5), 518.8 (1011.7), 764.7 (1624.9). Level 6, host-event cells: non-speculative 831.7 (1900.6), MTP2 894.1 (1890.0). The ratio original / corrected is 1.9 to 2.3 and differs per cell and level, so it is not a constant and the original ratios in 5.4 were not reliable: corrected scaling versus 1 session is non-speculative 1.53, 2.27, 2.75 (original 1.62, 2.45, 3.14) and MTP2 1.34, 1.98, 2.31 (original 1.36, 2.18, 2.54), dividing the level-6 host cells by the off-arm level-1 aggregate.
- **Independent server-side agreement.** The server's own `live | ... | total` lines read 299, 470 and 652 tok/s at 1, 2 and 4 sessions (non-speculative host cell; one sample each at 1 and 2 sessions, the larger of two at 4), and the scheduler events give 301, 488 and 744 committed rows per busy second (speculation off, one row is one token, gaps between iterations excluded). Corrected two-session MTP2 (518.8, off arm) matches the server's 521 tok/s total in the same cell. The original 979.6 and 1483.1 exceed what the scheduler executed.
- **Single-session figures are unchanged.** 312.7, 470.5, 474.7 and 427.0 tok/s are the server's per-request rates (medians). The client `decode_tok_s` of the same requests is 1.9 to 2.1 times higher (621.0, 946.8, 911.6, 858.8) for the same reason and was never the quoted figure.
- **Plateau check (5.4, 5.11).** Corrected R = agg(6)/agg(4) with matched host cells is 1.29 for non-speculative (831.7 / 642.6) and 1.30 for MTP2 (894.1 / 687.4), against 1.28 and 1.17 originally. Level 6 non-speculative has 1 of 3 bursts with overlap at least 0.80, so H-08 stays `inconclusive` and nothing here reclassifies it. Concurrency in Campaign H still scales; it does not plateau at the level Campaign G showed.
- Not changed: DFlash2 performance is not qualified, GRIDLOCK is not resolved, and the `RESTORE_FAILED` verdict is not an independent certification. See `docs/WILDFIRE2_CAMPAIGN_H_PRESERVED_FINDINGS.md`.
## Correction (2026-12-06): H-02 proposal accounting (WILDFIRE II, append-only)
The text above is unchanged. Source: `docs/WILDFIRE2_PROPOSAL_ACCOUNTING.md`, recomputed from the unmodified H-02 files with `tools/wildfire/dflash2_reconcile.py requests`.
- **Cause of the 14-token gap and the 1-token overlap (section 5.1 said "unknown").** The server served co-merge and co-wordfreq as two engine passes each. The thinking budget (240 tokens) ended the first pass; the server appended 16 wrap-up tokens to co-merge's prompt (delivered, prefilled, in no window) and the window that ended the pass logged 8 picks while keeping 6; co-wordfreq's pass ended with 7 of 8 kept and no injection, so its 8th pick was logged twice. Per request: delivered = logged committed - pass cut - end cut + injected. Totals: 1076 - 3 - 7 + 16 = 1082. The failure of the whole-run bound `0..28` was a property of that bound (it assumed one pass per request), not an excess of truncation and not a drafter defect.
- **Acceptance.** 849 accepted drafts include 10 that a pass or request end cut; counting kept drafts, acceptance is 839 / 940 = 89.3 % (90.3 % uncut).
- **Not changed:** H-02 is still incomplete until the per-request rerun (Plan C) passes; H-03 stays an arithmetic PROCEED within its scope; DFlash2 performance is not qualified; GRIDLOCK is not resolved; the `RESTORE_FAILED` verdict is untouched.
