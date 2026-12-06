# WILDFIRE II execution results

Status: executed 2026-12-06 under the owner's WILDFIRE II execution authorization (`.agents/tasks/foxfire-wildfire2-exec/authorization.md`). Four of five approved plans ran, one was skipped by the authorization's own condition. Production was restored and independently verified after every window. Offline analysis was CPU only. No GPU, host, deployment, flake or driver action, no push, no publish. No repo code was touched, so `run_checks.sh` was not run.

Detailed per-plan analysis is in `.agents/tasks/foxfire-wildfire2-exec/analysis-summary.md`. Derived outputs are under `results/wildfire2-<plan>-r1/analysis/`. Raw evidence (`results/wildfire2-<plan>-r1/raw/`) is gitignored and stays out of the commit; its identity is the manifest SHA-256 below.

## Approved artifact identities

| Item | Value |
|---|---|
| Repository integration head | `2993a8b` |
| Archive SHA-256 | `5741ad4cb39b94b5f2a374db275ca88fa8336028edca00bce18511b6d4a25610` |
| Installed tree digest | `77d948f085341eef7e54100a7d42ec6c14493eeefc026e76ec6a135574730eb1` |
| UPW2 engine SHA-256 | `910e21da34e47a53aff17fce8e937176b95bbb1cb430596bbae41c147fd7955b` |
| UPGL engine (B1 SASS reference) | `19c488ac...` (as in the Campaign H SASS study) |

## 1. Authorization and consumption records

All authorizations were single use, recorded on the host immediately before each window, and consumed by the executor. The host ledger is the authority for these records. The local ledger got CPU run entries (see "Ledger entries" below).

| Plan | Experiment id | Authorization id | Plan SHA-256 | Window ceiling s | Result |
|---|---|---|---|---:|---|
| A1 | wf2-a1-repro-c1-c2-v1 | `49c922dfe9a744ac9860bb594700e508` | `826a27b6a2b6bfd68abfc8645e9d103757b2e142843495f4d158a312049bb9a7` | 1,200 | evidence_complete |
| C | wf2-c-proposal-reconcile-v1 | `d9c8eaee66fc4296832611bfe4540c3d` | `db525aa7fbc5a1c50948858d67111b31158cc66387569391223d179d18877748` | 1,300 | experimental failure, no PROCEED |
| E-A | wf2-e1a-prefill-32k-v1 | `b04451838ef143f28461ee0dc63255ca` | `0e84ee5e2287f8f66631deb1cff777477e605e52d0cd4fba5078eeba6fc96db8` | 5,100 | experimental failure after the first cell |
| B1 | wf2-b1-gridlock-traces-h-config-v1 | `125e7aaabc294f9d809312168bc35684` | `02bf04e09949dde3c30d25e46328f1148b40568da2d2ed9b85c94227046e544b` | 3,400 | experimental failure, release check failed |
| D1-A | n/a | none recorded | `5aecaf17d2f557f6693b3e0a5cd0dd6ab3cc1149d9ca443e602a1520e51306c3` | 5,700 | SKIPPED |

- B0b profiler lifecycle check (CPU only, before any production stop): passed with the frozen recipe `profile --duration=3 --kill=none -- sleep 20.5` on nsys 2026.1.3.425. The `sleep` survived capture stop, nsys exited 0, and `.nsys-rep` and sqlite export were produced.
- D1-A: Plan C gave no PROCEED, so the conditional authorization was not met. No authorization was recorded, nothing was consumed, production was not stopped, and no window opened (`d1a-gate.md`).
- Held plans (A2, A3, B2, B3, D1-D3, D2-A, D2-D3, E-B, E-C, E2, and superseded F/G/H/Q) were not touched. D2's frozen identity was not consumed.
- Combined ceilings of the approved five: 16,700 s. No plan ran twice or was retried; no deadline was extended; windows were not combined.

## 2. Outage durations and restoration verdicts

| Plan | Outage s | Ceiling s | Margin s | Independent verdict (schema `foxfire-restoration-verdict/1`) | Verdict file SHA-256 |
|---|---:|---:|---:|---|---|
| A1 | 147 | 1,200 | 1,053 | VERIFIED, 13 of 13 checks pass | `c65f0931eff28d919fe4e9772dbd3444704aed7fd62884edcb8de3eeda9f83ea` |
| C | 115 | 1,300 | 1,185 | VERIFIED | `1cd7ae4b7ecbfeb62eddda4eaccd79112e07b0aa9222f58381cc5e00e043998f` |
| E-A | 90 | 5,100 | 5,010 | VERIFIED | `f730cf2bc8b1c23ee086831fd3e327398b0217a891ba382fe1a96bfc15c39c25` |
| B1 | 265 | 3,400 | 3,135 | VERIFIED | `47fa609efcb143c6a0e35539cf4d6c3f622544e4aa885d7d0cc26fcb70ab3728` |

