# POSTINT candidates: December 8 upstream acquisition delta

Status: prepared. Nothing ran on a GPU, nothing was pushed, no engine was started. CUDA 13.5 only. HAWKEYE3 is unchanged (FP32 indexer default, FP8 opt-in, original selection budget). No TENSORFIRE W4A4 decode work is reopened.

Sources: `.agents/tasks/foxfire-postint/{upstream-shas,unity-findings,build-identities,audit-and-plan}.md`. Branch `postint` (from phoenix `2da74709225899970f46a618cd8a55a0e0c7f016`).

## 1. Upstream SHAs

Resolved in the private basalt clone after `git fetch origin` (branches and `+refs/pull/*/head`). Upstream `origin/main` at fetch: `91d766263614205897448a91aa461af590e1f13b` (2026-12-08T22:56:14Z). Integrated base: `a8c99e072946458da9744423202cb2d3795cefa9`.

| # | Kind | Full SHA | State | Applicability |
|---|---|---|---|---|
| 1963 | issue | none (issues have no head); referenced commit `edd6adeff8e87df5a6d953cead0c13a848b11cf1` is the contributor's Basalt baseline | OPEN | No decode/verify kernel is eligible. One prefill kernel is (PI-UNITY). |
| 1850 | PR, draft | `1ec35ea04d355584a8dbe68ade115af47f7dc44c` (commits `aba97dbddbd8cb7b4b33ff7c2147cdc028aa47e0`, `1ec35ea04d355584a8dbe68ade115af47f7dc44c`) | OPEN | Solo DFlash2 draft graph. Merge-base with main is old (`116020ea53ebb64cff889d139fb8fd25182e1b08`) and conflicts textually with main. Applied as a 3-way cherry-pick over series.integrated (PI-DF2 solo). |
| 1843 | PR | `3702009d8e909fc468d46558b13ee0c1ebfbf5ba` | OPEN | Batched DFlash2 draft graph. Hand port (PI-DF2 batched). |
| 1961 | PR | `736b1f979e581fea263165e8eba4198b964876bf` | OPEN | Screened INT8 MTP draft head (PI-I8HEAD). |
| 1980 | issue | none; references `edd6adeff8e87df5a6d953cead0c13a848b11cf1` | OPEN | Audit and measurement design only, no patch (section 6). |
| 1981 | PR | `814db9adf4261869bd485170719bcc98d26a50ee` | OPEN | Idle-slot cache metrics. Independent, not built as a candidate (section 7). |
| 1887 | PR, draft | `f9eb62fc339eb354711e619c63b78a44f59f8268` | OPEN | STQ-Trellis. Future note only (section 8). |

Other full SHAs:
- #1843 reported head `17decac` does not exist in the clone (`git rev-parse` fails, no ref contains it). The author's comment says the PR was rebased onto main `222347ac47647b0d8fbd47d703f277fb0b47e73c` (an ancestor of current main) with the checkpoint-resume `rom_` guard. Treat `17decac` as a superseded force-pushed head. Use `3702009d8e909fc468d46558b13ee0c1ebfbf5ba`, which carries that handling.
- #1843 base `f23c76d3ef4ef707995facfe45d79b3acef1ea52` (also base and merge-base of #1981).
- #1850 base `7a5c47f1b85068a972e3797aafeb9170138c499f`. #1961 base `434428f1bd7202bcb7f43b036b131630b5a59976`, merge-base `9642e125593a1a1985e3fa6ff9dff4351d313c3f`. #1887 merge-base `12932954f0dec372b6ef9f7f6516ebd11473e055`.
- #1961 commits (merge head first): `736b1f979e581fea263165e8eba4198b964876bf` merge, `9449c4083801b71500a4796b4c63673aa3736978`, `32aa628d106c7b3cb9f8a188e76a8302cb49b1fa`, `8c3ae5b04d7bcf8ca8a1086a70f42593f6afd9aa`, `8e45772f524b92d84a6473695c5d0bcc8c705e3c`, `b73610a03cbf4ae3307eb95adac1525b295a0849`, `74beaea0e2f676740227d44e73e055d518561713`, `2300b9154e9e752c30c438496d1d455e953913da`, `1ccdd2f7ab3aa19a9bbc3d366af5cd3e8a030a20`, `facdd41890a218f3b2b0324215e7cae74a69a8c4`, `747ee9de6f80bbda0950c3b8dac065c3c2d088fe`.
- #1887 commits: `50cf848f621184a137daae1c6c47a0b3cf9b35a9`, `2b8a2a92226c6694158db468b57637b38264b99e`, `8994a0af56d9c14857411ae96e0041cce63a7f95`, `34ed0a1d016965a14d8e9eb9323a615e88ee147a`, `8fd0bf4d5cec4ff6c8b602cf1f12c233f57ac3fc`, `f9eb62fc339eb354711e619c63b78a44f59f8268`.
- Revisions cited by the issues: `edd6adeff8e87df5a6d953cead0c13a848b11cf1` (basalt, "serve: shed stale RAM at start"); HF `RadixArk/Qwen4-35B-A3B-NVFP4` revision `b5e5f103d0413640b83981af5b9cb932fd0e6d53` (MTP 1207 shard, not a basalt commit; full sha256 of the shard not resolved); HF `jesdga/Qwen4-35B-A3B-Basalt` revision `9d50f2fabe6d78389e9ad26c013ac9d2bb45edd0` (pack with the Dec 7 MTP refresh). Other hex tokens in #1963 are benchmark text, not revisions.

