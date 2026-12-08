# FOXFIRE BREAKOUT: GPU execution request

**Status: NOT AUTHORIZED.** Nothing in this document is an authorization; none is recorded or consumed. CPU preparation only: no GPU ran, Inkling was not stopped, nothing was promoted or pushed. Source and upstream findings: `BREAKOUT_FINDINGS.md`. Directive: `.agents/tasks/foxfire-breakout/directive.md`.

Every result of this campaign is **diagnostic and UNQUALIFIED**. The original Stage 1 verdicts (S1-06 fail, S1-09 fail, S1-11 fail) are retained; corrected results are appended under `BO-*` ids. S1-09 keeps its SUSPECT classification until the stage evidence justifies another. Missing instrumentation is recorded as blocked evidence, never as a numerical failure.

## What is requested
Two outage windows on esnixi through the existing machinery unchanged: `stage1_validate.py guard` (failure-tolerant order: a hung or failed cell is killed or recorded and the plan continues; dependents skip), the certified controller, memory monitor, exclusive GPU access, restoration reserve (210 s) and `foxfire-restoration-verify.sh`. `inkling2-rtx.service` (ExecStart identity `d1d79869788401f4`) is stopped by the launcher for each window and restored and verified after it. The windows are independent; W1 holds the most decisive cells and runs first, W2 may run alone.

## Experiments
Engines: **U7** = UP07-R0D, the unchanged baseline. **BA** = UP07-BATCH-A (PR 1554 `e6fc1468`). **HW** = UP07-HAWKEYE (PR 1739 `e9633b6e`). Pack **R0** for every cell (R0D is not used). Timeout = the step's guard bound (the admission figure); est. = one third of it, an assumption until a window measures it.

**Window 1** (`foxfire-breakout-w1-v1`)

| Experiment | Engine / pack | Purpose | Decisive question | Depends on | Timeout / est. s |
|---|---|---|---|---|---:|
| `BO-09-ab` | U7 / R0 | S1-09 earliest divergent stage: chunk 1024 vs 256, spec off, same KV, same ids, two repeats per arm, free and fixed expert placement, routing / final residual / head-input dumps | at which stage (routed expert ids, final residual, head input, tokens) do chunk 1024 and 256 first differ, and does fixed expert placement remove the difference? | none | 600 / 200 |
| `BO-09-dx-c1024-a` | U7 / R0 | teacher-forced scores of the S1-09 forced stream at chunk 1024, no drafting (S1-06 scoring path), repeat a | is the forced-stream score bitwise repeatable at one chunk size, and how far apart are chunk 1024 and 256 row by row? | none | 180 / 60 |
| `BO-09-dx-c1024-b` | U7 / R0 | teacher-forced scores of the S1-09 forced stream at chunk 1024, no drafting (S1-06 scoring path), repeat b | is the forced-stream score bitwise repeatable at one chunk size, and how far apart are chunk 1024 and 256 row by row? | none | 180 / 60 |
| `BO-09-dx-c256-a` | U7 / R0 | teacher-forced scores of the S1-09 forced stream at chunk 256, no drafting (S1-06 scoring path), repeat a | is the forced-stream score bitwise repeatable at one chunk size, and how far apart are chunk 1024 and 256 row by row? | none | 180 / 60 |
| `BO-09-dx-c256-b` | U7 / R0 | teacher-forced scores of the S1-09 forced stream at chunk 256, no drafting (S1-06 scoring path), repeat b | is the forced-stream score bitwise repeatable at one chunk size, and how far apart are chunk 1024 and 256 row by row? | none | 180 / 60 |
| `BO-06-w3` | U7 / R0 | the same scores at verification width 3 (speculative-window arithmetic) against width 1 | does the width-3 verification arithmetic score the same stream differently from the supported width-1 scorer (S1-06 corrected: scoring vs verification correctness)? | none | 180 / 60 |
| `BO-09-nsys-c1024` | U7 / R0 | node-level Nsight Systems trace of the 1,052-token prefill at chunk 1024 (real kernel families, not the startup label) | which kernel families (MMQ, cuBLASLt algorithms, GDN chunk, hc, QSA) actually run, and do the two chunk sizes dispatch different families? | none | 300 / 100 |
| `BO-09-nsys-c256` | U7 / R0 | node-level Nsight Systems trace of the 1,052-token prefill at chunk 256 (real kernel families, not the startup label) | which kernel families (MMQ, cuBLASLt algorithms, GDN chunk, hc, QSA) actually run, and do the two chunk sizes dispatch different families? | none | 300 / 100 |
| `BO-PF-32K` | U7 / R0 | prefill chunk sweep 256/1024/2048/4096/8192/16384 on two different cold 32K prompts (fresh process per run: no prefix reuse), NVFP4 KV, speculation off | which chunk is fastest at 32K, does native FP4 prefill engage on UP07-R0D, and do the generated ids stay equal to the chunk-256 control? | none | 900 / 300 |
| `BO-PF-nsys-c256` | U7 / R0 | node-level trace of the 32K prefill at chunk 256 | which prefill kernel families run (MMQ, tensor-core dense, FP4 MMA), and where does chunk 4096 spend its time? | none | 360 / 120 |
| `BO-PF-nsys-c4096` | U7 / R0 | node-level trace of the 32K prefill at chunk 4096 | which prefill kernel families run (MMQ, tensor-core dense, FP4 MMA), and where does chunk 4096 spend its time? | none | 360 / 120 |
| `BO-PF-rep` | U7 / R0 | repeat of the promising chunks (4096 and 8192, FLIGHTCHECK E-A) with the 256 control, two runs each on both prompts | are the chunk-4096/8192 rates reproducible within run-to-run noise and numerically stable (ids equal across repeats)? | none | 900 / 300 |
| `BO-PF-128K` | U7 / R0 | 128K cold prefill at chunks 1024/4096/8192/16384 where memory and the 32K result permit (min free VRAM recorded) | does 128K fit in 32 GiB with NVFP4 KV and resident experts, and does the best 32K chunk scale? | BO-PF-32K | 600 / 200 |

