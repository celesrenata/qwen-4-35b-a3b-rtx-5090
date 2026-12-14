# FOXFIRE CONVERGENCE: GPU execution request
**Status: NOT AUTHORIZED.** Nothing here is an authorization; none is recorded or consumed. CPU preparation only: no GPU ran, Inkling was not stopped, nothing was promoted or pushed. Directive: `.agents/tasks/foxfire-convergence2/directive.md`. Findings behind the cells: `CONVERGENCE_PREP_FINDINGS.md`. Integrated candidate (section 6, plan only): `CONVERGENCE_INTEGRATED_BUILD_PLAN.md`.
All results will be **diagnostic and UNQUALIFIED**. BREAKOUT's verdicts are accepted with their limits; S1-09 stays SUSPECT until evidence justifies another. Each window is independently authorizable, runs under the failure-tolerant guard, and restores Inkling through the existing window machinery (reserve 210 s).

## Decision requested
Authorize any of the five windows below, each for its own host plan hash. Suggested order: W1 (MTP1207, the owner's priority), W5, W2, W3, W4. A window's memory gate reads only that window's own earlier cell. Total if all run: caps 17100 s, expected about 40 % of that from BREAKOUT's measured cell times (a GL cell took 28 s at 16K) — the caps are the controller's worst-case admission, not predictions.

## Windows
| Window | What | Plan id | Host plan sha256 | Spec sha256 | Steps | Estimate / admission / cap |
|---|---|---|---|---|---:|---|
| W1 | MTP1207 old versus new drafter (first) | `foxfire-convergence-w1-v1` | `1fcb1a673a1933a1e471b69778e800dcc122e4104c9f0d8b99c40cef6fd0d4b0` | `b244a0547750aba7` | 8 | 1260 / 1428 / **1700** s |
| W2 | GRIDLOCK occupied-context scaling (native decode) | `foxfire-convergence-w2-v1` | `34b54178dc3be2985f1a001276c24cdd32e69644482aa85b75b3a2ea79c455d2` | `a77bbb2ad954c1b4` | 16 | 3725 / 3893 / **4200** s |
| W3 | GRIDLOCK speculation, 128K, packed-kernel trace, discriminating batch check | `foxfire-convergence-w3-v1` | `db489237046f20c830f741cf428e592569192aa881362d905cf0f6b1734685a3` | `ee0d63f7226ecb82` | 21 | 3375 / 3543 / **3800** s |
| W4 | S1-09 numerical investigation | `foxfire-convergence-w4-v1` | `ec8ea218d8a1d8c53ba5a805c9493032686183882e020cabcadea5a2dacafeee` | `b39f3875e48e0238` | 11 | 1760 / 1927 / **2200** s |
| W5 | HAWKEYE2 pooled memory and retrieval, GPU tests, bounded MTP cache (#1798) | `foxfire-convergence-w5-v1` | `1535d59acdb8d2b37e0d8635e3f58bb1a820922b4ddd5b269dc2e614a46df27b` | `4ed1b1d61c8979a0` | 33 | 4785 / 4953 / **5200** s |

Host manifest sha256 `abd1d917707662e1e0f782b4c39e7f83bfc82d201ca4f5075330c156fcaf7996` (isolated staging `/var/lib/foxfire/phoenix/convergence-v4`, frozen twice, byte-identical: True; code 56f5d76 (branch phoenix-convergence2), git archive sha256 8d2dc5c32a297ba1f729... (twice byte-identical)). Host preflight: `campaign.py validate` fails for each window only on `no unconsumed authorization`; stage1 contracts 0 violations; restoration scan-experimental rc 0.

## Engines and packs (all built by nix on gremlin-1/4, GC-rooted under /home/celes/gcroots-convergence2; compile-only)
| Key | Build | bin/basalt sha256 | Store path |
|---|---|---|---|
| U7 | UP07-R0D (upstream a8c99e07 + series.up07-r0d), CUDA 13.3, B6 rebuild: the unchanged baseline | `8ca943963fa98714` | `fhkrmwkxf1kj0zshy147xvfixynvvmg5-basalt-qwen4-up07-r0d-0.7.0` |
| BA | UP07-BATCH-A (U7 + PR 1554 e6fc1468 as patch 0031), rebuilt once from the renamed drv c7wvaqij (the pre-rename build ff5222a9 was  | `12e78e2b2dca11b6` | `g4bxvj3bkaqc2b7m2hhn090jh9b8lji3-basalt-qwen4-up07-batch-a-0` |
| HW | UP07-HAWKEYE2 (U7 + PR 1739 --indexer-fp8 as patch 0040 + docs-only patch 0041, branch ascension-hawkeye2 b20e4d3); replaces UP07- | `dda21214b154f6be` | `f684c4asqqcb8cfsmi0j92xniqwz81i6-basalt-qwen4-up07-hawkeye2-` |
| MW | UP07-MTPWIN: U7 + patch 0051 (#1798 repair), CUDA 13.5 120-real via mkCandidate | `e9a024966f577659` | `nngynm0k12hbx8342mkg87yd52l7lycf-basalt-qwen4-up07-mtpwin-c1` |
| XH | UP07-E2E: U7 + patch 0008 (expert reference harness), CUDA 13.3 to match U7 | `3264ab69b1ac5f2f` | `dfhh5srwic0k7q1apc5fi18nvwwis0xn-basalt-qwen4-up07-e2e-0.7.0` |
| GT | UP07-HAWKEYE2-GPU-TESTS: the HAWKEYE2 source with conversation_snapshot_test and qsa_scores_parity installed, CUDA 13.3 to match H | `2fe8e3c940281c7b` | `x65m6v2jxfdv6r9gq42hjjzkss9d2n7k-basalt-qwen4-up07-hawkeye2-` |
| BK | UP07-BCK: BATCH-A + upstream batch check 0052-0054, CUDA 13.5 120-real via mkCandidate | `a4898fbcb593bc0e` | `yxyn2wk3j2caq9mf5f713700mh2y2x5d-basalt-qwen4-up07-bck-0.7.0` |
| BF | UP07-BCF: BATCH-A + 0052-0054 + commit-settle fix 0055 (PR #1838), CUDA 13.5 120-real via mkCandidate | `0833882ff88af86d` | `wyl4xil6qkf6yii3qp2f0fx9jz77193w-basalt-qwen4-up07-bcf-0.7.0` |

Packs: R0 (unchanged, `FOXFIRE_PACK`); MTP1207 candidate `fa593c1366296a09`, 44,442,524,060 B at `/var/lib/foxfire/packs-candidates/qwen4-radixark-nvfp4-text.r0-mtp1207.basalt` (never overwrites R0 or R0D). R0D is not used.

## W1: MTP1207 old versus new drafter (first) (cap 1700 s)
- `CV-MTP-hc8` [U7, 180 s]: is MTP1207 a drafter-only change of R0 (is hc8 identical in every target-layer block)?
- `CV-MTP-old`, `CV-MTP-new` [U7/U7+M12, 840 s]: does the MTP1207 drafter accept more, commit more tokens per verification window, and cost less per committed token than R0's, at depth 2, 4 and 8?

## W2: GRIDLOCK occupied-context scaling (native decode) (cap 4200 s)
- `CV-GL-ba-16k`, `CV-GL-u7-16k`, `CV-GL-u7i-16k` [BA/U7, 1080 s]: what are the aggregate, per-session and whole-request decode rates, TTFT and fairness at an occupied 16K context for 1, 2, 4 and 6 simultaneous sessions?
- `CV-GL-ba-64k-lo`, `CV-GL-u7-64k-lo`, `CV-GL-u7i-64k-lo` [BA/U7, 900 s]: does the aggregate rate and TTFT at an occupied 64K context keep the 16K ordering (BATCH-A against U7 against INT8) at 1 and 2 sessions?
- `CV-GL-ba-64k-hi`, `CV-GL-u7-64k-hi`, `CV-GL-u7i-64k-hi` [BA/U7, 1440 s]: do 4 and 6 simultaneous 64K sessions fit with the reserve, and what do they deliver?

## W3: GRIDLOCK speculation, 128K, packed-kernel trace, discriminating batch check (cap 3800 s)
- `CV-GL-spec-ba-16k` [BA, 420 s]: does MTP 2 add to the batched NVFP4 rate at an occupied 16K context, and how does it compare with the same arm on U7?
- `CV-GL-spec-ba-64k-hi` [BA, 540 s]: does MTP 2 pay at 4 and 6 simultaneous 64K sessions, and how much VRAM is left?
- `CV-GL-nsys-ba-n2` [BA, 420 s]: do the segment-table (packed) kernels actually run with 2 sessions: which kernel families execute, and does the trace overlap the 2 sessions' decode?
- `CV-GL-nsys-ba-n6` [BA, 480 s]: do the packed kernels run with 6 sessions, and does the family set differ from 2 sessions?
- `CV-GL-chk-bk-nvfp4-n2`, `CV-GL-chk-bf-nvfp4-n2`, `CV-GL-chk-bk-fp16-n2`, `CV-GL-chk-bf-fp16-n2`, `CV-GL-chk-bf-nvfp4-n4` [BF/BK, 600 s]: do windows differ because the batch kernels differ, because a window is not repeatable alone, or because a pending commit lands after the slot reset (compare BK with BF and the NVFP4 with the FP16 control)?
- `CV-GL-128k-ba` [BA, 360 s] (conditional): does the promising configuration scale to 128K, and what are the rates, TTFT and free VRAM?

## W4: S1-09 numerical investigation (cap 2200 s)
- `CV-S109-e2e-L20` [XH, 300 s]: which path is closer to the float64 reference (MMQ or native FP4), by how much, and does the error of a path depend on the token count M (the chunk size) when the kernel family is held fixed?
- `CV-S109-state` [U7, 240 s]: is the state at the end of the prompt chunk-size dependent, and does it split by kernel family (256 against 1024 and 8192) or by chunk size within the native family (1024 against 8192)?
- `CV-S109-dx-c8192-a` [U7, 180 s]: how far is chunk 8192 from chunk 256 and from chunk 1024, row by row, and is it bitwise repeatable?
- `CV-S109-dx-c8192-b` [U7, 180 s]: is the chunk-8192 forced-stream score bitwise repeatable?
- `CV-S109-routing` [U7, 600 s]: are the routed expert ids of the prompt identical across chunk sizes (routing divergence ruled in or out), and is the dump non-empty on this path?

## W5: HAWKEYE2 pooled memory and retrieval, GPU tests, bounded MTP cache (#1798) (cap 5200 s)
- `CV-HW-conversation-snapshot-test`, `CV-HW-qsa-scores-parity` [GT, 240 s]: does the test pass on the 5090 (exit 0; exit 77 is a skip and is recorded as not run)?
- `CV-HW-pool-fp32` [HW, 240 s]: what does the engine allocate for the first slot and for each further slot, with the FP32 indexer?
- `CV-HW-pool-fp8` [HW, 240 s]: how much of the per-slot allocation does the FP8 indexer save in serve mode (the pooled allocation of patch 0040)?
- `CV-HW-occ-fp32-64k`, `CV-HW-occ-fp8-64k` [HW, 720 s]: how many simultaneous 64K sessions fit with this indexer, and what does the FP8 saving buy?
- `CV-HW-snapshot` [HW, 360 s]: is a restored or shared state with the FP8 indexer bitwise the state of the solo run (snapshot restoration and session isolation)?
- `CV-MW-mem` [MW, 240 s]: does the repaired engine bound the drafter KV (bytes per window) without streaming, and how large is the saving at 64K and 128K?
- `CV-MS-u7-c133` [U7, 180 s]: is the 13.5 build's allocation at 64K and 128K byte-identical to 13.3's (the memory line the CUDA comparison could not evaluate)?
- `CV-MW-accept` [MW, 360 s]: does a bounded draft window change the committed output (it must not) and what does it cost in acceptance?
- `CV-MW-rollback` [MW, 300 s]: does a rejected draft or a reused slot change any output when the drafter holds only a 2K ring?
- `CV-HW-ret-fp32-64k`, `CV-HW-ret-fp8-64k`, `CV-HW-ret-fp32-128k`, `CV-HW-ret-fp8-128k`, `CV-HW-ret-fp32-256k`, `CV-HW-ret-fp8-256k` [HW, 1260 s] (conditional): does the FP8 indexer retrieve where the FP32 indexer does at this context (#1739 is on hold for FP8 retrieval failures at 512K and about 1M; FP32 passed 6 of 6, FP8 2 of 6)?

## Why W1 first
The official Basalt pack reports conversation 460 to 529, structured 636 to 1,052 and prose 399 to 437 tok/s with the MTP1207 weights. W1 tests our already assembled pack (no rebuild) against R0 on one engine, one prompt set and one setting per depth.

## Dependencies and honest limits
- Conditional cells: W3's `CV-GL-128k-ba` runs only when `CV-GL-mem128` (a CPU step reading `CV-GL-spec-ba-64k-hi` of the same run) saw six 64K sessions with at least 2,048 MiB free; W5's two 256K retrieval cells run only when `CV-HW-mem256` saw `CV-HW-ret-fp32-128k` complete with at least 3,584 MiB free. Otherwise they are recorded `dependency_failed`.
- W1 needs the MTP1207 pack on esnixi: staged and hash-verified (sha256 fa593c13..., 44,442,524,060 B, root:vllm 0440) at the path above; `CV-MTP-hc8` repeats the target-side comparison against R0 in the window (done once already on esnixi, CPU: 8 MTP entries differ, none in a target entry).
- W3's batch-check cells compare two separately identified CUDA 13.5 test engines: BK (upstream check redesign `55a02423`, control pass `849cf6fb`, test `a7f8843d`) and BF (BK plus PR #1838's `2ffca39c`, settle the pending commit before a prompt read zeroes the slot). BATCH-A's serving engine is unchanged.
- #1739 is on hold upstream for FP8 retrieval failures at 512K and about 1M: W5 measures FP32 against FP8 at 64K, 128K and 256K on one binary; FP32 stays the fallback and the integrated plan does not assume FP8.
- The float64 comparison of W4's expert harness runs after the window on the Gremlins (`convergence_e2e_report.py`); the window records the engine outputs and activations.
- Per-layer residual or KV dumps would need an engine patch and are not requested; S1-09 evidence is final-state vectors at the failing prompt, forced-stream scores, the expert-level reference and routing through the CPU pool.
- `CV-HW-*` GPU tests come from a new test-only build of the HAWKEYE2 source (the cpu-tests output never installed them); HAWKEYE2's engine is unchanged and not rebuilt.
- XH and GT are CUDA 13.3 builds on purpose: they test the existing 13.3 engines (U7, HAWKEYE2) on the same compiled kernels (13.3 and 13.5 were bitwise identical in the comparison). MW (#1798 repair), BK and BF are new and CUDA 13.5 `120-real` through mkCandidate. A 13.3 build of MW from before the toolchain decision exists and is not used. `CV-MS-u7-c133` and the window-0 arms of `CV-MW-mem` give the 13.5-against-13.3 allocation comparison the CUDA window could not make.
- Output equality U7 versus BATCH-A uses the same prompts per agent index at every level; texts are compared with `convergence_validate.py outputs-compare`.

## Evidence of preparation
Stub certification (every cell of the five plans run through the real controller with stand-in engines): positive True, admission True, targeted negatives caught True (8 cases); `results/phoenix/convergence/certification.json` (synthetic numbers: orchestration and validation only). CPU tests: `tests/phoenix/test_convergence.py`, `tests/wildfire/test_gridlock_accounting.py`. Builds, hashes and commands: the commit message and `CONVERGENCE_PREP_FINDINGS.md`.

## Not in this request
W4 v2 (stage-boundary dumps for the TENSORFIRE S1-09 lead, CONVERGENCE_PREP_FINDINGS.md section 10) is the next freeze. Also not requested: another broad CPU qualification, promotion, Inkling replacement, a HAWKEYE rebuild, the integrated candidate (built after these measurements).
