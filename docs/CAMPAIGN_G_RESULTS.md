# Campaign G window 1 results (run `cg-w1-r1`)

Scope: analysis of the raw evidence with the GRIDLOCK tools in `tools/wildfire` (`gridlock_trace.py`, `gridlock_report.py`) and the evidence files written by the plans themselves. No fixes, plan, engine, pack or kernel changes. Nothing pushed.

Evidence root: `results/campaign-g-cg-w1-r1/raw/cg-w1-r1/` (git-ignored by `results/*/raw/`; 5.6 GB incl. the run's `home`/`tmp`).
Evidence was already local, copied from esnixi by the previous step. All 263 files in `results/campaign-g-cg-w1-r1/SHA256SUMS` were re-verified against disk: 263 OK, 0 FAIL (`analysis/verify-sums.out`, sha256 `fadb6ef77da5fa0625d4e3a0ec00a5fa5453a7549a72a0de7887a74a4aa1064a`).
`campaign-result.json` sha256 `c8812d148581165c60dd1e27f3d620a19df3f5593d968b6617b1e84fab9d9c8a`. `acceptance_evaluated` is false and `fatal` is null.
All commands and exit codes: `analysis/commands.log`.

## 1. Plan outcomes

| Plan | Controller | Valid evidence? |
|---|---|---|
| G-01 | fail (rc 1) | no: 1 natural dflash2 window, 3 required |
| GL-A-s0, GL-A-mtp | evidence_complete | yes (client + server done-line gate pass) |
| G-02 | fail (rc 1) | no: engine never started |
| GL-R | evidence_complete | yes |
| GL-B-s0, GL-B-mtp | evidence_complete | yes |
| GL-C-s0, GL-C-mtp | evidence_complete | yes (done-line gate pass, 64/99/108 of same) |
| GL-T | evidence_complete | trace valid for analysis, overhead caveat (section 4) |
| GL-M8K, GL-M128K | fail (rc 1) | server done lines present; gate failed on a parser mismatch (section 6). Only the s0 command ran. |
| F-03/F-04 | not run | held |

`evidence_complete` is not acceptance. Acceptance was not evaluated.

## 2. Concurrency scaling (GL-A decode, GL-B arrival), `gridlock_report.py`

Efficiency is against level 1 of the same pattern in the same cell (never another arm). "wall" is tokens over burst wall time; "active" is tokens over the union of first-token-to-end intervals.
Caveat: level 1 burst 0 includes a cold first request (first stamp at 9.5 s; the second level-1 request streams 512 tokens in 1.8 s, about 283 tok/s). The level-1 wall baseline (about 84 tok/s) is therefore depressed, so "eff (wall)" is flattering at L2 and above and is not a clean scaling number. Use the per-session retention and the decode-active columns for scaling.

GL-A decode, output tok/s wall / decode-active (eff wall / eff active / per-session retention):

| L | s0 | mtp2 | mtp4 |
|---|---|---|---|
| 1 | 84.5 / 624.0 | 92.3 / 726.7 | 95.9 / 690.9 |
| 2 | 81.2 / 161.7 (0.48 / 0.13 / 1.00) | 126.9 / 238.1 (0.69 / 0.16 / 0.98) | 128.6 / 241.6 (0.67 / 0.18 / 0.97) |
| 4 | 81.7 / 160.5 (0.24 / 0.06 / 0.56) | 124.4 / 228.6 (0.34 / 0.08 / 0.56) | 125.3 / 230.6 (0.33 / 0.08 / 0.56) |
| 6 | 81.8 / 161.6 (0.16 / 0.04 / 0.13) | 124.1 / 225.4 (0.22 / 0.05 / 0.16) | 125.6 / 228.3 (0.22 / 0.06 / 0.17) |

Observation: aggregate output is flat from L2 to L6 in every arm (s0 about 81 wall / 161 active; mtp about 124 to 128 wall / 225 to 242 active). Adding sessions adds no throughput. This is a throughput observation only.

GL-B arrival, output tok/s wall / decode-active (eff wall):

| L | s0 | mtp2 | mtp4 |
|---|---|---|---|
| 1 | 44.3 / 816 | 47.3 / 1332 | 46.7 / 1289 |
| 2 | 97.3 / 268 (1.10) | 152.0 / 510 (1.61) | 157.3 / 548 (1.68) |
| 4 | 77.8 / 180 (0.44) | 128.2 / 367 (0.68) | 135.9 / 395 (0.73) |
| 6 | 68.0 / 156 (0.26) | 105.7 / 289 (0.37) | 111.1 / 304 (0.40) |

Efficiencies above 1 at L2 reflect the cold or prefill-dominated level-1 baseline, not super-linear scaling. TTFT at L6 over L1: GL-A 3.6x (s0), 2.4 to 2.5x (mtp); GL-B 3.0x (s0), 2.3x (mtp).

GL-C sustained prompt-heavy traffic, 6 agents (240 s measure, 30 s warmup, 30 s drain; done gate pass):

| arm | output tok/s wall | per decode-active | validated tasks (graded) | inter-token p50 / p95 ms | TTFT p50 s | fairness (Jain) |
|---|---|---|---|---|---|---|
| s0 | 68.6 | 72.9 | 37 | 72.6 / 77.8 | 10.8 | 0.999 |
| mtp2 | 109.3 | 114.1 | 61 | 0.08 / 81.5 | 5.9 | 0.999 |
| mtp4 | 114.3 | 121.1 | 68 | 0.06 / 87.2 | 6.0 | 1.000 |

s0 inter-token p50 of 72.6 ms with 6 agents corresponds to about 82 tok/s aggregate, matching the GL-A flat plateau. Speculative inter-token p50 near 0.06 ms reflects several tokens delivered together, so it is not a per-token latency. Speculative decode ran with verify width wider than 1 in 92 percent of windows (width histogram in `gl-c-mtp*-up/report.json`). That fraction does not by itself show cross-sequence packing.
GL-C "combined_tok_s" in the report counts input plus output tokens. Offered versus completed rate, and unfinished requests, are in each `report.json`; requests were counted from one cohort across warmup, measurement and drain. Reasoning versus visible tokens were not separated in these reports.

## 3. Packed versus serialized, idle, host sync, graph, prefill (GL-T traces, level 6 only)

Analyzer: `gridlock_trace.py analyze --active 6`. No scheduler event log exists in the engine, so "iterations" are GPU busy periods split at 200 us idle, not real scheduler iterations. Packed/serialized was only observed at L6; L1 to L4 are `unobserved`.

| Figure (L6) | s0 | mtp2 |
|---|---|---|
| iterations | 5123 | 1707 |
| path (analyzer) | packed cross-sequence (`batched`) | packed cross-sequence (`batched`) |
| median target invocations per iteration | 0.0 | 0.025 |
| GPU idle within iterations (`other`) | 0.017 | 0.012 |
| host sync share | 0.295 (supported, threshold 0.2) | 0.720 (supported, threshold 0.2) |
| CUDA graph eligibility (kernels from a graph) | 1.00 | 1.00 |
| prefill blocking decode | 0.191 (not supported, threshold 0.25) | 0.080 (not supported) |
| sequential per-session | 0.0 (not supported) | 0.004 (not supported) |
| PCIe traffic | 0.054 | 0.023 |
| GDN state copies | 0.0 | 0.0002 |
| expert scheduling, verification geometry | unknown (needs patch-0007 counters / event log) | unknown |

Only `host_sync` is supported by the trace in both arms. Scheduler idle, graph eligibility, prefill interference, PCIe and state-copy candidates are all below their pre-set thresholds.
Limits: the `batched` label comes from invocations per active sequence being far below 0.8. Median invocations per iteration is about 0, so most "iterations" contain no router launch and the classification is weak positive evidence at best. The trace was taken under Nsight Systems and runs about 3x slower than the untraced arms (L6 aggregate decode 54 and 104 tok/s active versus 161 and 225), and both servers were killed after the stop grace (`returncode -9`, 60 s). The Nsight overhead limit of the directive was not shown to be met by this evidence. GL-T has no L1 to L4 traces.

## 4. DFlash2 diagnostic, NumPy replay

Verdict: **HOLD**. No NumPy replay exists because neither gate produced a valid first-draft capture.

- G-01 (`g01-bf16-updf-repr/repr.json`, sha256 `2c6854f31379ef69d54b944198de780b937bfdf722198b813638834c17fafc5e`): bf16 loader verified (81 bf16 tensors, nvfp4 0, q8 0, dispatch big/small/selector bf16, engine sha256 matches expected `1aa0d213d6e15c1901b73439494f069c26e66f3939c513f4fd08a52c0a6c4aa5`). Proposal log: 1 window, proposed 0, verified 0. 3 windows required. Verdict `mismatch`.
- G-02 (`g02-dump-short-updf-repr/repr.json`, sha256 `b233c253a9311db39f24464b04c22b1f6fb1ca98f8d076234ddc1d98f937adb0`): the server never served the request. `server.stdout` shows the engine failing to start (retry 2 of 3, then `error: verify: needs the profile-filled VRAM expert tier ... with --expert-cache auto, no VRAM was left for it`). No done line, no dispatch line, no all-experts-resident line, 0 windows, empty `dump/`. The log had 3 `weights requested=` lines (retries, one shared engine log). Verdict `mismatch`.
- Observed cause for G-02: the VRAM expert tier needed by the verify mode did not fit under `--expert-cache auto` with this configuration. That is the server's own message; the amount of VRAM short is in the engine log. G-01 also ran a dflash2 path with 0 proposals, cause not established.
- Proceed requires at least 3 natural windows with proposal and verifier consumption, a first-draft dispatch line and expert residency. None met.

## 5. Corrected 8K and 128K MTP results

No MTP result exists. Both plans stopped after their first command (the s0 arm, `spec=0`) failed the done-line gate, as the safe-stop rule requires, so the `mtp` commands never ran. Allocated context was verified from the server banner: 8K `ctx=8192 kv=fp16`, 128K `ctx=131072 kv=nvfp4, slots 1 x 131072`.

Reason for the gate failure, reproducible offline: `spec_counters.parse_done_lines` returned 0 lines for both `bench.server.stdout` files (it parses the batch-mode `DONE ...` format, while the server prints `[server] sN done ...`). The server lines are present: 7 of 7 (8K) and 3 of 3 (128K), with `tg` equal to the client `completion_tokens` for every request. So the failure is a gate parser defect, not missing server accounting. Not fixed here (out of scope). Treat the figures below as server-corroborated by eye but unvalidated by the gate.

Server-reported s0 figures (client `decode_tok_s` of about 582 is roughly twice the server rate because the client counts content events; use the server numbers):

| context | prompt tokens | prefill t/s | ttft s | decode t/s (server) |
|---|---|---|---|---|
| 8K (7 requests) | 7661 to 7668 | 3021 to 4154 | 1.9 to 2.5 | 284.7 to 297.3 |
| 128K (3 requests) | 130528 to 130546 | 3361 to 3406 | 38.3 to 38.9 | 287.8 to 294.8 |

Decode at 128K is within about 1 percent of 8K for s0. Files: `gl-m8k-s0-up/bench.json` sha256 `5186306577adf4dd34ec3ba8024cd734efaa200b0e754afeb41e62be7562a513`, `gl-m128k-s0-up/bench.json` sha256 `d64dc5630b104ee6bba356bd6146020f27a4a20353f0818724e68926b8621446`.

## 6. Retrieval qualification (GL-R)

v2 retrieval tasks (true encoded sizes), cell `report.json` grade: **4/4 pass for both s0 and mtp2**. Prompts 8113, 8115, 32679, 32684 tokens at depths 0.25 and 0.75; server done lines match completion tokens (39, 47, 39, 39) in both arms. mtp2 draft acceptance 75 to 78 percent, decode 431 to 512 t/s versus 310 to 318 t/s for s0. The first s0 request includes a cold start (prefill 617 t/s). Server stop clean (rc 0). Sample is 4 tasks, so this qualifies retrieval at those sizes only. `glr-tasks-s0-up/report.json` sha256 `0609429d3fab75a6ab6513a8ff929dfb4b17941fbcfc7e8d07c56732099efae7`, `glr-tasks-mtp2-up/report.json` sha256 `6d413df798e4bfa8763e5f1cb8ca6552e210e68fdee57cb3ff263a640556feca`.
(An earlier grading attempt with `task_eval.py grade` used the v1 task list against v2 outputs and gave 0/14 "missing output". It was discarded and is not evidence.)

## 7. Bottleneck finding

Supported by evidence: at L6 the traces show host synchronization as the only candidate above its threshold (29.5 percent s0, 72.0 percent mtp2), with CUDA graph use at 100 percent, GPU idle under 2 percent, prefill interference 8 to 19 percent, and no sequential per-session signature. Untraced runs show aggregate throughput flat from L2 to L6 in all arms.
Not shown: that host sync is the cause of the plateau. Expert scheduling and verification geometry are unknown (counters absent), only L6 was traced, the trace ran under heavy Nsight overhead, and "iterations" are inferred. Confidence that host-side sync is the leading bottleneck candidate: moderate to low. Confidence that graph loss, prefill blocking, PCIe and idle GPU are not the main cause at L6: moderate.

## 8. Hashes of analysis artifacts

`results/campaign-g-cg-w1-r1/analysis/ANALYSIS_SHA256SUMS` lists every analysis output. Key raw inputs:

- `gl-trace-s0-up.sqlite` `f3018d484626a1929c5b375b1d158af135b092be7ffd30f3e51666b64faca1a2`
- `gl-trace-mtp2-up.sqlite` `fbef8193dcf55eaec57cb3afa47f917fd0888e573f47c2e304c7bb88b4ec6f35`
- `gl-trace-s0-up.nsys-rep` `09c9e354f60abb404365ac86e5b0532215a14315a550493b3d4d98ce4819f107`
- `gl-trace-mtp2-up.nsys-rep` `0665c5c2b1f8eedc8d440fc7f572378cf6b3689d232b141096cbd2fde7555b6b`
- `trace-s0.json` `9f47f68a3017b0db429c21cdb3e5e8b789208995eba905fe8da256586323c6c0`
- `trace-mtp2.json` `415a085dc3d736b6f512013805220f1b32bfeaa13c374ce5cff9fe4a7c76f8f6`
- `gl-c-s0-up/report.json` `632f5dc3a5c9496feaa1e9bb32995527f9ad132fa7c152a29d25ce9940686fe9`
- `gl-c-mtp2-up/report.json` `8527e760660ccf601c6c33f41211ccca8c2946c2c219c0497af37672cd3db323`
- `gl-c-mtp4-up/report.json` `bcdc114a3399976e47e0e66675246a4d0e57553d8d0f05d0ffd017424b3d0720`

## 9. Restoration verification

The restoration verifier exited 3 (evidence refused): it was not started before the window and no pre-window snapshot or `LAUNCHED` line existed. Restoration is **not certified** by the helper. The watcher restored `inkling2-rtx.service` at 18:24:13 (identity `d1d79869788401f4`, `/v1/models` answering, one service-owned GPU process). That is the previous step's report, not independently rerun here.

## 10. Recommended next experiments

1. G-02 rerun with a configuration that leaves VRAM for the expert tier (or an explicit expert cache size), then G-01 with at least 3 natural windows. These decide DFlash2 proceed/hold.
2. Fix the done-line parser mismatch for server-mode `[server] sN done` lines, then rerun GL-M8K and GL-M128K including the mtp arm.
3. Re-trace with L1, L2 and L4 and a scheduler event log (patch-0007 counters) under a lower-overhead Nsight setting, to separate packed from serialized at the levels where the plateau starts, and to measure expert scheduling and verification geometry.
4. Run the next verifier window with the verifier started first and a launch log, so restoration can be certified.
Superseded in part: see correction 1 (`docs/CAMPAIGN_G_ANALYSIS_CORRECTION_1.md`).

## Correction (2026-12-06): throughput accounting (WILDFIRE II, append-only)
The text above is unchanged. Source: `results/campaign-g-cg-w1-r1/analysis/correction-2/` (the canonical replay; correction 1 is the done-line reprocess and is untouched).
- The "decode-active" figures (GL-A about 161 tok/s with speculation off, 225 to 242 with MTP) are about twice the committed rate for the same reason as Campaign H: reasoning tokens in the numerator, an interval from the first content event in the denominator. Canonical GL-A aggregates over the saturation window, in tok/s: speculation off 312.3, 81.4, 82.0, 82.1 at 1, 2, 4, 6 sessions; MTP2 383.4, 127.5, 125.8, 125.7; MTP4 365.8, 129.5, 127.0, 127.5. Per-request server rates at 2 sessions are 40.5 (off) and 62.8 (MTP2), consistent with the aggregate.
- The flat plateau from 2 to 6 sessions is **not** an accounting artifact: the wall-clock figures (81, 124 to 128) were already correct, and the canonical decode figures now agree with them. Level 1 is also inflated in the original (624.0 against a 312.3 server rate).
- GL-C sustained cells: canonical 68.2 (off), 107.5 (MTP2), 112.2 (MTP4) tok/s over the measure window against 68.6, 109.3, 114.3 originally. Long windows were barely affected.
- GL-B arrival bursts have no saturation window with overlap at least 0.80 at 2 to 6 sessions; the canonical value over the shorter decode intervals is reported but is not a saturation figure.
- The 8K and 128K context cells recover server rates 292.6 and 287.9 tok/s (median) from `bench.server.stdout`; the client rate is 1.99 times that.