**Window 2** (`foxfire-breakout-w2-v1`)

| Experiment | Engine / pack | Purpose | Decisive question | Depends on | Timeout / est. s |
|---|---|---|---|---|---:|
| `BO-MS-u7` | U7 / R0 | NVFP4 + FP32 indexer allocation at 8K/32K/64K/128K allocated context, plus --mtp-window 8192 (issue 1798) at 64K and 128K, UP07-R0D, MTP loaded | what are the measured NVFP4 KV and drafter-KV slopes in bytes per position, and does --mtp-window bound the drafter KV without --kv-resident? | none | 400 / 133 |
| `BO-MS-hw` | HW / R0 | NVFP4 + FP8 indexer (--indexer-fp8, UP07-HAWKEYE) allocation at 8K/32K/64K/128K allocated context | how many bytes per position does the FP8 indexer save at NVFP4, measured, and what six-agent context does the card hold? | none | 300 / 100 |
| `BO-11-prefix` | U7 / R0 | S1-11 corrected: identical 4K and 8K system prefixes, different questions, chat API, fixed reasoning_effort none, prompt-cache-root 2048 | are same-conversation continuation, cross-conversation shared-prefix reuse (>= 1,024-token head), parked restoration and API cached_tokens reporting each healthy? | none | 600 / 200 |
| `BO-04-cut` | U7 / R0 | S1-04 `cut=` evidence through the supported serve-stdin path instead of generate mode | does the current engine report `cut=` for a plain ids prompt (missing instrumentation is recorded, never a numerical failure)? | none | 180 / 60 |
| `BO-GL-u7-nvfp4-n1` | U7 / R0 | 1-session NVFP4 control (U7) | what is the single-stream NVFP4 server decode rate at this context? | none | 420 / 140 |
| `BO-GL-u7-nvfp4-n2` | U7 / R0 | 2-session unpatched NVFP4 (U7, slots take turns) | does aggregate decode collapse with two NVFP4 sessions on the baseline? | none | 420 / 140 |
| `BO-GL-ba-nvfp4-n2` | BA / R0 | 2-session patched NVFP4 (UP07-BATCH-A, PR 1554 rotated 4-bit batch windows) | does BATCH-A recover the 2-session aggregate rate, with the same prompts, seed and --max-running? | none | 420 / 140 |
| `BO-GL-u7-int8-n2` | U7 / R0 | 2-session INT8 packed control (U7: int8 has batch kernels at the baseline) | what does packed 2-session decode give without any patch, as the ceiling BATCH-A should approach? | none | 420 / 140 |
| `BO-GL-parity-ba-n2` | BA / R0 | segmented batch attention parity on the real model: every session's windows alone vs in company, bitwise (BATCH-A, NVFP4, 2 sessions, spec windows 4) | is BATCH-A's NVFP4 batch window bitwise equal to the same windows run alone? | none | 300 / 100 |
| `BO-GL-parity-u7-fp16-n2` | U7 / R0 | the same check on the baseline's own packed path (FP16 resident), as the control that the check detects a packed path | does the engine's own check pass on a packed baseline path (so a BATCH-A pass is not vacuous)? | none | 300 / 100 |
| `BO-GL-iso-ba` | BA / R0 | sequence isolation and speculative rollback on BATCH-A: six simultaneous sessions, slot reuse after a solo decode, natural draft rejection, each against its solo run | does any session's output change when it shares a batch window with others, or after a rejected draft? | none | 600 / 200 |
| `BO-GL-ba-nvfp4-n4` | BA / R0 | 4-session patched NVFP4 (conditional: BO-GL-promise) | does the BATCH-A aggregate rate keep scaling at 4 sessions? | BO-GL-promise | 480 / 160 |
| `BO-GL-ba-nvfp4-n6` | BA / R0 | 6-session patched NVFP4 (conditional: BO-GL-promise) | does the BATCH-A aggregate rate keep scaling at 6 sessions? | BO-GL-promise | 480 / 160 |