### Overlap

| Pair | Shared files | Verdict |
|---|---|---|
| #1850 x #1843 | `decode/dflash2.hpp`, `decode/dflash2.cpp` | Conflict. Alternatives, never combined. |
| #1887 x #1961 | `docs/models/qwen4-35b-a3b.md`, `docs/precision/qwen4-35b-a3b.md` | Docs only. |
| all other pairs | none | Independent |

#1850 conflicts with current main in `gqa_attn.hpp`, `gqa_attn.cu` and `dflash2.cpp`; the other PRs merge cleanly onto main. #1843 also touches `serve/qfn_session.cpp`, which BATCH-A may touch.

## 2. #1963 eligibility and identity findings

Toolchain: CUDA 13.5.37, `-gencode arch=compute_120a,code=sm_120a`, PTX ISA 9.5, built on gremlin-1 (RTX 4070 Ti SUPER, sm_89, cannot run sm_120a code). No GPU run.

The claim (issue finding 2, item 2): plain `mma.sync` FP8 issues at half the rate of `mma.sync.aligned.kind::mxf8f6f4.block_scale` with unity E8M0 scale `0x7F`, bit-exact when operands are already scaled. The reported +6.7% bundles this with whole-step graph and PDL changes, and is the contributor's engine against Basalt, not an A/B of this one change.

PTX and SASS:

| PTX | SASS |
|---|---|
| `mma.sync.aligned.m16n8k32.row.col.f32.e4m3.e4m3.f32` | `QMMA.16832.F32.E4M3.E4M3` |
| `...kind::mxf8f6f4.block_scale.scale_vec::1X.m16n8k32...e4m3.e4m3.f32.ue8m0` (scales `0x7F`) | `QMMA.SF.16832.F32.E4M3.E4M3.E8` |
| `m16n8k16 f32.bf16.bf16.f32` / `f16` | `HMMA.16816.F32.BF16` / `HMMA.16816.F32` |
| `m16n8k32 s32.s8.s8.s32` | `IMMA.16832.S8.S8` |

Different opcodes are consistent with different issue rates but are not a rate measurement. The unity form costs two extra scale registers.

Operand types: mxf8f6f4 accepts only E4M3, E5M2, E3M2, E2M3 and E2M1 operands with UE8M0 scales. There is no INT8, FP16 or BF16 form. Unity scaling applies only where both operands are already FP8 codes and real scales are applied in FP32 afterwards. E4M3 represents 80 of 256 INT8 values and 254 of 65280 finite BF16 values (CPU test), so converting those operands would change numerics.

Identity:
- Mathematically exact: `ue8m0(0x7F) == 1.0`, and all 64516 non-NaN E4M3 x E4M3 products are exact in FP32 (`identity_cpu`: PASS).
- Bit-identical hardware output of `QMMA` against `QMMA.SF` is not proven. Tensor-core FP32 accumulation is not IEEE sequential. Verdict: identity holds by construction, unverified on silicon. `mma_unity_bench --identity` tests it (200 trials x 64 chained tiles, bit compare plus double reference at 1e-4).
- The 0.5x throughput claim is unverified. The upstream comment about "half-rate FP32 accumulation" matches the issue but is not independent evidence.

Eligibility of our kernels (patches in `patches/basalt/` do not touch these MMA paths):

| Kernel / op | MMA today | Eligible |
|---|---|---|
| Verify-window hyper-connection read `hc_fp8_mix.cu` (via `fp8_tma/fp8_gemm.cuh`) | already unity-scale mxf8f6f4 | Already done at `a8c99e07` and `origin/main` |
| `fp8_gemm.cu` (kernels and prefill), `prefill/moe_mxfp8.cu` | unity or real block scale mxf8f6f4 | Already done |
| Prompt-chunk HC up mix `prefill/kernels_body.inc` `gr_up_mix_q_kernel<F8=true>` (`uq_mma(float...)`) | plain `m16n8k32 f32.e4m3.e4m3.f32`, row scales in FP32 after | Yes. The only plain-E4M3 MMA left. Prefill, not decode or verify. |
| Dense decode/verify `dense_tc`, `dense_sk`, `native_mmvq`, `q80_vhead`, `q6k_head` | `s32.s8.s8` IMMA | No, INT8 |
| `hc_fused.cu` | `f32.f16.f16` HMMA, s8 IMMA | No (its FP8 replacement is `hc_fp8_mix.cu`) |
| `dense_w8a8.cu`, `i8_proxy` / #1961 head | INT8 | No |
| Attention (`qsa_*`, `gqa_attn`) | FP16/BF16/TF32, some s8 | No |
| Routed-expert W4A4 decode (`dec_moe*`, `nvfp4_grouped_mma.cuh`, `expert_tile.cuh`) | E2M1/FP16/INT8 | Out of scope, TENSORFIRE not reopened |

