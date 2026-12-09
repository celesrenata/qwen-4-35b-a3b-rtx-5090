# OVERDRIVE Campaign O: owner authorization request, host-frozen (NOT AUTHORIZED, NOT RECORDED)
> **SUPERSEDED OPERATIONS (2026-12-09): this document implements production protection (windows, deadman, restoration, authorization or manual markers) that the owner removed on 2026-12-09. It is kept as historical evidence of how earlier results were produced. Do not treat it as a requirement and do not reuse it; see docs/OPERATING_POLICY.md and docs/SUPERSEDED_OPERATIONS.md.**
**Staged 2026-12-04 17:45 PST on esnixi.** This is the single request for Campaign O. It replaces the pre-freeze draft `docs/OVERDRIVE_CAMPAIGN_O_REQUEST.md`, whose hashes were CPU-side precomputed values for drift checking only. The hashes below are the authorizable ones.

The repository archive was made from commit `bdb6827`, the commit before the one that adds this document. This document is not part of the staged tree, and adding it does not change the archive.

## What is asked
One maintenance window on esnixi, **absolute maximum outage 2,700 s** (deadline fixed at T0). The window stops `inkling2-rtx.service` once and runs the seven plans below in order under the unchanged Campaign R controller. The controller admits a plan only if its full budget still fits before the 210 s restoration reserve. Production is restored and verified on any end. Please decide:
1. **Approve the identities in this document.** Approval covers recording the seven single-use authorizations with `co-authorize.sh` and running the window once with `co-window.sh`.
2. **Approve the root unit.** `co-window.sh` sets `FL_USER=root` (the sandbox stays on). Nsight Compute needs it because the host has `RmProfilingAdminOnly=1`. No profiling permission, driver or NixOS setting changes. The staged `co-window.sh` always sets it. If you decline, do not run the staged scripts. We will restage a window script without `FL_USER=root`, and in that window O-03 and O-04 would stop at their probe step.
3. **Precondition:** close Discord or any other desktop application using the RTX 5090. With a foreign GPU process present the controller refuses to start (`gpu_not_exclusive`), nothing runs and no authorization is consumed.

## Plans, in the order they run
| # | Plan | Class | Worst case | Admission | Expected | Host plan_sha256 |
|---|---|---|---:|---:|---:|---|
| 1 | `o-01-cuda133-vs-135-abba` | core | 690 s | 857 s | 155 s | `4ac2b2a704766df7cb4dac52386dc9e2f9165daf3fd0193bc6fae56f4cde9861` |
| 2 | `o-02-spectre-controls` | core | 430 s | 598 s | 117 s | `28613a937fdc768d567809cf48261e97f650956e4b46cf44fcb0e9993f8b34b8` |
| 3 | `o-03-ncu-hc8` | core | 350 s | 517 s | 85 s | `39b8fe0132f3fe0af4920ffabcf8690a9819a472b80919899ed1b1f60e353284` |
| 4 | `o-04-ncu-decode-kernels` | core | 280 s | 447 s | 69 s | `7c742b95ae352f6ea8ed2be08e733e7d2b97e06398458b81acd993fd538b6cf1` |
| 5 | `o-05-kv-alloc-and-dispatch` | deferrable | 700 s | 867 s | 184 s | `4d75bb56a953a36dde3f9b5b88e96362700f0a78059336914b85551a1ccfd3c6` |
| 6 | `o-07-candidate-smoke` | deferrable | 840 s | 1,007 s | 211 s | `15956b03a394feae976bfd01eb2870009098e4dc9e4123f58bea0c64911579dd` |
| 7 | `o-08-prefill-qualification` | deferrable | 460 s | 627 s | 95 s | `d2149296ab85cd51f5b80ab85893c1253a22b6b9d4bed5b783ac9d7af85d9083` |

At their full worst case, the core plans O-01 to O-04 need 2,659 s of the 2,700 s cap (41 s slack). A deferrable plan starts only if its full admission budget still fits. An unstarted plan's authorization stays unconsumed. Expected total is about 930 s. Step timing comes from the Campaign R recalibration: worst case 45 s + prompt/1,000 tok/s + new/50 tok/s, with nsys at 3x + 30 s. The Nsight Compute cost (+3 s per profiled launch + 20 s) has never been measured and is set conservatively. O-03 and O-04 will measure it.