| `BO-GL-promise` | CPU | Conditional rule: BATCH-A 2-session aggregate server decode rate >= 60% of the INT8 packed ceiling and above the unpatched NVFP4 result | Is BATCH-A promising enough to spend 4 and 6 sessions? | `BO-GL-ba-nvfp4-n2`, `BO-GL-u7-int8-n2`, `BO-GL-u7-nvfp4-n2` | 10 / 3 |

`BO-GL-ba-nvfp4-n4` and `-n6` run only when `BO-GL-promise` is `pass`; on `not_promising` the guard skips them (`dependency_failed`) and the plan goes on.

What the cells record: effective argv and chunk, engine log lines (kernel path, expert cache, loans, residency), per-cell minimum free VRAM (floor 1,024 MiB), kernel families from node-level nsys traces, ids and dump comparisons between arms, server decode rate, reconciled rate, request wall time and generated tokens (canonical `throughput_accounting`), configured versus occupied context. After W2, `breakout_validate.py capacity` (CPU) turns the measured NVFP4 slopes of `BO-MS-u7` and `BO-MS-hw` into the feasible six-agent context with the Stage 1 card constants (no FP16 inference). GRIDLOCK cells hold the context (16,384), seed, prompts and `--max-running 6` constant, so the pool size is not a confound between U7 and BATCH-A. Not requested: MTP1207 A/B (no candidate pack yet), batched DFlash2 proposal logging (deferred), the #1798 patch, a HAWKEYE2 build, R0-MODERN (reasons in the findings).