Conclusion: no decode or verification kernel is left to convert. The issue's +5-7% does not transfer as a new decode gain. The single open candidate is the prefill F8 `gr_up_mix_q`, which does not change decode throughput.

MTP host sync and D2D relay at `a8c99e07` (patches do not touch it):
- `MtpDrafter::draft` D2D relay (`cudaMemcpyAsync` into `own_R_`) runs only when `relay_src_ != nullptr`, set by `bind()` only when window rows sit on another GPU. Inactive on one RTX 5090. `stage_rows` (D2D plus `cudaStreamSynchronize(cs_)`) is likewise cross-GPU only.
- `draft_from` (solo path) and `draft_seq` (batched, double D2D through `rstage_`) copy intra-device on `cs_`, queued, not host-synchronous.
- Live per-round host syncs in `draft_rows`: `cudaStreamSynchronize(cs_)` at round start when `cs_busy_`; a spin-wait on `h_out_[j]` per chain step; an end-of-round sync when not all drafts arrived or under `--profile`.
- `origin/main` draft.cpp adds an `async_` mode (caller's stream waits on `done_event()`, host reads nothing) that removes the spin wait. `done_event()` exists at our base; `async_` does not. It belongs to the #1980 handoff evaluation, not to #1963.

## 3. Patch sets over series.integrated

Base: `patches/basalt/series.integrated` (upstream `a8c99e07` + 0004, 0020-0023, 0040-0044, 0031, 0051, 0064). Each set is one patch over it; no set contains another. `tools/postint/apply_alone.sh` on gremlin-4 (GNU patch 2.8.1, fresh `a8c99e07` tree, series then one set): all four apply with no offsets, fuzz or rejects.

| Set | Patch | sha256 prefix | Upstream | Notes |
|---|---|---|---|---|
| PI-UNITY | `patches/postint/PI-UNITY/0070-qwen4exp-prefill-hc-up-mix-unity-scale-mxf8f6f4-issue1963.patch` | 8e979449 | #1963 (no patch upstream) | Hand-written, 2 files. F8 `gr_up_mix_q` MMA changes to unity-scale `kind::mxf8f6f4`. Prefill only. |
| PI-DF2 solo | `patches/postint/PI-DF2/solo-1850/0071-...-pr1850-1ec35ea0.patch` | a3f875fc | #1850 `1ec35ea0...` | 3-way cherry-pick of both commits, no conflicts, 4 files. |
| PI-DF2 batched | `patches/postint/PI-DF2/batched-1843/0072-...-pr1843-3702009d.patch` | 956b2b1a | #1843 `3702009d...` | Hand port. Cherry-pick conflicts because the PR sits on main commits `a8c99e07` lacks (`0a8fc0cae` Leviathan draws, `52509a6f3` from_ guard, `017639cd6` #1725 checkpoint resume). Those were not pulled in: no `draws` parameter, integrated `candidate_path_slots` call kept, `min_pos` stays 0, the PR's from_-based eager-fallback clause dropped (no checkpoint resume on this base). |
| PI-I8HEAD | `patches/postint/PI-I8HEAD/0073-qwen4exp-mtp-i8-head-screen-pr1961-736b1f97.patch` | bb351ae5 | #1961 | The PR's 10 non-merge commits `747ee9de6..9449c4083`; one docs context line (#1725 sentence) omitted. **Screen is ON by default** (commit `8e45772f`, `exp_flag("mtp_i8screen", 1)` in `decode/mtp/head.cpp`). Off switch is `--exp mtp_i8screen=0`, same binary. |

PI-DF2 solo and batched rewrite the same `draft_pass` and are alternatives, never one binary.

## 4. Build identities and GC roots

CUDA 13.5 `mkCandidate` ("120-real"), built through `tools/infra/sched.py` on gremlin-2/3/4, all rc 0. GC roots are 14 days (expire 2026-12-22) in `~/gcroots-foxfire-infra`; list with `ssh gremlin-N 'ls ~/gcroots-foxfire-infra | grep ^pi-'`. `sched.py quarantine` exit 0, output narHashes equal between holder and replica. esnixi was not touched.

| Attr | Output store path | narHash | Rooted on (root name) |
|---|---|---|---|
| basalt-pi-unity | `/nix/store/4iw0fxsj29bi7q9brriyssp48f0dg0hz-basalt-qwen4-pi-unity-0.7.0` | `sha256-Pex8FNOyhcKyunqwrH8LRj8Z/eFYk5rm6h05GZsbH2Q=` | gremlin-4, gremlin-2 (`pi-unity`) |
| basalt-pi-df2-solo | `/nix/store/d6vav58s7m7v19z32g27lshkmijgmibi-basalt-qwen4-pi-df2-solo-0.7.0` | `sha256-mGb/E/uXQkYCi9o9mMN7f+Ez1MayT5zIV0l9B3hnTzs=` | gremlin-2, gremlin-4 (`pi-df2-solo`); also present, unrooted, on gremlin-1 |
| basalt-pi-df2-batched | `/nix/store/108yyhb7vh9qhvhnk7rkwzi41ksc73zw-basalt-qwen4-pi-df2-batched-0.7.0` | `sha256-m6piJw+NpXBJt6Rt9dH3FZWT+O8S7YagrxFALOe5bqA=` | gremlin-3, gremlin-2 (`pi-df2-batched`) |
| basalt-pi-i8head | `/nix/store/n0i5fsh6ybq3z4vqx98v850jcj7asb57-basalt-qwen4-pi-i8head-0.7.0` | `sha256-redX2XofvA/DuIvY45Ww8FMU1GFkxcqSWOWcl8bIcs8=` | gremlin-4, gremlin-2 (`pi-i8head`) |
| basalt-pi-unity-cpu-tests | `/nix/store/s3m79m9p52wv5lqmxnappz1554rlpxjc-basalt-qwen4-pi-unity-cpu-tests-0.7.0` | `sha256-NiqbmmUL64bTgbu2KXDor7+k1pjSfIUFP2okeR+ys4Q=` | gremlin-2, gremlin-3 (`pi-unity-cpu-tests`) |
| basalt-pi-df2-solo-cpu-tests | `/nix/store/shif7zmls566fghmb0r02pawih9q9cdb-basalt-qwen4-pi-df2-solo-cpu-tests-0.7.0` | `sha256-xAOZnUW07RowklK7iZzRQyEZUC2VBgLnnOa1kpwA4Ok=` | gremlin-2, gremlin-3 (`pi-df2-solo-cpu-tests`) |
| basalt-pi-df2-batched-cpu-tests | `/nix/store/gpz4dwvsr14m1k010z5frvsw34clk456-basalt-qwen4-pi-df2-batched-cpu-tests-0.7.0` | `sha256-KSYDLa3sg4b6wAv9sQN3psOBEcrQF9i0RslUi4mCzhg=` | gremlin-3, gremlin-2 (`pi-df2-batched-cpu-tests`) |
| basalt-pi-i8head-cpu-tests | `/nix/store/7xj4pv4ib71ld4aj7lxpnx3rb3rbfswj-basalt-qwen4-pi-i8head-cpu-tests-0.7.0` | `sha256-jjl4kN+4sxPHSrCTfa1RthccZ3Tw3fTpCaxi93zRiyE=` | gremlin-4, gremlin-2 (`pi-i8head-cpu-tests`) |

Derivations: unity `/nix/store/85x5dbkhk2avp0ngc06nbhx21ixf2xg0-basalt-qwen4-pi-unity-0.7.0.drv`; solo `/nix/store/430iiz0bszbjlz47cffhz36m2a3qlmkz-...-df2-solo-0.7.0.drv`; batched `/nix/store/d5l8lxab4simj2hnwb3yjz316xmqcvlj-...-df2-batched-0.7.0.drv`; i8head `/nix/store/10p5zkj48r63x2azns4w63i10pqbh566-...-i8head-0.7.0.drv`.

Each engine closure has 18 store paths (about 1.06 GB narSize); the output alone exports at 219 MB. Import on esnixi is the owner's step: `nix-store --export OUT | ssh root@esnixi nix-store --import`.

Build times (node, rc, seconds): pi-df2-solo gremlin-2 0/1153; pi-df2-batched gremlin-3 0/1161; pi-i8head gremlin-4 0/1151; pi-unity gremlin-4 0/1214; pi-df2-solo-cpu-tests gremlin-2 0/1299; pi-df2-batched-cpu-tests gremlin-3 0/1300; pi-i8head-cpu-tests gremlin-4 0/502; pi-unity-cpu-tests gremlin-2 0/861.

Scheduler caveat: `source_to_closure.sh` names runs `loop-HHMMSS`, so jobs started in the same second collide. The first 4-attr build lost PI-UNITY's stage and PI-DF2 solo's root/replica step. Fixed by staggered reruns and manual named roots; the script was not changed.

CPU test results (targeted `ctest -L cpu`, all passed): PI-DF2 solo and batched, `qwen4exp_dflash2_checks_test` and `qwen4exp_dflash2_report_test`, 2/2 each. PI-I8HEAD, `qwen4exp_dense_i8_test` and `mtp_plan_bytes_test`, 2/2. PI-UNITY, `qwen4exp_dense_i8_test` 1/1, but no CPU test exercises the changed kernel (`prefill_hc_up_mix_test` is GPU-labelled, compiled not run). SASS of `bin/basalt` (cuobjdump 13.5.37): pi-unity 1392 `QMMA.SF` and 0 plain `QMMA`; pi-i8head 1296 `QMMA.SF` and 96 plain `QMMA` (the F8 `gr_up_mix_q_kernel` instantiations, now unity-scale in pi-unity). `i8_proxy_parity` (new in #1961) is a GPU test, compiled and not run.

Not run anywhere: any GPU test, `mma_unity_bench --identity`, throughput, acceptance, rollback.

## 5. Did the integrated series exist? Is a rebase pending?

The integrated series existed. `series.integrated` is committed on branch `integrated`; the postint worktree carries it as cherry-pick `fe6804de920510e7103483fa6b8b0ed1e313d304`. It was read from `integrated` `2c03955ecaf4a3b33ffcc916f10e74c11e701ad3`. The `integrated` branch now sits at `47d614fd852942f1152ae6d3fd26f5aaf2fa352d`, and `patches/` there is identical to `postint`'s `patches/basalt` (checked with `git diff`), so nothing moved. The integrated engine's own build exists (`.agents/tasks/foxfire-integrated/build.md`: `/nix/store/6inkjaawc0b8m87fh6s1w7ck49wjq5il-basalt-qwen4-integrated-0.7.0`, cpu-tests 117/117). The earlier plan to base on phoenix `2da74709225899970f46a618cd8a55a0e0c7f016` was not needed.

Pending, in two parts:
- Not pending: no blind rebase happened and none is needed now.
- Pending: the integrated baseline's GPU measurement. The completion marker `.agents/tasks/foxfire-integrated/gpu-done.json` does not exist. If the integrated series changes after its own gate, the four sets must be re-verified (apply alone, rebuild) before any comparison.
- Pending: merging `integrated` into `postint` for tooling (`tools/integrated`, `tools/infra/gpu_gate.py`). `git merge-tree` shows one textual conflict, in `flake.nix` (both add attributes). Resolve by keeping both sets. The series and patch files merge cleanly.

## 6. #1980 audit and measurement design

Audited on gremlin-4 scratch tree (`a8c99e07` + `series.integrated`, no rejects); line numbers are that tree's.

Findings:
1. With `--spec 0` the verify window is always R = number of sessions, so exact-row capture, eviction and the draft handoff stay quiet. Decision cells must be speculative.
2. The integrated DFlash2 draft pass has no CUDA graph (`dflash2.cpp` has zero `Graph` calls). #1850 and #1843 add one. That cost is measured by the PI-DF2 on/off arms, not by the four mechanisms.
3. Scheduler events already answer most of #1980 without nsys. `tools/postint/mech_verdict.py` turns them into four verdicts.
4. The integrated MTP is R0M-KV's own older MTP, not MTP1207 (`foxfire-integrated/build.md`, "MTP1207 pack decision"). The directive's "integrated MTP1207" cannot be matched on R0M-KV today. Tables say so; the owner should confirm the substitution.

| Mechanism | Integrated engine | Where | Can it matter at six agents |
|---|---|---|---|
| Exact-row graph capture | Verify graph captured per exact packed-row count R, key `bkey(R)`; a new R costs a device sync, capture, instantiate, upload sync. No bucketing. Cap `kVerifyMaxT` = 256 rows. Nominal 28 MiB per R (`kBatchGraphBytes`). | `verify.hpp:540`, `:527`; `batch_capture.cpp:16-70`; `batch_execution.cpp:62-70` | Only with speculation (six sessions at `--spec 8` can visit many R). |
| Graph eviction | Only under pressure: LRU R loses its graphs after `cudaDeviceSynchronize`; log line "given up for". | `batch_capture.cpp:157-175`; `batch_execution.cpp:65-70`; `bm_used_` `verify.hpp:529` | Only if VRAM is tight (more likely at 256K cells). Evict-then-recapture of the same R is the thrash case. |
| Per-round host sync | `window_result` sync (real data dependency), `state_commit` sync, `accept_readback` for sampled requests only. | `batch_execution.cpp:271`, `:331`, `:373` | The `window_result` sync is unavoidable without a device-resident accept loop. Question is GPU idle behind it. |
| Draft-to-verify handoff | Host-mediated: `draft_batch` copies ids and confidence D2H; `take_batch` syncs on first read; host builds next tokens, uploaded H2D. | `dflash2.cpp:823-986`; `qfn_session.cpp:277`; `batch_round.cpp:658,815,1174` | In principle one host round trip per round. Bounded by the gap between windows. |

Measurement (CPU-side analysis of events from the integrated speculative six-agent cell; the integrated cell should also set `BASALT_QWEN4_SCHED_EVENTS` and `BASALT_QWEN4_SCHED_CATEGORIES=iter,rows,graph,sync,kpath`, host-only, no graph change). Every `run_arm.sh` arm writes these events, so baseline arms `int-mtp-n6` and `int-df2-n6` in PI1b give M1, M2, M4 without nsys.

```
python tools/wildfire/sched_events.py summarize CELL/events.jsonl --json CELL/sum.json
python tools/wildfire/gridlock_critical_path.py --sqlite CELL/trace.sqlite --events CELL/events.jsonl --cell CELL --workers 16 --json CELL/cp.json   # nsys cell only
python tools/postint/mech_verdict.py --events CELL/events.jsonl --engine-log CELL/engine.log [--critical-path CELL/cp.json] --json CELL/mech.json
```

Thresholds, fixed before any run:

| Id | Question | Measured from | Material if |
|---|---|---|---|
| M1 | Exact-row capture | `graph_mode == capture` windows, `graph_capture` sync ns, `kpath.graph_mib` | capture windows at least 1% of windows, or `graph_capture` sync at least 1% of window wall, or summed `graph_mib` at least 1024 |
| M2 | Graph eviction | engine-log lines "given up for" | at least one |
| M3 | Per-round host sync | critical-path `extension_upper` and `blocked` shares | `extension_upper` at least 0.05 or `blocked` at least 0.02: candidate for a causal on/off test, never a removal recommendation |
| M4 | Draft-to-verify handoff | `between_window_share` = idle between windows (gaps under 50 ms) / (gaps + window time) | below 0.05 not material; 0.05 to 0.15 candidate; at least 0.15 likely material |

`between_window_share` is an upper bound (it includes real draft work and commit). A value under 0.05 closes the question for both a device-resident handoff and a draft graph. A mechanism is implemented only if the verdict is material or candidate in the integrated speculative six-agent cell and a matched gain appears in the PI-DF2 arms. Otherwise: no change. Without speculation in the cell, M1, M2, M4 print `NO_SPECULATION_IN_CELL`.

Rows per expert (archived DP8 conditional, trigger from `tensorfire:tools/tensorfire/archive/README.md`: conditional above about 8 rows per expert; gain over BASE 7.5% at 16 rows/expert and 17% at 32; crossover between 8 and 16; earlier routes never exceeded 4):
- Cell PI0 (`tools/postint/sessions/PI0-rpe.cmds`): `rpe-df2-n6` (the run to read), `rpe-mtp-n6` (reference), `rpe-df2-n2`; category `expert,iter,rows`, integrated engine. The `expert` category (patches 0017/0023) records per window a histogram of rows per (layer, expert), bins `1, 2, 3-4, 5-8, 9+`, plus the window maximum.
- Analysis: `python tools/postint/rpe_analyze.py events.jsonl [more.jsonl] --json rpe.json`.
- Verdict: `NOT_REACHED` (max at most 8 in every window, DP8 stays archived); `RARE` (some window above 8, entry-share floor below 0.10, stays archived); `REACHED` (floor at least 0.10 over at least 200 windows: run the DP8 microbench at observed occupancy and read the expert kernels' share of the verify window before any dispatch change); `INSUFFICIENT` (fewer than 200 windows).
- Limits: the `expert` category adds 40 graph nodes' worth of counting, one copy and one sync per window, so no throughput or nsys timing from this arm is reported. The open 9+ bin cannot separate 9 from 30 rows; the per-window maximum bounds it. A finer histogram would be an engine change needing its own decision.
- No real record has been read. Verified on synthetic records only (`tests/postint/test_rpe_analyze.py`).

## 7. #1981 note for OmniRoute

PR #1981 (`814db9adf4261869bd485170719bcc98d26a50ee`, one commit, 7 files, no CUDA) adds `slot_parked=N slot_bytes=N` to the engine `CONV` protocol line and to the `conversation` object of `GET /metrics`, next to `parked`, `bytes`, `evictions`, `refused`, `restored`, `restored_ms`. `slot_*` are subsets of `parked` and `bytes` (conversations held by idle batch slots, in RAM outside `conversation-cache-mib`). The integrated engine does not have it; it merges cleanly onto main and is independent of every other candidate.

OmniRoute (fabric at `http://127.0.0.1:20128`; `/api/health` ok and `/v1/models` 200 when checked; unchanged) has no Basalt `/metrics` consumer. Basalt `/metrics` is JSON, not Prometheus text. OmniRoute's telemetry providers (prometheus, grafana, influxdb2) use a fixed allowlist in `metricMapping.ts` covering GPU utilisation, VRAM, temperature, power and `runtime_output_tokens_total`, with no conversation-cache field. Using #1981 needs a small `/metrics` poller (fixed path, SSRF-guarded like `fleetMetricsHttp.ts`) and allowlist entries. Gauges: `parked`, `bytes`, `slot_parked`, `slot_bytes`. Counters: `evictions`, `refused`, `restored`. `restored_ms` is the last restore latency, not a rate.

Useful signals: `bytes` and `slot_bytes` against the host RAM budget (rising `refused` means a node is at its parked-RAM bound); `slot_parked` as the count of idle sessions restorable without re-prefill, which supports sticky routing; `restored_ms` as the cost of that choice. Risk is low. Not worth doing before more than one Basalt node sits behind the fabric or a RAM-pressure problem is measured. Stage as a later observability candidate; build the adapter only when a routing decision needs it.

## 8. #1887 STQ-Trellis: future note

PR #1887 (draft, `f9eb62fc339eb354711e619c63b78a44f59f8268`, 6 commits, 34 files) adds variable-rate expert support (EXL3-style trellis path: `exl3_kernels`, `expert_source`, loader and verify-window changes). Recorded as a future selective-compression opportunity only.
- No pack replacement. Upstream reports substantial numerical divergence for the existing 2-bit packs. R0M-KV stays. Not a candidate in this campaign.
- It is broad (`verify/lifecycle.cpp`, `record_moe.cpp`, `serve/tiers.cpp`, `kv.cpp`, `memory.cpp`, loader), overlaps places BATCH-A and bounded MTP touch, and would need a hand port.
- Revisit only if (1) a memory need appears that R0M-KV cannot meet, such as more resident experts at the pooled-capacity limit, (2) selective use is possible (a subset of tensors or layers at lower rate), and (3) it passes the R0M-KV fidelity gate (`tools/integrated/compare_r0mkv.py`, KLD and flip thresholds) per tensor group on our corpus. Its decode kernels are a different expert path from the NVFP4 grouped kernels, so speed is unknown. TENSORFIRE W4A4 expert work is not reopened.

## 9. Matched GPU comparison plan (prepared, not run)

Gate and order (owner or orchestrator):
1. The integrated baseline is measured and its completion marker exists (`AFTER`, default `.agents/tasks/foxfire-integrated/gpu-done.json`; absent today). `tools/postint/submit.sh` refuses without it and without `tools/infra/gpu_gate.py` (on branch `integrated`).
2. Merge `integrated` into `postint` (section 5, one `flake.nix` conflict).
3. Import the five engine closures to esnixi: INTEGRATED `6inkjaaw...` (already there), PI-UNITY `4iw0fxsj...`, PI-DF2 solo `d6vav58s...`, PI-DF2 batched `108yyhb7...`, PI-I8HEAD `n0i5fsh6...`. `tools/postint/env.sh` fails fast if one is missing.
4. Set `SM` (baseline MTP `--spec`; placeholder 4), `SD` (DFlash2 `--spec`, 8), `MTPW` (baseline `--mtp-window`, 0 = unbounded).
5. Build `mma_unity_bench` on a gremlin with `tools/postint/unity/build.sh` (CUDA 13.5) and place it at `/root/integ/bin/` on esnixi.
6. Confirm the integrated-MTP-for-MTP1207 substitution (section 6, finding 4).
7. Submit one session at a time: `tools/postint/submit.sh NAME tools/postint/sessions/FILE.cmds [CAP]` (default cap 9000 s). It reuses `session_remote.sh`: `flock /run/foxfire-gpu.lock`, deadman timer, `inkling2-rtx` stopped, then restored and verified (unit identity `d1d79869788401f4`, `/v1/models`, 575 W), at least 1024 MiB free VRAM before each command. Exclusive GPU ownership is preserved and no two sessions overlap. Use the Gremlin scheduler for builds.

Common settings: pack R0M-KV, `--kv nvfp4 --greedy --gpu 0 --max-context 16384 --max-running 6 --vram-reserve-mib 1024`, FP32 indexer, `BASALT_QSA_FP8_BUDGET_MULT=1`. Workload `tools/wildfire/agent_load.py`, F-06 mix (graded 8K coding, tool-selection, structured tasks, `novel_code`), `--seed 20260101 --warmup 30 --measure 240 --drain 30`, agents 1, 2, 4, 6, same workload files in every arm, one fresh server per arm. Candidate and control differ only in the store path and the `--exp` switch. Each arm writes `events.jsonl`, `proposals.jsonl`, `smi.csv` (0.5 s), `engine.log`, `ctpvms.json`, `mech.json`, `report.json`. Dry run: `DRY_RUN=1 OUT=/tmp/x bash tools/postint/run_arm.sh TAG ENGINE AGENTS SPEC DRAFTER EXTRA`.

| Session | File | Arms | Purpose |
|---|---|---|---|
| PI0 | `PI0-rpe.cmds` | INTEGRATED DFlash2 n=6 and n=2, MTP n=6, category `expert` | Rows per expert. No throughput claim. |
| PI1a | `PI1a-df2-vs-mtp.cmds` | n=1: INT MTP, INT DFlash2, PI-DF2 batched on, batched off (`--exp df_batch_graph=0`), PI-DF2 solo on, solo off (`--exp dflash2_graph=0`); n=2: first four; INT MTP repeat last | DF2 vs MTP, graph on/off |
| PI1b | `PI1b-df2-vs-mtp.cmds` | n=4 and n=6: INT MTP, INT DFlash2, PI-DF2 batched on, batched off; INT MTP repeat last | Same at 4 and 6 sessions |
| PI2 | `PI2-i8head.cmds` | n=1 and 6: INT MTP, PI-I8HEAD screen on, same binary `--exp mtp_i8screen=0`, screen on again | Full-request benefit of the screened head |
| PI3 | `PI3-unity.cmds` | `mma_unity_bench --identity`; `run_tf.py` for INTEGRATED, PI-UNITY, INTEGRATED again; `--spec 0` decode at n=1 and 6 for INT, PI-UNITY, INT | Identity and decode delta |
| PI4 | `PI4-rollback.cmds` | `correct.py` speculative boot and `--spec 0` boot of the same binary for PI-DF2 batched (six slots), PI-DF2 solo (one slot), PI-I8HEAD, INTEGRATED DFlash2 | Rollback, isolation, snapshot restore |

GPU time is not measured. Estimated boots: PI1a about 11, PI1b about 9, PI2 8, PI3 6 plus two `run_tf`, PI4 8, PI0 3. Cheapest decisive order: PI4 (a failing rollback ends a candidate), PI1b, PI2, PI1a, PI3, PI0.

Metrics:

| Metric | Source |
|---|---|
| Decode at 1/2/4/6 sessions | `report.json` `aggregate_tok_s`, `per_agent_tok_s`, `window_s` |
| Committed tokens per verification ms | `tools/postint/ctpvms.py --events E --proposals P`: sum of committed ids over proposal records / sum of (`t_end_ns` - `t_ns`) over `iter` windows, whole run, same prompts |
| Acceptance | same tool: sum `accepted` / sum (`T` - 1) over windows with `T` > 1; server `acc=` in done lines |
| Output throughput, full request | `aggregate_tok_s`, `validated_tasks_per_gpu_hour`, `ttft_ms` and `latency_ms` p50/p95; same checkers in every arm |
| Memory | `smi.csv` minimum free and peak used; engine-log VRAM-after-load line; `kpath.graph_mib`; for PI-I8HEAD the load-time delta against INTEGRATED (upstream states 25 MiB) |
| Rollback correctness | PI4, then `tools/integrated/correct_compare.py $OUT/a-<name>`: speculative output equals `--spec 0` output of the same binary for every canary prompt, six-session isolation, snapshot restore (second answer equals first). Any first-diff fails the candidate |
| Graph really captured | engine log has `captured batch draft graph` (batched) or `captured the solo draft graph` (solo); on/off pairs must differ in that line, otherwise the arm is invalid. #1843 captures only with at least 450 MiB free (`--exp df_graph_min_mb`, default 450) and silently falls back to eager |
| Screen really on | PI-I8HEAD on arms: `kpath.head_screened` true and the log line "draft head: its ... leading rows screened through a 2-bit copy"; absent in the off arm |

Decision rules, fixed before any run:
- Noise band: the repeat arm. A difference counts only if it exceeds both 2% and twice the repeat's spread. Otherwise "no measured effect".
- A candidate earns its place only with a matched gain at the session counts where it is meant to work, no regression elsewhere beyond the noise band, acceptance not lower by more than 1 point (unless drafts change by design, then it is reported), a passing PI4 verdict, and minimum free VRAM at least 1024 MiB.
- PI-DF2 batched: at least +3% aggregate tok/s at one or more of n = 2, 4, 6 against both INTEGRATED DFlash2 and its own off arm, graph confirmed captured. PI-DF2 solo: same rule at n = 1 only.
- DFlash2 vs MTP: report both at each n on the same prompts; pick per n by aggregate tok/s and validated tasks per GPU-hour. DFlash2 replaces MTP at a session count only with a gain beyond the noise band. Long-context behaviour is not tested (16K).
- PI-I8HEAD: same binary, screen on against off, at n = 1 and 6, judged on the full request. Compute the upper bound from baseline events first: gain at most (draft steps per round x 42 us) / (mean window plus gap time); upstream warm head 82.4 to 39.8 us. Adopt only if the gain exceeds the noise band and acceptance does not fall by more than 1 point.
- PI-UNITY (prefill only): adopt only if (1) `mma_unity_bench --identity` reports bit identity, (2) `tools/postint/xident.py tf/int-a tf/pu` reports every score row byte-identical and the control `xident.py tf/int-a tf/int-b` does too (if INTEGRATED differs from itself, PI-UNITY's KLD against INTEGRATED must sit inside that spread), (3) `--spec 0` decode at n = 1 and 6 is inside the noise band (expected delta zero), (4) prefill throughput from cold-burst `pp=... t/s` done lines does not regress. The 2x instruction-rate claim is read from the same bench JSON (`e4m3_unity` against `e4m3_plain` flop/clk/SM; near 2.0 supports it; issue-rate only, so a real gain still needs a matched kernel A/B). Occupancy sweep: `for b in 1 2 4 8; do out/mma_unity_bench --blocks-per-sm $b --reps 11; done`.
- #1980 mechanisms and DP8 are decided by section 6 thresholds.

Unsettled until data exists: the baseline's MTP spec and bounded window; whether R0M-KV's int8 MTP head is eligible for the screen (needs `mtp/draft_vocab`, confirmed by `head_screened`); whether INTEGRATED reproduces itself bitwise run to run; whether the 450 MiB batched-graph gate is met at six sessions with the integrated pooled allocation.

## 10. Files on branch `postint`

`tools/postint/` (`rpe_analyze.py`, `mech_verdict.py`, `ctpvms.py`, `xident.py`, `run_arm.sh`, `submit.sh`, `env.sh`, `apply_alone.sh`, `sessions/PI0..PI4*.cmds`, `unity/`), `tests/postint/` (11 tests), `patches/postint/`. No engine change to the integrated series, no GPU run.