## What each cell does
Engines: A = control CUDA 13.3, B = CUDA 13.5, GW = ghostwire candidate, UP = upstream assimilation candidate. Each plan starts with a `version_*` step for every engine it uses.
* **O-01 CUDA 13.3 vs 13.5 ABBA.** `dec8K_A1, B1, B2, A2`: 8K coding prompt, chunk 256, `--spec 2`, greedy, 128 new tokens. `pf32K_A1, B1, B2, A2`: 32K coding prompt at chunk 4096 (native FP4 prefill), 64 new tokens, which also gives the 32K decode rate. Pack, prompt IDs, KV format (fp16), flags, context and boundaries are identical, with a fresh process per arm. Clocks, power, temperature and RSS are recorded. This is a whole-toolchain A/B: nvcc, cuBLAS, CCCL, nvrtc and cudart all differ.
* **O-02 speculation controls (engine A).** `sp-g-default`: generate mode with MTP and prompt lookup (the Campaign R configuration, width cap 4). `sp-g-lookup-off`: MTP only (`--suffix-draft 0`). `sp-s-off`: server `--spec 0`, the true no-speculation reference (drafter not loaded). `sp-s-on`: the same server with `--spec 2` and `--draft-log`. All use the 8K coding prompt with 256 fixed new tokens.
> **Correction, 2026-12-04 (OVERDRIVE phase 2 FEAT-002).** The sentence above says every O-02 cell used the 8K coding prompt with 256 fixed new tokens. That holds for the two generate-mode cells (`sp-g-default`, `sp-g-lookup-off`) only. The two server cells (`sp-s-off`, `sp-s-on`) ran `tools/firstlight/serve_probe_v2.py` with `results/firstlight/prompts.json`, `--max-tokens 64`, a 33-token prompt, 54 generated tokens per request and `end=stop` (EOS). The original text is kept unchanged. The harness `tools/wildfire/server_regress.py` now asserts the workload identity (prompt tokens, requested and generated tokens, end reason, speculation configuration, effective verification width) and marks a mismatch `invalid_workload`.
* **O-03 Nsight Compute on hc8 (engine A, root).** `ncu_probe` profiles one launch with one metric, so a permission failure costs one short step. `ncu_hc8` profiles 24 launches (8 reads) of `hc8_down`, `hc8_up` and `hc8_norm` after the first 300 matching launches, with kernel replay, `--clock-control none` and `--cache-control all`. Inputs are 8K coding, `--spec 2`, 64 new tokens.
* **O-04 Nsight Compute on the other decode kernels (engine A, root).** Profiles 30 launches after the first 200 matching launches, with the same options as O-03, covering routed experts (`native_gu_multi`, `native_down_multi`), GDN projections (`dense_tc_tile`) and commit (`gdn_commit_layers_dyn`), and the output head (`native_small_q80`). Kernels that fall outside the launch window are reported as `not_collected`.
* **O-05 NVFP4 allocation and dispatch.** `kv_nvfp4_8192`, `kv_nvfp4_32768` and `kv_fp16_32768` (the reference) record allocation points. `nsys_dec8K_A` and `nsys_dec8K_B` trace runtime kernel dispatch for the O-01 pair (8K decode, 64 new tokens).
* **O-07 candidate smoke.** Each candidate is compared against a same-window control, and nothing is combined with CUDA 13.5. Token-equality correctness cells run first: `corr_ctrl_8K_c256` vs `corr_up_8K_c256`, and `corr_ctrl_8K_c1024` vs `corr_gw_8K_c1024`. The dispatch traces follow: `nsys_up_dec8K` (fused a3b hyper-connection read) and `nsys_gw_pf16K_c1024` (checks that the prefill D2H copy is gone).
* **O-08 prefill qualification.** Held-out reasoning and tool_call prompts at 8K, chunks 256, 1024 and 4096 (chunk 256 is the reference). The last step, `kv_nvfp4_65536`, is the 64K allocation point. It runs last because an allocation failure ends the window by design.
* **Not scheduled:** O-06 (the FP4 expert benchmark is not built), DFlash2 (needs a new pack artifact), upstream concurrency cells (no serve harness), and the 64K O-01 prefill (no 64K prompt).

