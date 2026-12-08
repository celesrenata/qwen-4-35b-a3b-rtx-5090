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

**Amendment 2026-12-08 (W2 regenerated):** HW is now HAWKEYE2, store `/nix/store/f684c4asqqcb8cfsmi0j92xniqwz81i6-basalt-qwen4-up07-hawkeye2-0.7.0`, bin `dda21214b154f6be...`, drv `8z24k3qy...`. The "known applicable defect" above was a wrong premise: patch 0040 already carried the four #1739 follow-up commits, so the old HAWKEYE `d6c2bf3f` had them too (see `BREAKOUT_FINDINGS.md` section 5, correction). W2 adds `BO-MS-hw-fp32` (same binary, FP32 indexer), `BO-MS-hw-pool` (1/2/4-slot allocation probe), `BO-PF-128K` with its gate-B2 and an `import-BO-PF-32K` step (W1 recorded BO-PF-32K, then its gate-B timeout stopped the plan), gate timeouts raised (W1 gate-B needed 42.5 s against a frozen 10 s), and drops the conditional 4/6-session cells and `BO-GL-promise` to keep the unchanged 6,000 s cap.
| Packs | R0 `6dd4272a...` in `/var/lib/foxfire/packs`, read only. R0, R0D and every original artifact are untouched; no weights are substituted anywhere. |
| Engine transfer | `.agents/tasks/foxfire-breakout/engine-export/ba-hw-delta.nix-export`, sha256 `472b86061053fe68b247ea350170f49529227b72c9e7dbdea38fa4f4da279113` (the two engine outputs; the rest of both closures is the U7 closure esnixi already holds). Closure manifests `results/phoenix/breakout/{ba,hw}-closure-manifest.txt`; CLI tables `results/wildfire/cli-options/engine-{BA,HW}.json`. |
| Manifest | host-frozen `/var/lib/foxfire/stage/bo-host-frozen-plans.json` (copy `results/phoenix/breakout/host/breakout-host-frozen-plans.json`), sha256 **`cec5ae1e7c39b83fe9abde3b30c53e32aa46f56a103efbda9200d1ae700e3773`**, `host_frozen` true, two freezes as vllm byte-identical (55 s and 56 s), `stage1_contracts` 0 violations. CPU manifest `results/phoenix/breakout/frozen/breakout-frozen-plans.json` sha256 `f203586ac3988d8cf62e189e6655cf1b69cdc13029520773187ac451a0500d6a` (precomputed, `host_frozen` false). Superseded and not authorizable: the v1 freeze of ce4ef89 (manifest `3cdac087...`, `results/phoenix/breakout/host/superseded-v1/`). |
| W1 plan | `recipes/foxfire/phoenix/foxfire-breakout-w1-v1.yaml`, spec sha256 `2c77be7b4f6007e812d81b620596f4ef586fb3214e2c2ea539e3f41efbea62af`; precomputed plan sha256 `13b4506a3b60c454548f7a214f7237829ebbfea210c249d64fb76b9e96f1c515`; host-frozen plan sha256 **`f01b059ea22d6432fe53f4ebb4a32ee941fdc6f28b827a279bbcfad45aeac87c`**; authorization step `gpu:foxfire-breakout-w1-v1` |
| W2 plan | `recipes/foxfire/phoenix/foxfire-breakout-w2-v1.yaml`, spec sha256 `c835e2ac8eebed099d984ef205c12bbb85395c711d0418649ff095aac77c2f7f`; precomputed plan sha256 `02256291828558d05dd5473b0d0a700ff365ccad995f749be117a265fa08de8d`; host-frozen plan sha256 **`07825ea78ece3d6b4c9d633705319c36abb506f8d086a9031543777763cd2eeb`**; authorization step `gpu:foxfire-breakout-w2-v1` |

The precomputed plan hashes are computed without reading host inputs and are not authorizable. The host-frozen plan hashes and the host manifest hash above were bound by the freeze step (`results/phoenix/breakout/host/host-staging.json`); the owner authorizes those, not the precomputed ones. Nothing is authorized, recorded or consumed.

## Runtime and caps
| | W1 | W2 | Total |
|---|---:|---:|---:|
| Steps | 19 | 23 | 42 |
| Sum of step timeouts (worst case) | 5,280 s | 5,450 s | 10,730 s |
| Controller admission (timeouts + monitoring) | 5547 s | 5708 s | 11255 s |
| Restoration reserve / start margin | 210 s / 30 s | 210 s / 30 s | |
| **Window cap (absolute outage limit)** | **5800 s** | **6000 s** | **11800 s (3 h 17 min)** |
| Per-window estimate (host manifest `expected_s`, not measured: sum of the cell estimates plus freeze and overhead) | 2,028 s (33.8 min) | 2,069 s (34.5 min) | 4,097 s (68.3 min) plus two restorations |

Stage 1 windows used 1% to 26% of their caps (W3 v6: 199 s outage against a 4,200 s cap), so the expected figure is the planning number and the caps are the safety bound. The 210 s reserve and the 30 s start margin are inside every cap.