Total outage 617 s against the 16,700 s combined ceiling. No RESTORE_FAILED, so the sequence was never stopped by a restoration failure. The B1 release check did fail (port 18190 busy, GPU app 3893379 left by the graph-cell server), but that happened inside the experiment, and the independent verifier then passed after Inkling was restored.

### Evidence hashes

Raw manifests (`shasum -a 256` of `results/wildfire2-<plan>-r1/MANIFEST.sha256`; every entry verified, 0 failures):

| Plan | Manifest SHA-256 | Entries OK |
|---|---|---:|
| A1 | `c2bb0eb953dda60a55ff4c1151f1fd8832899c1362e8e53677944ee0d0d6d93b` | 47/47 |
| C | `6a62cba36dec49ea487b00330eaeca0788727b8ab2ec50a24c6d77e7f1aa8dc3` | 101/101 |
| E-A | `4e7d1cf1d81d5f7458acba0ecf5cb96b7d425d2ab7b37658cd70355f272affa4` | 49/49 |
| B1 | `413fb44720fb361f462efd24228aa375bcd20ab09b45b544316efc98f7c22788` | 64/64 |

Host-frozen plan manifests (the verdicts' `manifest_sha256`), arm records and snapshots:

| Plan | Host-frozen plans manifest SHA-256 | Arm record SHA-256 | Snapshot SHA-256 |
|---|---|---|---|
| A1 | `2350921180b1437ab91ea4e74c69572ab8e9325b063ca169aada3826e6727e52` | `e393fac8d9eab34076d13c760316e373707805f731aa0521ae1e7e8b22461b0e` | `33d6ad4b359b345e09d6dafdac6875cf8248f167d6a2347a3f2a81138d067751` |
| C | `9f3e60ab7cbfc601340b32f4cd50ec09d5fed4228da04d4053edfa7df2b7f5a1` | `7e4774afaa309b19d9e4f42705768ef5f5b337f6f24d1a912f49e0bb45701797` | `58705088ca312abd515bd8e4ba1650b5820e15762429bea432f8bc647e7b0297` |
| E-A | `e79f5b07cebe59d1e2a3e1ba9674aa890f5ef0a757b6b4b79fca2ae41a017f33` | `cc0447ee0630b2214ba7b60ef619e9de894b9c0c8da46efd35d492b1270d9aaf` | `ec78703af7445f9aa63d7de1f664e06b8305e6d68a0acf7430463eaf2a10ff9f` |
| B1 | `cc55c5a5165f0b37fa6a1f75731219d5c35f393d68f005c4ec487a97a8bf4747` | `869a9e3d2cc4cc1315626c173c89b166713127f0576f95994f82522b2043b326` | `266b328f3c7a0a11f99bedb039632507c586cedd8463f4b6eb3c4a9352ae88ea` |

### Ledger heads

- Host ledger (execution authority), immutable copy captured before WILDFIRE II: `e8e88e0fc7ebe1d8b7ae6d110c6385cde5524457d553a39eb7078722eae42703` (identical in all four raw stage directories). The host ledger after the four windows was **not pulled** into the evidence set, so its post-execution head is not recorded here. The four authorizations and consumptions above come from the `wf2-*-authorize-w1.out` records and `state.json`, not from a post-run ledger read.
- Local ledger before this append: `e1896dcbb5de961be31d30a42c07a51355791998ba34d1c8a7b19c2781c3d577` (553,901 bytes, 118 entries, last changed in commit `ba19013`). The post-append head is in the final ledger entry's report and the commit message; a document cannot contain its own post-append hash.

## 3. A1 configuration findings

Cells (all fp16 KV, ctx 8192, spec 0, prefill 256, 6 slots, levels 1 and 2, 3 repeats): M3 = G workload on UP, M4 = G workload on UPGL, M2 = H workload on UP. R21 = tok/s at 2 sessions over 1 session (scales at 1.30 or more, collapses below 0.60). Validity gate: mean active decodes at least 0.95 x level. Whole-cell done-line matching (`a1_analyze.py`).

| Cell | 1 session tok/s | 2 sessions tok/s | R21 | Valid bursts at 2 | Verdict |
|---|---:|---:|---:|---|---|
| M3 G x UP | 296.3 | 461.6 | 1.56 | 2 of 3 | scales |
| M2 H x UP | 306.4 | 472.0 | 1.54 | 2 of 3 | scales |
| M4 G x UPGL | 298.0 | 455 to 466 | 1.53 | 0 of 3 (mean active 1.88 to 1.90) | not assignable by the gate; informational value agrees |

- R1 applies and M3 scales. With fp16 KV and 8192 context, the Campaign G workload on the same engine does not collapse. Engine identity and workload do not explain the G collapse (312 to 81-82 tok/s). The cause lies in KV precision, configured context, or their interaction.
- This fixed-configuration matrix holds KV and context constant, so it resolves neither. A3 (G x UP at nvfp4/8192 and fp16/16384, R4) separates them. R1 justifies it. It is not authorized and did not run.
- R2 does not apply. R3 (A2) is not triggered by a between-band cell, because none exists. Its second clause is an owner judgment. A2 is not needed to decide R1.
- Two sessions give 1.5x, not 2x, on every fp16/8K cell (about 230 tok/s per session). UP and UPGL are indistinguishable.
- Tooling defect found, not modified: `agent_load.burst_metrics` is called per burst with the cell's whole done-line list (`agent_load.py:353`), and `match_done` takes the first unused line with equal counts, so later bursts inherit the first burst's lines. Per-burst level-2 aggregates read 592 to 605 tok/s (R21 about 2.0) instead of the correct 455 to 501. Older G, H and F burst-level figures that used this path need rechecking. The G plateau is not affected (a wrong match would raise it, not lower it).
- Peak GPU memory 21,912 MiB, minimum free 10,695 MiB of 32,607 at 6 slots.

## 4. Plan C reconciliation and verdict

Verdict: **no PROCEED.** The frozen `wf2c-requests` step failed (v2 reconciliation); `wf2c-compare` never ran. The failure was not reinterpreted as a pass.

Met, by independent re-check with `c_analyze.py` and `dflash2_reconcile.py compare`:
- Engine UPW2 `910e21da...` in both cells; BF16 loader gate pass (81 BF16 tensors, 0 NVFP4, 0 Q8, `requested=bf16`, all dispatch BF16, 790,326,352 section bytes).
- Per-request token accounting closes: 105 + 430 + 309 = 844 delivered, equal on client, server and model sides. Kept 828 = emitted 828, plus 16 injected wrap-up tokens (request 1) = 844. Logged committed 836 = 828 kept + 8 cut picks.
- Window ids 0 to 190 contiguous, none duplicated; positions contiguous within every pass; the only discontinuity (+16 at request 1's pass boundary) equals the wrap-up tokens.
- All 191 windows have source `dflash2` (no prompt lookup); 3 and 5 direct-decode fallback windows in requests 1 and 2.
- Instrumentation off versus on: 191 windows each, 0 field differences, identical committed token ids, texts and usage; 3 of 3 tasks pass in both. This shows token identity for this one run only.
- Acceptance 645 of 719 offered (89.7%); kept-adjusted 637 of 719 (88.6%). The historical corrected 839 of 940 (89.3%) is unchanged; three requests do not replace it.
- Campaign H numerical replay (28/28 draft tokens, 47/47 stages within tolerance) is preserved. Plan C ran no numerical oracle step, so it adds nothing to that replay and does not extend it to other prompts or the 128K arm.

Why the gate failed: the engine logs each pass as two passes sharing one pass id (a prefill mini-pass with `batch=false` and a decode pass with `batch=true` and no `pass_begin`). That gives 5 `pass_begin`, 10 `pass_end`, two entry windows per pass, and a pass-ending window that is not last. The reconciler expects one of each and 181 `window_decision` records; the log has 186 (191 windows minus 5 prefill windows). All 11 failure reasons trace to these two causes. Request and window identities are correct; pass identity is not unique in the engine log.

Consequence: D1-A skipped. A reconciler fix and a pass-identity decision, then a re-freeze and a new Plan C window, are needed before PROCEED.

## 5. E-A prefill performance by chunk size

Only the 256-token control cell ran. Chunks 1024, 2048, 4096 and 8192 did not run. **No best chunk can be named and no configuration is promoted.**

Cell `wf2e-32k-c256-upgl` (UPGL, NVFP4 KV, ctx 32768, 1 slot, 3 requests of about 32.2K prompt tokens, done gate pass):

| Request | Server prefill s | Prefill tok/s | Client TTFT s | Decode tok/s (server) |
|---|---:|---:|---:|---:|
| debugging | 20.6 | 1,564 | 28.5 | 303.5 |
| novel_code | 9.4 | 3,430 | 10.3 | 300.8 |
| reasoning | 8.5 | 3,806 | 9.1 | 304.6 |

- The first request includes cold start. Requests 2 and 3 give the warm rate, equal to Campaign R's c256 figure. The 7.9 s client-over-server TTFT gap on request 1 is unattributed.
- Dispatch path: engine log says prefill MMQ (integer Tensor Core), below the native FP4 threshold (T >= 1,024). Other chunks' dispatch was not observed.
- Expert residency: all 10,240 experts resident, 1.15 GiB of experts in RAM, no displacement to observe. Displacement at larger chunks is untested.
- VRAM: peak 21,514 MiB, minimum free 11,093 MiB of 32,607; the 1,024 MiB free-memory gate holds (pass).
- Numerical agreement and quality: none collected.
- Decode after prefill: 300.8 to 304.6 tok/s (server basis). The client `decode_tok_s` (606) uses the old basis and should not be used.
- The plan stopped because the in-window VRAM step (`wf2e-32k-c256-upgl-vram`) failed. This is a plan defect: it reads `.../wf2-e-prefill-v1/...gpu.jsonl` while the run directory is `wf2-e1a-prefill-32k-v1` (`gen_wildfire2_e.py:35`), and its `--home` differs from the run HOME. Re-running `vram_measure.py check` offline on the real sampler file passes (`results/wildfire2-ea-r1/analysis/vram_check_c256_offline.json`).
- Recommendation: do not follow with E-B, E-C or E2. Re-freeze E-A with corrected paths and run all chunks first.

## 6. B1 runtime dispatch and critical-path findings

Executed: s0 level-1 control and graph-level trace (complete). The node-level cell failed. **The 1-to-2-session transition was not observed**; level-2 cells and both MTP2 cells never ran.

- Failure mechanism: at the end of the graph cell the lifecycle sent SIGINT. The engine child exited, but the server process stayed alive, restarted its engine and kept port 18190. The node cell found the port in use, and its 12 requests went to the stale graph-cell server. Those rates are not node-trace evidence. The node cell's `.nsys-rep` and sqlite were never produced. The release check then failed (port busy, GPU app 3893379). B0b passed earlier, but in-run cleanup did not end the server process.
- Graph level (10.0 s capture, 1,396 decode iterations, level 1): each iteration is one large graph (id 76, mean 3.28 ms) plus one small graph (id 19, mean 0.07 ms). The trace has 6 kernel rows (`region_copy_kernel`) and no kernel names. Kernel families are not visible.
- SASS correlation is not possible for decode. The static SASS study for the same UPGL binary (`results/campaign-h-ch-w1-r1/analysis/sass.md`) remains static evidence: IDP.4A in decode experts and head, IMMA in MMQ, HMMA in `decode_mma`/GDN/attention, OMMA only in `prefill::fp4`. Integer-dot, integer Tensor Core and native FP4 Tensor Core execution in decode, expert routing and occupancy, GDN and attention dispatch and output-head dispatch are **unobserved** in B1. `kpath` events say: solo path, zero-doorbell, PDL on (229 PDL launches), 40 layers in the graph, head not screened.
- Critical path at level 1: iteration median 3.24 ms (p95 3.80). Graph execution covers 99.5% of the iteration; `cudaStreamSynchronize` spans cover 92.5%, so host synchronization overlaps GPU execution and extends nothing. The inter-iteration gap is 15.6 us median (47 us p95), about 0.5%. The critical path is the GPU graph. The analyzer's `host_sync supported` label (0.93) is not critical-path extension. Whether anything extends the path at 2 sessions is unknown.
- Profiling-overhead gate: traced median 295.9 tok/s against control 307.6, +4.0% inter-token time, limit 10%, pass (computed from whole-cell done lines; `runtime_gates.py nsys` was inconclusive because it accepts only `decode|arrival` patterns and reads the mis-attributed burst rates).
- Instrumentation limit: control and graph cells ran with scheduler events on and there is no events-off s0 arm, so the H-01 qualification (tested MTP2 configuration) is not extended to non-speculative instrumentation.
- The trace is diagnostic only; its throughput is not a qualified measurement. nsys warned of possibly missing CUDA/CUPTI events, and Nsight 2026.1.3 with 13.3 libraries ran on a 13.5 driver.
- The parallel analyzer (`gridlock_trace.py analyze --workers 16`) is byte-identical to the serial run on the same input. No native FP4 decode kernel work was done.

## 7. D1-A BF16 DFlash2 performance

Not executed. Plan C produced no PROCEED. No DFlash2 versus direct versus MTP comparison exists from this run. Plan C's own diagnostic server rates (863.5 / 718.3 / 677.0 tok/s, three coding requests, task_eval boundary, no matched arm) are not qualified and, with acceptance alone, are not evidence of a speedup.

## 8. Single-agent and multi-agent token progression (tok/s)

| Setting | Figure | Source and status |
|---|---:|---|
| Single session, 8K, NVFP4 native decode (Campaign H) | 312.7 median | preserved |
| Single session fp16/8K s0 (A1, B1 control); E-A 32K NVFP4 decode after prefill | 296 to 307; 300.8 to 304.6 | this run, server basis |
| MTP2 at 8K NVFP4 / 8K FP16 / 128K NVFP4 (Campaign H) | 470.5 / 474.7 / 427 | preserved, not re-measured |
| DFlash2 BF16, 8K, 1 session (Plan C) | 863.5 / 718.3 / 677.0 | diagnostic only, not qualified |
| s0 fp16/8K, UP and UPGL, 1 / 2 sessions (A1) | 296 to 306 / 455 to 501 | new |
| s0 H (UPGL, events off), 1 / 2 / 4 sessions | 302 / 461 / 685 | preserved (6 sessions: 847, one of three bursts valid) |
| s0 G (UP, nvfp4/16384), 1 / 2 / 4 / 6 sessions | 312 / 81 / 82 / 82 | preserved; configuration-dependent (section 3) |

Nothing in this run measured 4 or 6 sessions.

## 9. Context and VRAM provisioning

`nvidia-smi` samples on a 32,607 MiB RTX 5090, 1,024 MiB free-VRAM reserve; baseline before load about 992 MiB.

| Configuration | Peak used MiB | Min free MiB | Note |
|---|---:|---:|---|
| fp16 KV, ctx 8192, 6 slots, s0 (A1, B1) | 21,912 to 21,918 | 10,689 to 10,695 | |
| DFlash2 BF16 + fp16 KV, ctx 8192, 1 slot (C) | 22,798 | 9,809 | drafter adds about 0.9 GiB |
| NVFP4 KV, ctx 32768, 1 slot, chunk 256 (E-A) | 21,514 | 11,093 | engine-reported free 10,959 |
| 128K MTP2 (Campaign H, preserved) | n/a | 9,828 | diagnostic minimum, not re-measured |

Weights: 18.9 GiB on GPU, 0.5 GiB in RAM, every expert resident. Scratch and the 319-slot expert cache for chunks of 1,024 or more are unmeasured, so 32K provisioning at larger chunks is not established. No provisioning change is recommended from this evidence.

## 10. Ranked next experiments

None is authorized. Each needs a new owner authorization.

1. **A3** (G x UP at nvfp4/8192 and fp16/16384, levels 1 and 2). Justified by R1. About 150 s of GPU time. Separates KV precision from context for a roughly 4x multi-session throughput loss.
2. **E-A re-run, corrected and re-frozen** (fix the `wf2-e-prefill-v1` path and the vram `--home`; all five chunks with agreement and latency cells). Needed before chunk size, native FP4 dispatch, displacement, quality and E-B/E-C/E2 can be decided.
3. **B1 re-run with the lifecycle fixed** (end the server process group, confirm the port is free before the next cell, add an s0 events-off arm). Must reach level 2 and the node cell to answer the 1-to-2 transition and kernel-family and SASS questions. Fix and test the lifecycle on CPU first.
4. **Plan C re-run after a reconciler and pass-identity fix** (expect 186 decisions, one prefill mini-pass per pass). D1-A can only follow a PROCEED.
5. **CPU-only tooling fix** for `agent_load.burst_metrics` per-burst matching, with a regression fixture, then recheck older burst-level G, H and F figures. Needs tests and `run_checks.sh`.
6. A2 only if A3 leaves the configuration open. E-B, E-C, E2, B2, B3, D1 to D3 and D2 stay held.

## Ledger entries

Run entries were appended (append-only) to `docs/QUANTIZATION_EXECUTION_LEDGER.md` for A1, C, E-A, B1 and the D1-A skip, each carrying this document's SHA-256. They are CPU records, like the Campaign H write-up entry; the host ledger remains the authority for the authorizations and consumptions.