## Identities (both stage scripts refuse unless all match)
| | |
|---|---|
| Host manifest | `/var/lib/foxfire/stage/co-host-frozen-plans.json`, SHA-256 `3457c1e91db3d98bd9b32d99136faf25b22a6a89aa19254e54febd29abfd4552` (`campaign.py freeze` as vllm on esnixi) |
| Repository archive | `git archive` of `bdb682780cb129006e98c02037a95a827e3a298e`, SHA-256 `5c2bb3c2c2dd0c0b17ef77d38dcc2c9dcc5f3c682c10f34617771140b6873680`, extracted to `/var/lib/foxfire/repo` (Campaign R tree kept at `repo.prev-ebc4368f4281-20261204T174501`, ledger carried forward under the append-only check) |
| Tree digest | `76fca1fef80c7a823adbbf17c5717d422a794690b3f9e89a63d23778b2a7403e` |
| Controller / wrapper | `campaign.py` `d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5`, `qwen4-campaign.sh` `df6313e7f012c224ab421518cdb28b528bdefd38a64ab8d5e1f073a2a89cb791` (unchanged from Campaign R) |
| Stage scripts | `co-authorize.sh` `f7555dfa38663a3ec093f55ab7c4d4308c8be97aae7b8cc3395dffdeec5cc59a`, `co-window.sh` `bf841607e4a72804b0dab818d37781394e2d6515a8e915b62b433d9ec3eca528` (root:root 0500 in `/var/lib/foxfire/stage`) |
| Engine A, CUDA 13.3 | `/nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2`, bin `2a4a5a79920ab250...` |
| Engine B, CUDA 13.5 | `/nix/store/5c5m225dhrflyzigmwx4l4if8kmm7m33-basalt-qwen4-0.6.2`, bin `86a4db349a6b9a65...` |
| Engine GW | `/nix/store/z25giglsyc3ylz4v1rdc5f7akk3p6hmk-basalt-qwen4-ghostwire-candidate-0.6.2`, bin `717facadc6a7767c...` |
| Engine UP | `/nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2`, bin `91d60ed11deef05c...` |
| Nsight Compute | `/nix/store/z84w409g6h741fy2d0r7jsp1fnnkw4zn-cuda13.3-nsight_compute-2026.2.1.5` |
| Pack | R0-Basalt, SHA-256 `6dd4272abd94d718be6436c9ebd5400fd3cc23f45afe9d4b64b940a0303f45aa` (unchanged; hashed again by every freeze) |
| Host | esnixi, driver 620.85.02, RTX 5090; run root `/var/lib/foxfire/runs/co-w1-r1` (not yet created) |

`validate` as vllm (exit code 1) lists exactly seven failures, one per plan, all `no unconsumed authorization for this experiment`. It reports no other problem.

## Commands (root on esnixi; the owner runs them, an agent never does)
```
sudo /var/lib/foxfire/stage/co-authorize.sh "<owner name>" "OVERDRIVE Campaign O"   # 7 ledger entries, one per plan; touches only the ledger
sudo /var/lib/foxfire/stage/co-window.sh                                            # one window, 2,700 s absolute deadline
```
Manual stop at any time: `sudo /nix/store/wgjhrs59vrmba78mp0xd56j7m64qq2v2-qwen4-window/bin/qwen4-window close --reason manual`.

## Not authorized by this request
This request does not authorize GPU use outside these seven plans or a second run of any plan. It does not authorize changes to Inkling, its unit, files or routing, the driver, NixOS, OmniRoute, profiling permissions or page-cache state. It does not authorize promoting any candidate (CUDA 13.5, ghostwire, upstream, chunk size) into production. A person evaluates acceptance from the evidence.