## CPU verification done (no GPU)
- Generated through the certified path (`tools/phoenix/gen_breakout.py` via `gen_wildfire2_campaign.make_group`: CLI conformance against the U7, BA and HW tables, admission, caps); `gen_breakout.py --check` is current.
- Stub certification with the existing harness (`tests/phoenix/breakout_certify.py`, `results/phoenix/breakout/certification.json`): positive run of both windows through the real controller, memory monitor, release check, harness, guard, gate and summary steps: W1 19 of 19 and W2 23 of 23 steps rc 0, all 27 launching cells ran with their measure line and carry verdict `recorded` and qualification UNQUALIFIED (none `pass`), both summaries pass, release verified, admission at start with 35 s to 82 s of slack over the 30 s margin (start lag 0 s and 7 s). Seven targeted negatives, all caught: a hung prefill cell is killed and only its 128K dependent skipped; a deleted dump, a wrong engine sha256 and an unreadable nsys export each make the validator FAIL the cell; a non-promising BATCH-A result skips the conditional 4/6-session cells; a missing `cut=` is recorded as blocked evidence; a routing-stage divergence is named as such. Every number is synthetic stub output (see the substitutions list in the file); it certifies orchestration and the validation path, not a model or an engine.
- Targeted tests at 5975e08: `test_breakout.py`, `test_stage1_validate.py`, `test_server_regress.py`, `test_spec_report.py`, `test_throughput_accounting.py`: 83 passed; `breakout_certify.py` rerun exit 0 (all_ok True).

## Host freeze and preflight (esnixi, done; nothing authorized, no GPU use)
Record: `results/phoenix/breakout/host/host-staging.json`, logs beside it.
- Staged commit `5975e0816dc7127104441625744612a4fcd188c0`: `git archive` twice byte-identical, sha256 `9a1ee017ca518dfdd39c1c7fd8f9b671f7fda2ae58c2cba3459eb8494542ac81`; tree `/var/lib/foxfire/phoenix/breakout-v2/tree` (new path, root:vllm 0750/0640, 2,613 files), tree sha256 `73e246eba2cc26f91f1c288b46f5edb5a15bf0f0e20c6753fe8bc54528659a27`; ledger symlinked to the authoritative ledger. Later commits change only docs and host records, none a plan input.
- Campaign environment `/var/lib/foxfire/stage/bo-campaign.env` sha256 `7cff125bcb92efa03ccf2ba2f4441091765559bb250d777e894aa91bce3e7019` (new file; `ph-campaign.env` untouched).
- Engines: the export was imported with `nix-store --import` (store paths only, no NixOS or flake change). BA bin `12e78e2b...` and HW bin `d6c2bf3f...` match; `nix-store --verify-path` rc 0 for both; `nix path-info` narHash and narSize equal both closure manifests (18 of 18 paths each).
- Freeze: two runs as vllm, rc 0 and 0, byte-identical, manifest `cec5ae1e...`; plans W1 `f01b059e...`, W2 `07825ea7...`; `stage1_contracts` 0 violations.
- Preflight: `campaign.py validate` for W1 and W2 as vllm against the authoritative ledger fails only with "no unconsumed authorization for this experiment". `scan-experimental` rc 0. Ledger (inode 820033, vllm:vllm 0640, sha256 `76e65b1f...`) identical before and after; Inkling `inkling2-rtx.service` active, MainPID 4160704 throughout; 0 authorizations recorded or consumed.
- Superseded: a first staging and freeze of ce4ef89 (`breakout-v1`, manifest `3cdac087...`) was replaced after the full suite showed ce4ef89 had edited bound inputs of earlier frozen plans (fixed in 5975e08). Its files stay on the host as `*.superseded-v1-*` / `.prev-v1-*` and in `results/phoenix/breakout/host/superseded-v1/`; they are not authorizable.
- Not done: the production-impacting `qwen4-campaign-v2.sh run` cap check; no breakout window wrapper scripts were rendered (the owner step arms and authorizes through the existing launcher with `--max-window` 5800 and 6000).
## CPU regression suites (5975e08)
- Full pytest (`tests -m "not gpu and not realweights"`, hash-pinned fixture overlay plus `work/` and `third_party/` links): exit 1, 1 failed, 2,054 passed, 4 skipped, 56 deselected (1,200 s). The one failure is `test_gridlock_critical_path.py::test_index_copy_is_under_tmp_only...`, the known `/tmp` location artefact (IGNITION ledger). It fails the same way at a115db6 and is not a regression.
- `tests/deploy/test_campaign.sh`: exit 0 (33 passed). `tests/deploy/test_window.sh`: exit 0 (54 passed).
- The first full run on ce4ef89 found 11 genuine regressions: ce4ef89 had edited bound inputs of earlier frozen plans. 5975e08 fixes them; see `BREAKOUT_FINDINGS.md` section 10.
## Before the window
1. Owner issues the two scoped authorizations for the host-frozen plan hashes above (`gpu:foxfire-breakout-w1-v1`, `gpu:foxfire-breakout-w2-v1`). The freeze, engine import and tree staging are done.
2. Read-only host checks as before: production identity `d1d79869788401f4`, free capacity, the ledger `vllm:vllm 0640` untouched (no recursive chown or chmod).