## Dependencies
Only two: `BO-PF-128K` after `BO-PF-32K` (the guard reads the verdict the earlier layer's gate writes) and `BO-GL-ba-nvfp4-n4/-n6` after `BO-GL-promise`. No GRIDLOCK, memory or prefill cell waits for any S1-09 cell. A failed cell never stops the plan; `gate-final` exits 1 only when a verdict is `fail` (missing or malformed evidence, engine identity, non-zero engine exit), never for a measurement.

## Identities
| | |
|---|---|
| U7 (baseline, unchanged) | `/nix/store/fhkrmwkxf1kj0zshy147xvfixynvvmg5-basalt-qwen4-up07-r0d-0.7.0`, bin `8ca943963fa98714...`, closure manifest `results/phoenix/ignition/u7-closure-manifest.txt` |
| BA (rebuilt once from drv `c7wvaqij`, compile-only, gremlin-1, sm_120) | `/nix/store/g4bxvj3bkaqc2b7m2hhn090jh9b8lji3-basalt-qwen4-up07-batch-a-0.7.0`, bin `12e78e2b2dca11b6836c6b6623108d2f4259708b1db0f7953180666f3b15650b`. The pre-rename build `ff5222a9` and G1 `96fd4b16` were garbage collected; this is the new identity. |
| HW (existing build) | `/nix/store/nx62wji9bbyf0yr3ib97xfkpgpdixb8a-basalt-qwen4-up07-hawkeye-0.7.0`, bin `d6c2bf3f4a3c1bc0...` (hash re-verified on gremlin-1). Known applicable defect for the pooled six-agent path: `BREAKOUT_FINDINGS.md` section 5. |
| Packs | R0 `6dd4272a...` in `/var/lib/foxfire/packs`, read only. R0, R0D and every original artifact are untouched; no weights are substituted anywhere. |
| Engine transfer | `.agents/tasks/foxfire-breakout/engine-export/ba-hw-delta.nix-export`, sha256 `472b86061053fe68b247ea350170f49529227b72c9e7dbdea38fa4f4da279113` (the two engine outputs; the rest of both closures is the U7 closure esnixi already holds). Closure manifests `results/phoenix/breakout/{ba,hw}-closure-manifest.txt`; CLI tables `results/wildfire/cli-options/engine-{BA,HW}.json`. |
| Manifest | `results/phoenix/breakout/frozen/breakout-frozen-plans.json`, sha256 `7ccc4309143e4389e964c07f21407fbe2b5962210665cd1063e5a46c9e491a62` (precomputed, `host_frozen` false) |
| W1 plan | `recipes/foxfire/phoenix/foxfire-breakout-w1-v1.yaml`, spec sha256 `4a84d1a1b25e6212225c5ab7ab6ba8018191ab480e78842279c1b2cc1e48d70b`; precomputed plan sha256 `f7c7766d47679d55bd94536fca277edf04181b46ad700441d49e33b3da216335`; host-frozen plan sha256 **to be finalized at the freeze step**; authorization step `gpu:foxfire-breakout-w1-v1` |
| W2 plan | `recipes/foxfire/phoenix/foxfire-breakout-w2-v1.yaml`, spec sha256 `dfa999d7a7efb9c10ed87dd43c74dc0f216caf663d591e81f341d31f82b2f155`; precomputed plan sha256 `8e539f329c71aa4dde9f442adc922b357a71683da8d627712f894e3ed8488556`; host-frozen plan sha256 **to be finalized at the freeze step**; authorization step `gpu:foxfire-breakout-w2-v1` |

The precomputed plan hashes are computed without reading host inputs and are not authorizable. The host-frozen plan hashes and the host manifest hash are bound by the freeze step, which has not run; the owner authorizes those, not these.

## Runtime and caps
| | W1 | W2 | Total |
|---|---:|---:|---:|
| Steps | 19 | 23 | 42 |
| Sum of step timeouts (worst case) | 5,280 s | 5,450 s | 10,730 s |
| Controller admission (timeouts + monitoring) | 5547 s | 5708 s | 11255 s |
| Restoration reserve / start margin | 210 s / 30 s | 210 s / 30 s | |
| **Window cap (absolute outage limit)** | **5800 s** | **6000 s** | **11800 s (3 h 17 min)** |
| Expected active time (my per-run estimate, not measured: 25 s engine load per run, 6 s per 32K prefill, 512-token bursts) | about 35 min | about 26 min | about 1 h 1 min plus two restorations |

Stage 1 windows used 1% to 26% of their caps (W3 v6: 199 s outage against a 4,200 s cap), so the expected figure is the planning number and the caps are the safety bound. The 210 s reserve and the 30 s start margin are inside every cap.

## CPU verification done (no GPU)
- Generated through the certified path (`tools/phoenix/gen_breakout.py` via `gen_wildfire2_campaign.make_group`: CLI conformance against the U7, BA and HW tables, admission, caps); `gen_breakout.py --check` is current.
- Stub certification with the existing harness (`tests/phoenix/breakout_certify.py`, `results/phoenix/breakout/certification.json`): positive run of both windows through the real controller, memory monitor, release check, harness, guard, gate and summary steps: W1 19 of 19 and W2 23 of 23 steps rc 0, all 27 launching cells ran with their measure line and carry verdict `recorded` and qualification UNQUALIFIED (none `pass`), both summaries pass, release verified, admission at start with 35 s to 82 s of slack over the 30 s margin (start lag 0 s and 7 s). Seven targeted negatives, all caught: a hung prefill cell is killed and only its 128K dependent skipped; a deleted dump, a wrong engine sha256 and an unreadable nsys export each make the validator FAIL the cell; a non-promising BATCH-A result skips the conditional 4/6-session cells; a missing `cut=` is recorded as blocked evidence; a routing-stage divergence is named as such. Every number is synthetic stub output (see the substitutions list in the file); it certifies orchestration and the validation path, not a model or an engine.
- Targeted tests: `tests/phoenix/test_breakout.py` (12 passed), plus the suites that touch changed code (`test_stage1_validate.py`, `tests/wildfire/test_server_regress.py`, `test_spec_report.py`, `test_throughput_accounting.py`: 70 passed). The full suites are the next step's.

## Before the window (separate steps, not done here)
1. Freeze: stage the repo tree and the BA and HW engine outputs on esnixi (import the export, verify NAR hashes against the closure manifests, no persistent NixOS or flake change), double-freeze both plans, bind the host plan and manifest hashes into the identity table above, then the owner issues the two scoped authorizations.
2. Read-only host checks as before: production identity `d1d79869788401f4`, free capacity, the ledger `vllm:vllm 0640` untouched (no recursive chown or chmod).
