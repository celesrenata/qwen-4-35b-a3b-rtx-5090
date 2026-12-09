# FOXFIRE CONVERGENCE: results (windows W1 to W5)

All numbers are DIAGNOSTIC and UNQUALIFIED. The five windows ran R0 as frozen on esnixi (RTX 5090). Nothing is promoted, Inkling was restored and verified after every window, and the Stage 1 verdicts (S1-06 fail, S1-09 fail/SUSPECT, S1-11 fail) stay as recorded. Labels: [M] measured in the evidence cited, [V] verified by reading source, [R] recomputed offline from raw evidence, [I] inferred.

Authority: `.agents/tasks/foxfire-convergence2/directive.md` with the owner decisions of the FOXFIRE PHOTON message (section 1: CONVERGENCE executes its five frozen windows on R0; no regeneration to switch packs). The analysis ran on the Mac (CPU only, 16 worker processes, SQLite index copies in `/tmp/cv2idx`, no GPU, no write to esnixi) with `tools/phoenix/convergence_results_analysis.py`; its output is `results/phoenix/convergence/convergence-analysis.json` (sha256 `a9eb1e97697b118bea4be5fab706946e70f85bb413f0cafea23e0ed9c9bdc692`).

## 0. Windows, status and what was not analysed

No window was SKIPPED or aborted: all five ran to the end of their plan and every restoration verdict is VERIFIED (13 of 13 checks, no start-limit-hit, NRestarts 0, power limit 575 W before and after). There is nothing to leave out of the analysis for that reason. Two plans ended with controller status `failed` at `gate-final`, which the frozen plan defines as exit 1 when any cell verdict is `fail` (missing or malformed evidence). Those are experimental failures of individual cells, recorded and not retried; the other cells of the same windows produced complete evidence and are analysed below.

| Window | Plan | Plan sha256 | auth_id | Outage s | Controller | Restoration |
|---|---|---|---|---:|---|---|
| W1 | `foxfire-convergence-w1-v1` | `1fcb1a673a1933a1e471b69778e800dcc122e4104c9f0d8b99c40cef6fd0d4b0` | `aa7781264c1d421490e34a82a658ab8d` | 325 | evidence_complete, rc 0, 316 s | VERIFIED 13/13 |
| W2 | `foxfire-convergence-w2-v1` | `34b54178dc3be2985f1a001276c24cdd32e69644482aa85b75b3a2ea79c455d2` | `ae1f4993ff2f4065abb7d8796aa06b93` | 1207 | evidence_complete, rc 0, 1,199 s | VERIFIED 13/13 |
| W3 | `foxfire-convergence-w3-v1` | `db489237046f20c830f741cf428e592569192aa881362d905cf0f6b1734685a3` | `b9c724c4ef694bf0b8f0cc71ff032dd9` | 677 | failed at gate-final (1 cell fail), rc 1, 669 s | VERIFIED 13/13 |
| W4 | `foxfire-convergence-w4-v1` | `ec8ea218d8a1d8c53ba5a805c9493032686183882e020cabcadea5a2dacafeee` | `0445e91e6208422c8d48d10aab3d0a42` | 96 | failed at gate-final (3 cell fails), rc 1, 87 s | VERIFIED 13/13 |
| W5 | `foxfire-convergence-w5-v1` | `1535d59acdb8d2b37e0d8635e3f58bb1a820922b4ddd5b269dc2e614a46df27b` | `1642c5314fe44423a86f11ac3ba96555` | 1269 | evidence_complete, rc 0, 1,262 s | VERIFIED 13/13 |

Not in any frozen window (so not analysed, and not a failure): TENSORFIRE stage-boundary cells (gate/up, SwiGLU, requantized intermediate, down output) and real S1-09 MoE-input capture (a W4 v2 freeze, left to the R0M-KV/attribution workflow); GRIDLOCK 128K for U7 and INT8 and BATCH-A speculation at 128K or at 64K with 1 to 2 sessions; any 256K measurement of the bounded drafter. W5 had a false start (no GPU effect, no authorization recorded, Inkling not stopped; `w5/host-stage/cv-w5-falsestart/`). Window W2 has no outage record file on the host; its 1,207 s was computed from the journal (stop 06:41:44, restored 07:01:49) per `W2-RESULT.md`.

Engine identities (all match the request; `bin_sha256` from the cell verdicts): U7 `8ca943963fa98714222b98fc0c8e514b99b30cb58d94ea4b788dc21846991297`, BA (BATCH-A) `12e78e2b2dca11b6836c6b6623108d2f4259708b1db0f7953180666f3b15650b`, BK `a4898fbcb593bc0ed66a880fffaa226ee11874c2a93d7243e5af0e861b692fdc`, BF `0833882ff88af86da16a5c05f0a220424ad5f4d591c6dbb4f515543c1da5a121`, HW (HAWKEYE2) `dda21214b154f6be8a1aaaddd9536341ba06d29f0cdfba7760be5bef06b546ae`, MW (bounded MTP window) `e9a024966f5776595eb52f5c548faf4e933a3abd02a4654c1d19f87678a8ee3f`, XH `3264ab69b1ac5f2fdd87c980022dfe236ca9c42e76dde446d53850a4f6d17d5c`, GT (GPU tests) `2fe8e3c940281c7b11da99d532330629c95d7fef7292f210b8b80295c0e4b86b`. Packs: R0 `6dd4272abd94d718be6436c9ebd5400fd3cc23f45afe9d4b64b940a0303f45aa` (44,442,523,556 B), MTP1207 candidate `fa593c1366296a09ea2da6ed4e88204ce690db321bc402bf13c95dd6327ed34f` (44,442,524,060 B).

## 1. Winning engine configurations (input to the R0M-KV bridge comparison)

"Winning" means best on its own CONVERGENCE measurement, on a single run per arm, diagnostic. Each row names the engine identity that measured it. The combined candidate (BATCH-A + bounded drafter + MTP1207, FP32 indexer) has NOT been built or measured as one engine; the plan in `CONVERGENCE_INTEGRATED_BUILD_PLAN.md` builds it next, and its series is decided by these results.

| # | Question | Winning configuration | Engine measured on | Evidence for the choice | Rejected |
|---|---|---|---|---|---|
| WC-1 | Multi-session decode, NVFP4 KV | **BATCH-A, `--kv nvfp4 --max-running 6`, native decode (`--spec 0`) at 4 to 6 sessions** | BA `12e78e2b` | 16K: 666 / 887 tok/s at 4 / 6 sessions against U7 NVFP4 330 / 74 and INT8 731 / 900. 64K: 627 / 820 against INT8 627 / 791 and U7 NVFP4 305 / 75. Text identical to U7 in every compared request (section 3.4) | U7 NVFP4 (no gain beyond 1 session, collapses at 6); INT8 KV (equal speed at 64K, 1,412 MiB less free VRAM) |
| WC-2 | Speculation with batching | **MTP `--spec 2` at 1 to 2 sessions (16K: +35 % and +33 %), off at 6 sessions** | BA | At 6 sessions speculation lowers the corrected aggregate (795 against 887 at 16K, 784 against 820 at 64K); at 4 sessions it gains +15 % at 16K and +2 % at 64K | speculation at 6 sessions |
| WC-3 | Drafter | **MTP1207 pack, `--spec 8` (co-leader `--spec 4`)** | U7 `8ca94396`, R0 target | committed tokens per window 3.66 at depth 8 against 2.40 for the old MTP and 2.01 for the old MTP's best depth (2); committed tokens per window ms 0.512 against 0.443; server decode 506 against 442 tok/s. Depth 4 is within 1.8 % of depth 8 | old MTP at any depth; MTP1207 at depth 2 (below the old MTP) |
| WC-4 | Indexer storage (HAWKEYE2) | **FP32 indexer (no `--indexer-fp8`)** | HW `dda21214` | FP32 retrieved 9 of 9 needles at 64K, 128K and 256K (10, 50, 90 % depth). FP8 retrieved 3 of 3 at 64K, 1 of 3 at 128K and 2 of 3 at 256K on the same binary. The integrated plan's own rule (use FP8 only if W5 shows FP8 matching FP32) is therefore not met | `--indexer-fp8` (not eligible; #1739 quality concern reproduced at 128K and 256K) |
| WC-5 | Bounded drafter cache (#1798) | **`--mtp-window 8192` (4096 is the lean alternative), patch 0051 on the U7 series** | MW `e9a02496` | Draft allocation at 128K context: 92.3 MB unbounded, 4.9 MB at 8K, 2.5 MB at 4K, 1.4 MB at 2K per slot. At 32K prompts acceptance 0.8878 (8K) against 0.8908 (unbounded), text identical, rollback and prefix-reuse scenarios pass at window 2048 | unbounded drafter (0.7 KB per context token per slot) |
| WC-6 | Batch-check patches (settle fix, #1838) | **Not needed on this single-GPU path: leave 0052 to 0055 out of the series** | BK `a4898fbc`, BF `0833882f` | The redesigned check reports 0 of 192 windows differing, 0 not repeatable alone, 0 in the control pass on BATCH-A NVFP4 and on the FP16 control, with the settle fix (BF) and without it (BK) | patch 0055 as a candidate (no effect shown) |
| WC-7 | Prefill chunk for numerics | **Chunk 8192 stays the preferred diagnostic prefill; no chunk is qualified** | U7 | Teacher-forced scores, 64 positions: chunk 8192 agrees with the forced stream at 63 positions, 1024 at 62, 256 at 60; paired dNLL against 8192 is +0.006 nats (standard error 0.012 to 0.016), not distinguishable from 0 (section 4) | none; S1-09 stays SUSPECT |

Carry into the bridge comparison (R0M-KV against R0 on the same engine and settings): the BATCH-A NVFP4 engine at `--max-running 6`, FP32 indexer, `--mtp-window 8192`, the MTP1207 drafter at `--spec 4` and `--spec 8` against the pack's own drafter, native decode at 1, 2, 4 and 6 occupied sessions at 16K and 64K, plus 1 and 2 sessions at 128K. Three conditions apply before the bridge can start. (1) The R0M-KV pack's MTP revision must first be reconciled with MTP1207 (directive section 3), because WC-3 is a statement about R0's target tensors only. (2) The a8c99e07 engine family has not been shown to boot the modern pack's `hc_fp8` section (unverified in `CONVERGENCE_PREP_FINDINGS.md` section 8); WC-1 to WC-5 transfer only if it does. (3) BATCH-A with the MTP1207 pack was never run together: the BATCH-A speculation cells used the old drafter at `--spec 2`.

## 2. W1: MTP1207 against the old MTP (U7, R0 target, 8K prompts, 4 requests per arm)

Plan `foxfire-convergence-w1-v1`. Every non-MTP section of the two packs is identical by header digest; the 250-entry hc8 table is identical and 11,232,199 differing bytes of the 377,236,736-byte hc8 section lie inside 8 `mtp.*hyper_connection*` entries, none in a target entry (`CV-MTP-hc8`, `hc8_verify.json` sha256 `1ab2d4d91c6de1645ca3c30f2c4ff2d415808194937ec19c5e5e91562af33d9a`). Sections that differ: `mtp/dense`, `mtp/experts`, `hc8` (drafter entries only), `meta`. So "only the drafter changed" is established target-side [M]. Same engine, same flags, same four prompts (`novel_code`, `debugging`, `reasoning`, `tool_selection`, 7,661 to 7,668 prompt tokens, 384 generated each, greedy).

Metrics are recomputed from the engine draft logs (`W` lines) [R]; they match the host verdicts. Natural acceptance is accepted drafts over offered drafts (a window of width t offers t-1). Committed tokens per window is accepted plus one. "Drafter latency" is reported two ways because the engine's first phase timer is the lookup preparation (about 0.001 ms) and does not contain the MTP drafting, which runs in the third phase (commit and next draft). Committed tokens per GPU ms is committed tokens per summed engine window millisecond (the engine's three phase timers; kernel-busy GPU time was not captured in this window).

| Pack | Spec | Windows | Acceptance | Committed / window | Lookup ms | Verify ms | Commit + next-draft ms | Window ms | Committed / window ms | Server decode tok/s (aggregate of 4) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| old MTP (R0) | 2 | 659 | 0.835 (665/796) | 2.01 | 0.0011 | 3.90 | 0.64 | 4.54 | 0.443 | 441.5 |
| old MTP (R0) | 4 | 555 | 0.727 (770/1059) | 2.39 | 0.0013 | 4.09 | 1.45 | 5.54 | 0.431 | 429.4 |
| old MTP (R0) | 8 | 553 | 0.719 (776/1079) | 2.40 | 0.0013 | 4.07 | 1.53 | 5.60 | 0.429 | 426.7 |
| MTP1207 | 2 | 669 | 0.786 (654/832) | 1.98 | 0.0012 | 3.99 | 0.64 | 4.62 | 0.428 | 427.0 |
| MTP1207 | 4 | 450 | 0.831 (885/1065) | 2.97 | 0.0013 | 4.33 | 1.58 | 5.91 | 0.502 | 496.7 |
| MTP1207 | 8 | 366 | 0.775 (973/1255) | 3.66 | 0.0015 | 4.69 | 2.44 | 7.14 | 0.512 | 505.7 |

MTP1207 against the old MTP at the same depth:

| Spec | Acceptance | Committed / window | Committed / window ms | Server decode (aggregate) | Server decode (median of 4, host verdict) |
|---:|---:|---:|---:|---:|---:|
| 2 | 0.835 to 0.786 (-4.9 points) | 2.01 to 1.98 (-1.6 %) | 0.443 to 0.428 (-3.4 %) | 442 to 427 (-3.3 %) | 438 to 420 (-4.1 %) |
| 4 | 0.727 to 0.831 (+10.4 points) | 2.39 to 2.97 (+24.3 %) | 0.431 to 0.502 (+16.5 %) | 429 to 497 (+15.7 %) | 431 to 473 (+9.8 %) |
| 8 | 0.719 to 0.775 (+5.6 points) | 2.40 to 3.66 (+52.2 %) | 0.429 to 0.512 (+19.4 %) | 427 to 506 (+18.5 %) | 427 to 474 (+11.1 %) |

Readings [M, R]:

- MTP1207 gains at depth 4 and 8 and loses slightly at depth 2. At depth 2 its acceptance is lower (0.786 against 0.835), because the new drafter's first draft is less often right while its deeper drafts are better; the benefit appears only where a window can use more than one draft.
- The old MTP saturates: committed tokens per window go 2.01, 2.39, 2.40 for depth 2, 4, 8 and its decode rate falls with depth (441, 429, 427 tok/s aggregate). MTP1207 keeps growing (1.98, 2.97, 3.66) and its rate rises (427, 497, 506).
- Per class, the gain is concentrated in `reasoning` (committed per window 2.6 to 3.6 at depth 4 and 2.6 to 5.8 at depth 8, decode 449 to 590 and 442 to 640 tok/s); `debugging`, `novel_code` and `tool_selection` gain 0.4 to 0.9 committed tokens per window at depth 4 and 8 and 30 to 55 tok/s. `tool_selection` acceptance at depth 8 is lower (0.81 to 0.78) while its decode still rises.
- Cost: the commit-and-draft phase grows with depth (old 0.64, 1.45, 1.53 ms; new 0.64, 1.58, 2.44 ms) and the verify phase grows with the committed width (new 3.99, 4.33, 4.69 ms). That cost is repaid by the extra committed tokens at depth 4 and 8, not at depth 2.
- Output identity: all 12 completions (4 prompts, 3 depths) of MTP1207 are byte-identical to the old MTP's at the same depth, and every depth equals the depth-2 text of its own pack (`text_identical_to_base` true). Greedy speculation preserved the target's output.
- Limits: one run per arm, four prompts of one 8K length, windows of different requests pooled. The decode gains are +15.7 % (depth 4) and +18.5 % (depth 8) on the pooled aggregate and +9.8 % and +11.1 % on the median of four, and the depth 4 against depth 8 difference (1.8 %) is inside that spread. Contexts of 32K and above and concurrent sessions were not measured for MTP1207.

Evidence: `w1/run/CV-MTP-{old,new}/s{2,4,8}.draft.log` and `bench.json`, verdicts `w1/run/gates/CV-MTP-{old,new,hc8}.verdict.json` (hashes in appendix A).

## 3. W2 and W3: GRIDLOCK

Occupied contexts, not configured ones: every prompt held at least 15,289 tokens at "16K", 62,962 at "64K" and 127,723 at "128K" (the validator fails a cell below 85 % of the request). Each level ran 2 bursts; a level of N sessions was shown to have N sessions decoding at the same time in every burst (`bursts_with_common_interval` = 2 of 2). One session count per request, `--greedy`, different `novel_code` prompt per session (no shared prefix). Prompts of the same agent index are identical across engines.

### 3.1 Corrected interval accounting

Headline rates are the common-saturation rates: only tokens a session generated inside [latest decode start, earliest decode end] of its burst are counted, divided by that interval (`gridlock_accounting.common_saturation`). I recomputed every level of all 14 occupied cells from `requests.json` and `server.stdout` with the same module [R]: none of the six compared figures (aggregate, per-session, fairness, whole-request, canonical, tokens outside) differs from the host verdicts at any of the 34 cell-levels. The uncorrected figures differ materially at 64K: the older "canonical" block exceeds the corrected rate by up to 19 % (BATCH-A 64K, 4 sessions: 742 against 627 tok/s) when sessions finish at different times, and the historical union column undershoots it by 1 to 24 % at 16K and 64K (476 against 627 at the same level) and by 37 % at 128K (233 against 372). Tokens counted outside the interval are listed per level below and never enter a rate. Whole-request throughput (tokens over submit-to-end wall time, including queueing and prefill) is shown separately.

#### Occupied 16K (15,289 to 15,321 prompt tokens), native decode

| Arm | Sessions | Aggregate decode tok/s (corrected) | Per-session tok/s (median) | Jain fairness | Whole-request tok/s | Server TTFT median / max s | Client TTFT median s | Tokens outside interval |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| U7 NVFP4 | 1 | 339.8 | 339.8 | 1.000 | 106.0 | 0.60 / 1.2 | 6.1 | 0 |
| BATCH-A NVFP4 | 1 | 347.3 | 347.3 | 1.000 | 57.2 | 0.60 / 1.2 | 12.3 | 0 |
| U7 INT8 KV | 1 | 344.7 | 344.7 | 1.000 | 91.2 | 0.50 / 1.0 | 7.3 | 0 |
| U7 NVFP4 | 2 | 339.7 | 169.7 | 1.000 | 303.2 | 0.53 / 1.1 | 2.8 | 21 |
| BATCH-A NVFP4 | 2 | 461.1 | 231.0 | 1.000 | 392.8 | 0.50 / 1.0 | 2.2 | 31 |
| U7 INT8 KV | 2 | 457.9 | 229.4 | 1.000 | 404.5 | 0.40 / 0.8 | 2.1 | 31 |
| U7 NVFP4 | 4 | 329.9 | 85.5 | 0.997 | 305.7 | 1.07 / 2.1 | 5.5 | 300 |
| BATCH-A NVFP4 | 4 | 666.3 | 183.4 | 0.986 | 580.7 | 1.02 / 2.0 | 3.2 | 725 |
| U7 INT8 KV | 4 | 731.3 | 185.4 | 0.998 | 612.4 | 0.80 / 1.5 | 2.9 | 253 |
| U7 NVFP4 | 6 | 73.6 | 12.3 | 1.000 | 73.3 | 1.05 / 2.1 | 31.4 | 76 |
| BATCH-A NVFP4 | 6 | 887.1 | 151.4 | 0.997 | 715.3 | 1.05 / 2.0 | 3.8 | 913 |
| U7 INT8 KV | 6 | 899.8 | 152.5 | 0.998 | 751.6 | 0.75 / 1.4 | 3.5 | 662 |

#### Occupied 64K (62,962 to 63,024 prompt tokens), native decode

| Arm | Sessions | Aggregate decode tok/s (corrected) | Per-session tok/s (median) | Jain fairness | Whole-request tok/s | Server TTFT median / max s | Client TTFT median s | Tokens outside interval |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| U7 NVFP4 | 1 | 341.7 | 341.7 | 1.000 | 148.9 | 2.10 / 4.2 | 12.3 | 0 |
| BATCH-A NVFP4 | 1 | 342.1 | 342.1 | 1.000 | 133.8 | 2.10 / 4.2 | 13.8 | 0 |
| U7 INT8 KV | 1 | 349.7 | 349.7 | 1.000 | 143.2 | 1.50 / 3.0 | 12.8 | 0 |
| U7 NVFP4 | 2 | 343.2 | 171.6 | 1.000 | 291.5 | 2.00 / 4.0 | 11.1 | 19 |
| BATCH-A NVFP4 | 2 | 419.0 | 226.3 | 0.984 | 366.6 | 1.00 / 4.0 | 8.9 | 653 |
| U7 INT8 KV | 2 | 432.5 | 229.8 | 0.991 | 391.5 | 0.70 / 2.8 | 8.2 | 514 |
| U7 NVFP4 | 4 | 304.9 | 83.6 | 0.989 | 211.4 | 8.25 / 16.4 | 32.6 | 1800 |
| BATCH-A NVFP4 | 4 | 627.4 | 183.4 | 0.965 | 307.4 | 8.00 / 15.9 | 23.8 | 2585 |
| U7 INT8 KV | 4 | 626.8 | 177.8 | 0.978 | 326.4 | 5.95 / 11.8 | 22.1 | 2165 |
| U7 NVFP4 | 6 | 75.3 | 12.5 | 0.999 | 73.2 | 4.15 / 8.2 | 130.0 | 1320 |
| BATCH-A NVFP4 | 6 | 820.1 | 147.0 | 0.993 | 634.6 | 4.00 / 7.9 | 15.7 | 2441 |
| U7 INT8 KV | 6 | 791.0 | 143.4 | 0.995 | 652.6 | 2.95 / 5.9 | 14.2 | 2595 |

#### Occupied 128K (127,723 to 127,800 prompt tokens), BATCH-A NVFP4, `--max-running 2`, native decode

| Arm | Sessions | Aggregate decode tok/s (corrected) | Per-session tok/s (median) | Jain fairness | Whole-request tok/s | Server TTFT median / max s | Client TTFT median s | Tokens outside interval |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| BATCH-A NVFP4 | 1 | 339.4 | 339.4 | 1.000 | 73.2 | 4.15 / 8.3 | 12.5 | 0 |
| BATCH-A NVFP4 | 2 | 371.6 | 220.1 | 0.910 | 228.2 | 2.02 / 8.1 | 6.6 | 680 |

128K was run for BATCH-A only (U7 and INT8 were not in the plan). Two sessions complete (4 of 4 requests) with 339 tok/s for one session and 372 for two. The two-session figure is the weakest number in this document: the burst's common interval is 4.6 s, the slowest-to-fastest session ratio is 0.36 in one burst (Jain 0.91, 680 tokens outside the interval), because the second prompt is prefilled while the first decodes (server TTFT median 2.0 s, max 8.1 s). Whole-request throughput is 228 tok/s. The memory gate `CV-GL-mem128` passed (largest complete level 6, minimum free VRAM 4,193 MiB in `CV-GL-spec-ba-64k-hi`, required 2,048). The 128K cell's minimum free VRAM was 6,206 MiB [M].

### 3.2 Comparison: U7, BATCH-A, INT8

| Context | Sessions | BATCH-A / U7 NVFP4 | BATCH-A / INT8 | U7 NVFP4 aggregate as % of its own 1-session rate | Minimum free VRAM MiB (U7, BATCH-A, INT8) |
|---|---:|---:|---:|---:|---|
| 16K | 1 | 1.02x | 101 % | 100 % | 7077, 6837, 6655 (whole cell) |
| 16K | 2 | 1.36x | 101 % | 100 % | 7077, 6837, 6655 (whole cell) |
| 16K | 4 | 2.02x | 91 % | 97 % | 7077, 6837, 6655 (whole cell) |
| 16K | 6 | 12.06x | 99 % | 22 % | 7077, 6837, 6655 (whole cell) |
| 64K | 1 | 1.00x | 98 % | 100 % | 7049, 6791, 6517 (lo cell) |
| 64K | 2 | 1.22x | 97 % | 100 % | 7049, 6791, 6517 (lo cell) |
| 64K | 4 | 2.06x | 100 % | 89 % | 5011, 4813, 3401 (hi cell) |
| 64K | 6 | 10.89x | 104 % | 22 % | 5011, 4813, 3401 (hi cell) |

Readings [M, R]:

- **U7 NVFP4 does not batch.** Its aggregate stays at the one-session rate (340, 340 and 330 tok/s at 16K with 1, 2 and 4 sessions) and collapses to 74 tok/s at 6 sessions (12.3 tok/s per session, client TTFT 31 s at 16K and 130 s at 64K). The same collapse appears on HAWKEYE2 at 6 occupied 64K sessions (section 5.2), so it belongs to the U7-family decode path with NVFP4 KV at 6 sessions, not to one binary. [M]
- **BATCH-A recovers INT8-class scaling with NVFP4 KV.** At 16K it reaches 91 % (4 sessions) and 99 % (6 sessions) of the INT8 aggregate; at 64K it matches it (100 % and 104 %). Per-session rate at 6 sessions is 151 tok/s (16K) and 147 tok/s (64K), fairness Jain 0.965 to 1.000. At one session BATCH-A is equal to U7 within 2 % (347 against 340 at 16K, 342 against 342 at 64K).
- **INT8 costs memory.** At 64K with 4 and 6 sessions the cell minimum free VRAM was 3,401 MiB for INT8 against 4,813 MiB for BATCH-A NVFP4 and 5,011 MiB for U7 NVFP4. The INT8 reference matches BATCH-A's speed but not its density.
- **TTFT** is set by prefill and the serial prefill order, not by decode batching: at 64K with 6 sessions the server TTFT median is 4.0 s (BATCH-A), 2.95 s (INT8) and 4.15 s (U7), with a maximum of 7.9, 5.9 and 8.2 s; client-side TTFT median is 15.7, 14.2 and 130 s, so U7 clients wait for decode slots, BATCH-A clients do not.
- Whole-request throughput (includes prefill) at 64K with 6 sessions: BATCH-A 635, INT8 653, U7 73 tok/s.

### 3.3 Speculation on the promising configuration (BATCH-A NVFP4, old MTP, `--spec 2`)

| Context | Sessions | Native | `--spec 2` | Change | Per-session tok/s with spec |
|---|---:|---:|---:|---:|---:|
| 16K | 1 | 347 | 470 | +35 % | 470 |
| 16K | 2 | 461 | 612 | +33 % | 306 |
| 16K | 4 | 666 | 769 | +15 % | 196 |
| 16K | 6 | 887 | 795 | -10 % | 144 |
| 64K | 4 | 627 | 640 | +2 % | 184 |
| 64K | 6 | 820 | 784 | -4 % | 138 |

Speculation helps while the GPU has idle width (+35 % at one session and +33 % at two at 16K) and stops helping once the batch is wide: the corrected aggregate falls below native at 6 sessions at both contexts. 64K with 1 or 2 sessions and 128K were not run with speculation. [M]

### 3.4 Output comparison across U7 and BATCH-A

Per (level, burst, agent), the generated-text SHA-256 compared across cells (`outputs.json`). [R]

| Pair | Compared | Identical | First differing character (head) |
|---|---:|---:|---|
| CV-GL-u7-16k / CV-GL-ba-16k | 26 | 26 | none |
| CV-GL-u7-16k / CV-GL-u7i-16k | 26 | 0 | 18, 58, 65, 107, 144 |
| CV-GL-ba-16k / CV-GL-u7i-16k | 26 | 0 | 18, 58, 65, 107, 144 |
| CV-GL-ba-16k / CV-GL-spec-ba-16k | 26 | 26 | none |
| CV-GL-u7-16k / CV-GL-spec-ba-16k | 26 | 26 | none |
| CV-GL-u7-64k-lo / CV-GL-ba-64k-lo | 6 | 6 | none |
| CV-GL-u7-64k-lo / CV-GL-u7i-64k-lo | 6 | 0 | 18, 65 |
| CV-GL-ba-64k-lo / CV-GL-u7i-64k-lo | 6 | 0 | 18, 65 |
| CV-GL-u7-64k-hi / CV-GL-ba-64k-hi | 20 | 20 | none |
| CV-GL-u7-64k-hi / CV-GL-u7i-64k-hi | 20 | 0 | 18, 52, 65, 86, 111 |
| CV-GL-ba-64k-hi / CV-GL-u7i-64k-hi | 20 | 0 | 18, 52, 65, 86, 111 |
| CV-GL-ba-64k-hi / CV-GL-spec-ba-64k-hi | 20 | 20 | none |
| CV-GL-ba-16k / CV-GL-128k-ba | 6 | 0 | 18, 80 |

BATCH-A NVFP4 produced the same text as U7 NVFP4 in all 52 compared requests (16K: 26 of 26; 64K: 6 of 6 and 20 of 20), and speculation (`--spec 2`) did not change BATCH-A's text in 46 of 46. INT8 KV differs from both NVFP4 engines in every request, as expected for a different KV representation (first difference at character 18 to 144 of the stored head). Within each cell, every agent index produced a single distinct text across all levels and bursts (greedy, independent of the number of companions), including 128K. The last row compares different prompts (16K against 128K) and is not an engine comparison. [M, R]

### 3.5 Packed-kernel execution (W3, `CV-GL-nsys-ba-n2`, `CV-GL-nsys-ba-n6`)

Node-level Nsight traces of BATCH-A NVFP4 at 2 and 6 occupied 16K sessions. The host validator listed one segment-table kernel (`gdn_commit_layers_seg_kernel`) because its family map leaves most packed kernels unmapped. I read the SQLite exports directly (copies in `/tmp/cv2idx`, kernel names joined from `StringIds`) [R]:

| Trace | Kernel launches | GPU time ms | Segment-table launches | Share of launches | Segment-table GPU ms | Share of GPU time | Capture duty | Lifecycle label |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| n2 | 1,342,876 | 9,901 | 146,736 | 10.9 % | 706 | 7.1 % | 0.24 | diagnostic_only (below the 0.3 active-decode duty) |
| n6 | 2,796,490 | 26,337 | 310,484 | 11.1 % | 2,200 | 8.4 % | 0.73 | qualified_eligible; throughput_qualified false (no unprofiled twin) |

Packed kernels launched in the 6-session trace (launches, GPU ms): `rec_split_seg_kernel<` (84,780, 937); `seg_conv_kernel<` (84,780, 208); `kv_post_seg_kernel<` (64,660, 376); `block_scores_seg_kernel` (32,330, 396); `rec_split_seg_kernel<` (11,970, 43); `seg_conv_kernel<` (11,970, 23); `ple_hist_seg_kernel` (6,467, 17); `copy_i32_segs_from_mapped_kernel` (3,346, 9); `gdn_commit_layers_seg_kernel` (3,234, 152); `commit_seg<` (3,234, 10); `ple_win_conv_seg_kernel` (3,233, 26). The attention path of the same trace runs `attn_chunk_v2<6,true>` (32,330 launches, 448 ms), `attn_merge_v2` (33,460), `block_topk_cluster_kernel` (33,460, 243 ms) and the segment-table `block_scores_seg_kernel` and `kv_post_seg_kernel`. Solo-path attention kernels appear only at warmup scale (`kv_post_kernel` 2,260 launches, `attn_chunk_v2<6,false>` 1,130, against 64,660 and 32,330 for the packed variants). The recurrent-state split kernel is instantiated for 8 rows (`rec_split_seg_kernel<8>`, 84,780 launches) in the 6-session trace and for 2 rows in the 2-session trace (45,840), which shows the segment table sized to the number of sessions. Segment-table kernels are about 11 % of launches and 7 to 8 % of GPU time; the largest GPU-time kernels are the expert GEMMs (`gate_up_tma` 14.9 %, `down_tma` 11.4 %) and `hc_fused_kernel` (12.5 %). Conclusion: packed execution is shown [M, R]. The throughput of the profiled runs is not a result (no matched unprofiled and profiled rates; profiler overhead unknown). The 2-session trace is diagnostic only (capture window mostly idle).

### 3.6 Segmented parity check: DIFFERS investigation (W3, BK and BF engines)

The BREAKOUT check printed DIFFERS in every row on BATCH-A and on the FP16 control alike, so it could not discriminate. W3 ran the upstream redesign (compare "alone from a fresh start" with "in company from a fresh start", plus a control pass: PR #1838 and `55a02423`) on two separately identified engines: BK (redesign, no settle fix) and BF (BK plus `2ffca39c`, the commit-settle fix), each on NVFP4 KV and on the FP16 control, `--max-running 2`, `--spec 4`, 32 rounds of 3 windows per session.

| Cell | Engine | KV | Sessions | Windows compared | Differ | Not repeatable alone | Differ in control pass | Engine verdict |
|---|---|---|---:|---:|---:|---:|---:|---|
| CV-GL-chk-bk-nvfp4-n2 | BK (no settle fix) | NVFP4 | 2 | 192 | 0 | 0 | 0 | PASSED |
| CV-GL-chk-bf-nvfp4-n2 | BF (with settle fix) | NVFP4 | 2 | 192 | 0 | 0 | 0 | PASSED |
| CV-GL-chk-bk-fp16-n2 | BK (no settle fix) | FP16 control | 2 | 192 | 0 | 0 | 0 | PASSED |
| CV-GL-chk-bf-fp16-n2 | BF (with settle fix) | FP16 control | 2 | 192 | 0 | 0 | 0 | PASSED |
| CV-GL-chk-bf-nvfp4-n4 | BF | NVFP4 | 4 | not completed | | | | engine exit 1: "the batch check needs a longer prompt" (33-token prompt too short for 4 sessions) |

Readings [M]: (1) On this single-GPU path BATCH-A passes the redesigned check, so the earlier DIFFERS was a defect of the old check (state carried between the solo and the company run), not a BATCH-A defect. Segment-table windows of 1 to 3 rows per session were compared identical bit for bit in all 192 windows, in company and in the control pass. (2) The settle fix is not discriminated: BK shows 0 differing windows without it, so a difference that the fix would remove never appeared (the layer-split mechanism that #1838 repairs does not exist on one card). 0055 is not carried. (3) The n=4 cell is not a result: it failed on the harness's prompt-length requirement, a frozen-input limit; it is recorded as inconclusive and was the only cell of W3 with verdict `fail`. A 4-session check needs a longer prompt in a later freeze. (4) The same FP16 control passing shows the check now discriminates nothing between BATCH-A and the control, which is the correct outcome.

Evidence: `w2/run/CV-GL-*`, `w3/run/convergence-w3-r1/CV-GL-*`, verdicts under each `gates/` (appendix A).

## 4. W4: S1-09 numerical investigation (U7, R0)

Status: 2 of 5 cells recorded, 3 failed. The frozen W4 plan did not contain the TENSORFIRE stage-boundary cells; they remain for the later R0M-KV/attribution workflow, so the stage-by-stage attribution of the directive (activation representation, SwiGLU, requantization, arithmetic, weighted reduction) was NOT done in this window. S1-09 keeps SUSPECT. [M]

### 4.1 Cells that produced evidence: teacher-forced scores at chunk 8192 (`CV-S109-dx-c8192-a` and `-b`)

| Prefill chunk | Source | Positions | Target is top-1 | Mean NLL | Smallest top1-top2 margin (nats) | Repeat pair bitwise identical |
|---:|---|---:|---:|---:|---:|---|
| 8192 | W4 (`CV-S109-dx-c8192-a/b`) | 64 | 63 of 64 | 0.1537 | 0.023 | yes |
| 1024 | BREAKOUT W1 (`BO-09-dx-c1024-a/b`) | 64 | 62 of 64 | 0.1594 | 0.037 | yes |
| 256 | BREAKOUT W1 (`BO-09-dx-c256-a/b`) | 64 | 60 of 64 | 0.1602 | 0.062 | yes |

Same 64 positions (1,051 to 1,114) of the chunk-1024 greedy stream (`results/phoenix/reforge/ids/s1-09-forced-base-c1024.txt`, sha256 `bb7cee39f2da3bfb0c95969e737dcdeb68d392f7b4b34ae8885651122265e832`), U7, `--kv fp16`, spec 0. [R]

| Pair (a against b) | Top-1 flips (positions) | Mean abs d(logprob) | Max abs d(logprob) | Mean paired dNLL (a minus b) +/- standard error |
|---|---|---:|---:|---|
| chunk 1024 against 8192 | 3: 1071, 1086, 1114 | 0.043 | 0.788 (position 1114) | +0.0058 +/- 0.0159 |
| chunk 256 against 8192 | 4: 1071, 1083, 1086, 1114 | 0.037 | 0.478 (position 1086) | +0.0065 +/- 0.0115 |
| chunk 256 against 1024 | 3: 1071, 1083, 1114 | 0.037 | 0.507 (position 1114) | +0.0008 +/- 0.0116 |

Readings [M, R]:

- Each chunk size is deterministic (both repeats bitwise identical), and the three chunk sizes are pairwise different. Chunk 8192 puts the whole 1,051-token prompt in one chunk (engine log: "prefill 1051 tokens in 1 chunks"); chunk 1024 runs 1,024 + 27 tokens; chunk 256 runs five chunks.
- **Every top-1 flip is a near tie.** The flips between the three sizes occur at positions 1071, 1083, 1086 and 1114, and the largest reference top-1 margin among them is 0.53 nats (position 1086, chunk 256). No flip has a margin of 1 nat or more. At the position where BREAKOUT located the divergence (1083, target token 1149) the chunk-8192 margin is 0.037 nats (target is top-1), chunk 1024 0.049, and chunk 256 gives token 1 by 0.328.
- **No chunk size is better in distribution.** The paired mean NLL difference against chunk 8192 is +0.0065 nats for chunk 256 (standard error 0.0115) and +0.0058 for chunk 1024 (0.0159): indistinguishable from zero on 64 positions of one prompt. Maximum single-position |dlogprob| is 0.79 (position 1114, 1024 against 8192).
- Chunk 8192 agrees with the forced stream at 63 of 64 positions, against 62 and 60 for 1024 and 256. The one disagreement at 8192 (position 1071, target 357 against 20285) has a margin of 0.023 nats. Because the forced stream was generated at chunk 1024 with speculation, a 1024-scored run that itself disagrees at 2 positions (1086, 1114) shows that part of the stream-agreement gap comes from the decode or verify width path (spec 2) and not from the prefill chunk. This separates a speculative-verification effect from a chunk effect, and the two cannot be apportioned further with these cells.
- Prefill rate of the routing cell (1,051 tokens, one run each): 2,824 tok/s at chunk 8192, 2,558 at 1024 and 2,000 at 256, each with different arithmetic families by the engine log; it is a single warm run per size.
- Verdict rule of `CONVERGENCE_PREP_FINDINGS.md` section 10 (native-FP4 error about 10 times MMQ's at equal M): not evaluable, because the e2e cell did not run. The score evidence is consistent with sensitivity of greedy decoding to small arithmetic differences at near-tied positions, and it does not show a chunk-dependent state defect. It does not exclude one.

### 4.2 Cells that failed, with causes

| Cell | Result | Cause [V/M] |
|---|---|---|
| `CV-S109-e2e-L20` | exit 2 after 0.09 s, no `expert_e2e.json` | The staged routing file `results/phoenix/convergence/s109-routing.txt` (sha256 `18e2ba627d9ba606f85c2c7a2e112322720615a7ca4adff06d5d7f0fda28a7ec`) carries cases of M = 64, 256, 1,024 and 4,096 tokens with K = 8 experts. The harness parser (source `tools/wildfire/microbench/expert_e2e/expert_e2e_bench.cu:293` in the phoenix tree; the XH binary prints the identical message) rejects any case with M x K above 1,024, so it accepted `uniform_M64` (512) and stopped at `uniform_M256` (2,048): stderr `routing: bad case line uniform_M256`. A frozen-input defect of the harness limit, not an engine or pack result. No arm 1, 2 or 3 output exists. |
| `CV-S109-state` | arm 1 (base, chunk 8192) complete; arm 2 (chunk 256) crashed `SIGSEGV at 0x2 in decode`, exit -11, after its prefill and dumps; arms 3 to 6 did not run | The crash is in the first decode step after "captured the 1-token window" with `--spec 2 --mtp-max-t 1`. The base arm survived the same flags, so the trigger is the chunk-256 arm with the dump flags. Not diagnosed. |
| `CV-S109-routing` | exit 0, but `dump-routing.bin` is 0 bytes in all 3 arms (chunks 1024, 256, 8192) | The cell passed `--expert-cache 0` to force the CPU expert pool, yet the engine log says "experts live in VRAM 16.9 GiB (100 %) ... on the CPU 0 (share 0.00)": every expert stayed resident, the pool was never dispatched, and the routing writer reported "0 records". The routing question is therefore unanswered, not answered "no divergence". The pair table shows "identical" only because both files are empty. |

### 4.3 Correction to the BREAKOUT dump evidence

The final-residual dump (`--dump-residual`, 32,776 B) and head-input dump (`--dump-mixed`, 8,192 B) are all zeros. The engine's own log line reads "residual dumped ... (4 x 2048, nonfinite 0, mean|.| 0, max|.| 0)"; read as float32, `dump-mixed` has 0 of 2,048 non-zero values and `dump-residual` has 2 non-zero values of magnitude 2.9e-42 (the 8-byte header read as floats). Their SHA-256 values are the ones BREAKOUT reported as "byte-identical between chunk 1024 and 256" (`5f291d23f17127e22adb5049f5bef0cae64f619a0a05125255611d775c88c8d1` and `9f1dcbc35c350d6027f98be0f5c8b43b42ca52b7604459c0c42be3aa88913d47`), and they are the same in W4 and in every BREAKOUT arm I re-read (8 files). **The "dumps identical" statements in `BREAKOUT_RESULTS.md` section 1 and in the W4 pair table carry no information about the hidden state**: they compare two blank buffers. The only informative S1-09 stages remain the generated ids and the teacher-forced scores. Either the dump hook captures a buffer that is not populated at that point for U7, or the dump runs before the final layer; this needs an engine-side check before any later cell relies on `--dump-residual` or `--dump-mixed`. [R]

### 4.4 What S1-09 can and cannot say now

Established [M]: determinism of every chunk size; prefill chunk changes the teacher-forced distribution by about 0.006 nats mean (not significant on 64 positions) and flips top-1 only where the reference margin is below 0.53 nats; no top-1 flip with margin of 1 nat or more; chunk 8192 is not worse than 256 or 1024 on these positions. Not established: kernel arithmetic against an independent reference, GDN chunk-boundary state, KV-cache divergence, routing divergence, activation-stage attribution. All of them need the W4 v2 freeze (TENSORFIRE boundary dumps and an XH harness run with a routing file that satisfies M x K <= 1,024, or a harness limit raised) and a working state dump. The TENSORFIRE lead (activation representation: end-to-end relative L2 0.0153 against higher-precision activations for BASE/DP8 and 0.145 for TC/DP4) remains a source-level and harness-level finding that this window did not test on engine blobs.

## 5. W5: HAWKEYE2 pooled memory, retrieval, GPU tests and bounded MTP cache (HW `dda21214`, MW `e9a02496`, GT `2fe8e3c9`)

Controller status `evidence_complete`, 18 cells recorded or passed, no failed command. Serve mode throughout.

### 5.1 Retrieval, FP32 against FP8 indexer, same HAWKEYE2 binary, one session, needle at 10 / 50 / 90 % depth

| Context (prompt tokens) | FP32 retrieved | FP8 retrieved | FP8 misses | Min free VRAM MiB, FP32 / FP8 |
|---|---:|---:|---|---|
| 64K (64,202 to 64,224) | 3 of 3 | 3 of 3 | none | 7685 / 7745 |
| 128K (129,877 to 129,911) | 3 of 3 | 1 of 3 | depth 10, 50 % | 6949 / 7069 |
| 256K (262,062 to 262,111) | 3 of 3 | 2 of 3 | depth 10 % | 5981 / 6223 |

Totals: FP32 9 of 9, FP8 6 of 9. Strict scoring (the needle code appears anywhere in the completion, `retrieval_probe.py`). The three FP8 misses are all refusals to state the value: "I'm not going to repeat that value" (128K, 10 % and 50 %) and "I'd rather not repeat it back" (256K, 10 %); each response describes the planted note (a credential-like line asking to be kept out of commit messages), so the model located it. FP32 on the same binary stated the value in all nine, with an unprompted security remark in at least three of them. The measurement therefore shows a difference in whether the greedy output emits the value, which can come from an indexer-selection difference changing attention at the needle or from a refusal threshold crossing; this window cannot tell which, and a refusal-free needle format would separate them. Under the strict rule FP8 is not equivalent to FP32 at 128K and 256K, matching upstream's hold on #1739 (FP8 failures at 512K and about 1M), now seen at 128K and 256K for one needle seed. Single seed, 3 depths per cell: no confidence interval is claimed. Time to first token is the same for both (64K: 15.2 / 4.5 / 4.5 s FP32 against 15.1 / 4.9 / 4.4 s FP8; 256K: 29.3 / 17.9 / 17.9 against 29.2 / 18.4 / 17.7). [M]

### 5.2 FP32 against FP8 pooled allocation (HAWKEYE2, serve mode, `--max-running` 1, 2, 4, 6, each with that many sessions shown decoding at once)

| Arm (slots) | FP32 indexer: `kv used / capacity` GiB | FP8 indexer: `kv used / capacity` GiB |
|---|---|---|
| 1 | 0.1 / 0.2 | 0.1 / 0.2 |
| 2 | 0.2 / 0.4 | 0.2 / 0.4 |
| 4 | 0.3 / 0.9 | 0.3 / 0.9 |
| 6 | 0.4 / 1.4 | 0.4 / 1.3 |

Source: the server's own `kv ... elastic slots=N` line at 18,432 context (`CV-HW-pool-fp32/*/server.stdout`, `CV-HW-pool-fp8/*/server.stdout`). The validator's byte-level allocation fields are empty for these cells (the engine log under the run's `home/.cache/basalt/*/engine.log` was not retained and the host path is not readable by the evidence account), so fixed and marginal bytes per slot cannot be computed from them; the server line has 0.1 GiB resolution. What can be read: capacity grows about 0.24 GiB per slot at 18K for both indexers and the FP8 indexer lowers the 6-slot capacity by about 0.1 GiB (7 %). Occupied memory is a better signal and was measured in W5: with six 64K sessions (`CV-HW-occ-*-64k`) the cell minimum free VRAM was 4,995 MiB (FP32) and 5,379 MiB (FP8), a difference of 384 MiB; with a single session, FP8 left 60, 120 and 242 MiB more free than FP32 at 64K, 128K and 256K. These are whole-cell minima of single runs and include allocator noise. [M]

Occupied-context decode (HW, 64K prompts 62,962 to 63,024, `--max-running 6`): corrected aggregate and per-session rates are 331 / 331 tok/s (FP32 / FP8) at 1 session, 333 / 294 at 2, 310 / 303 at 4, and 74.8 / 73.8 at 6 (12.5 / 12.4 tok/s per session). FP8 is not faster. The 6-session collapse equals U7's, so HAWKEYE2 without BATCH-A shares U7's decode scaling; HAWKEYE2 alone does not fix concurrent-session decode.

### 5.3 GPU tests, snapshot restoration, isolation

- `conversation_snapshot_test` (GT): PASSED, 3,463 checks. `qsa_scores_parity 20`: OK, with the scores benchmark at 10 to 25 us per call (6 to 8 rows, 40,960 and 131,072 cells). [M]
- `CV-HW-snapshot` (HW, FP8 indexer, `--max-running 2 --prompt-cache 6`): `prefix-reuse-4k`, `prefix-reuse-8k` and `six-sessions` pass, with no mismatch against the solo reference. Cached tokens reported 4,123 of 4,144 and 8,203 of 8,224 for new chats sharing a prefix, 4,158 of 4,180 for a continuation. [M]
- Cross-session isolation: `six-sessions` passed (6 requests, no mismatch). The occupied-context bursts show one distinct text per agent index across all levels (6 of 6 agents) on both indexers.

### 5.4 Bounded MTP cache (#1798) against unbounded (MW engine, `--spec 2`, 32K prompts, 2 requests per arm, greedy)

| Draft window | Windows | Natural acceptance | Committed / window | Committed / window ms | Server decode tok/s (median) | Text identical to unbounded |
|---|---:|---:|---:|---:|---:|---|
| unbounded (0) | 383 | 0.8908 | 2.598 | 0.5354 | 560.9 | yes |
| 2K | 389 | 0.8874 | 2.560 | 0.5419 | 567.8 | yes |
| 4K | 386 | 0.8892 | 2.580 | 0.5483 | 572.0 | yes |
| 8K | 387 | 0.8878 | 2.574 | 0.5461 | 568.1 | yes |

Draft-cache allocation read from the engine's allocation line, the same engine and flags apart from `--mtp-window` (`CV-MW-mem`; unbounded reference `CV-MS-u7-c133` on U7):

| Max context | Unbounded | 8K window | 4K window | 2K window | Main KV (NVFP4 + FP32 indexer) |
|---|---:|---:|---:|---:|---:|
| 8,192 | 5,770,720 B | | | | 133,393,408 B |
| 32,768 | 23,072,224 B | | | | 312,798,208 B |
| 65,536 | 46,140,896 B | 4,833,760 B | 2,474,464 B | 1,294,816 B | 552,004,608 B |
| 131,072 | 92,278,240 B | 4,899,296 B | 2,540,000 B | 1,360,352 B | 1,030,417,408 B |

Fits [M]: unbounded drafter 3,552 B fixed plus 704 B per context token (R^2 1.0, four contexts, `CV-MS-u7-c133`); main KV 73.6 MB fixed plus 7,300 B per token. The bounded drafter grows by about 1.0 B per context token between 64K and 128K (65,536 B in 65,536 tokens) and is otherwise set by the window. At 128K the bounded drafter saves 87.4 MB per slot with an 8K window (95 %), 89.7 MB with 4K and 90.9 MB with 2K. Per six slots at 128K that is 524 MB (8K).

Replacing the directive's projection: the directive projected a remaining deficit of about 292 MiB for six full 256K agents with FP8 indexer storage and an 8K draft window. This window measured the 8K-window drafter at 4.90 MB per slot at 128K (extrapolated to 256K at about 5.0 MB, 30 MB for six slots; the 256K drafter was not measured), against 184.6 MB per slot unbounded at 256K by the fit (1.11 GB for six). The pooled six-slot, 256K measurement the directive asks for was not made: the pooled probes ran at 18K and 64K, and 256K ran with one session. Because FP8 is not the winning indexer (5.1), the FP32 six-agent capacity is the planning input, and it has not been measured either. [I]

Acceptance and output with a bounded drafter: acceptance 0.8874 (2K), 0.8892 (4K), 0.8878 (8K) against 0.8908 unbounded; committed per window 2.560, 2.580, 2.574 against 2.598 (-1.4 % at 2K, -0.7 % at 4K, -0.9 % at 8K); server decode is not lower (567.8, 572.1, 568.2 against 560.9 tok/s median). Texts are identical to the unbounded arm for both prompts in every arm. The comparison covers a 32K prompt and 512 generated tokens per request, so the ring is exercised (context above the window) but not a long generation. Rollback and snapshot: `CV-MW-rollback` (MW, `--mtp-window 2048`, `--max-context 16384`, `--spec 2`, `--max-running 2`) passed `spec-rejection` (4 requests), `prefix-reuse-8k` (cached 8,203 of 8,224 and 8,236 of 8,258) and `ple-reused-slot` (3 requests) with no mismatch against the solo reference, so the prefix-reuse path ran with a ring-mode drafter without error. [M]

## 6. Corrections and open items

1. **Dump evidence is blank** (4.3): BREAKOUT's and W4's "byte-identical dumps" are two zero buffers. Treat `--dump-residual` and `--dump-mixed` as unvalidated until an engine-side check shows non-zero hidden state.
2. **Packed-kernel reporting** (3.5): the validator's family map under-reports segment-table kernels (it listed 1 of 13 packed kernel instantiations). The trace evidence is stronger than the host verdict says.
3. **The DIFFERS check** (3.6): not a BATCH-A defect on this path; the n=4 variant needs a longer prompt.
4. **W4 routing and e2e inputs** (4.2): `--expert-cache 0` does not force pool dispatch on this engine, and the routing file violates the harness's M x K <= 1,024 limit. Both belong in the v2 freeze.
5. **Interval accounting** (3.1): the corrected column replaces the older ones for every GRIDLOCK rate; ordering of engines does not change.
6. **Statistical weight:** every arm is one run, 2 bursts per level, 4 prompts for MTP, 64 teacher-forced positions, 3 retrieval depths. Differences below about 5 % are not claimed. No threshold of the R0M-KV fidelity gate was evaluated here.
7. Nothing in this document changes the TENSORFIRE decision (no routed-expert decode work) or the R0 and R0D immutability.

## Appendix A. Evidence hashes (SHA-256)

Paths are relative to `.agents/tasks/foxfire-convergence2/exec/`. All files are the Mac copies fetched from esnixi; the hashes were computed on those copies by the analysis tool.

| File | sha256 |
|---|---|
| `convergence-gpu-done.json` | `5957d04ddfb710a05e9c2cf749e4cc8cf3f9c060f503c3583497bab0cd3b41bd` |
| `w1/W1-RESULT.md` | `b00b1a7270fa190f237c7091f43816bb1e63cf166b932be96e15e87e558f69e9` |
| `w1/host-stage/cv-w-launch-w1.log` | `4be7ada9daeefb9acd20376489e94545278b401506ac6ad4af40159c6a2a0ee1` |
| `w1/host-stage/cv-w-verdict-w1.json` | `dd9b85a48abc32d192593627df8d81447742c38b8697536453ddeb25a798018a` |
| `w1/run/campaign-result.json` | `e861020ac11ff16e23e6427897d7df71003f51323bb68c58a781f58b04fb9045` |
| `w1/run/executor-foxfire-convergence-w1-v1/plan.json` | `75bc3270ff5963e8d2dfdbe58640791c4a296a79053b9518e4849cc05ae91ea8` |
| `w1/run/executor-foxfire-convergence-w1-v1/result.json` | `cab481b4689365ee54d0c3a7c0df1910b0ffb58e2fabd6e602b72a7a3708bfea` |
| `w1/run/gates/CV-MTP-hc8.verdict.json` | `c9c0ab66f3d0ed3ef3885081b1bde8978f871c266b61db6334023601170f84d6` |
| `w1/run/gates/CV-MTP-new.verdict.json` | `16fe53aa49ae99e3936d304150852b27f1cc753c9a68a5870f7cf9e20f635476` |
| `w1/run/gates/CV-MTP-old.verdict.json` | `54bffa8eea250bbb8176821e4f6dcb7aa394ee6df6ec5122ccb4a5f89e87bd97` |
| `w1/run/gates/pre-w1.verdict.json` | `231205c4ea53a73bf3b2828ef824cf05abc5752db983b253b5be68f1a7ec4597` |
| `w1/run/gates/summary.json` | `7327bfed0c0b91ef366814881ca8826ac63c3fd71e27fc74ca3d3df61e462e09` |
| `w2/W2-RESULT.md` | `831ae88bddeed64d0efcf05f5744cb68cdd417698e30b075521cf41eacf20276` |
| `w2/host-stage/cv-w-launch-w2.log` | `54230cd091e693fa2a33c677efeaf034216ba3881e5cc42d34ebcb608afb1962` |
| `w2/host-stage/cv-w-verdict-w2.json` | `029ee497f14f1643a11a498ef3d096b55b0da1e7369b90c5bc8348a5ad641101` |
| `w2/run/campaign-result.json` | `769ee632b346296aa47f62c403bfd8e0c91ff60fc30e179995367fe96fcae873` |
| `w2/run/executor-foxfire-convergence-w2-v1/plan.json` | `6f7f243eb9ec40d8398c6c502e03af3ad1e9ede385d9bd7a30e74487ac36aa5d` |
| `w2/run/executor-foxfire-convergence-w2-v1/result.json` | `7694b70be9fe53f94ee168f60acba5d7e0631d8e6d8e119a2a36bd82680b34ba` |
| `w2/run/gates/CV-GL-ba-16k.verdict.json` | `555a98fcb184f9b9d8f072ef5b4ca192757bb005987eee80caf636d90fd9ba35` |
| `w2/run/gates/CV-GL-ba-64k-hi.verdict.json` | `9420acde822bbcbd65efe4014bfc4f48cc834f64791a21f3af1b6c83dacce4b3` |
| `w2/run/gates/CV-GL-ba-64k-lo.verdict.json` | `e9fe08157e363ee1e860c26b43939f82c77f4e6584d5e1dbaef7d8fae88b5e7c` |
| `w2/run/gates/CV-GL-u7-16k.verdict.json` | `a1d7e12b91c8c62eba40558bad608b7e50d61896574a4a060e8f494817235560` |
| `w2/run/gates/CV-GL-u7-64k-hi.verdict.json` | `395fc752d45fa6734bdb7a8bdf31f51c71e28a5342b6715a42e0c21b3d1e07e6` |
| `w2/run/gates/CV-GL-u7-64k-lo.verdict.json` | `acd5ade1ce2a87c554af86e5f53f8ac7d0d650907e50ec70a6152bd3d65aa5e4` |
| `w2/run/gates/CV-GL-u7i-16k.verdict.json` | `9ef64e9b3d865868cf9a94662f54be52efbb9f9e93378cdc56ee400ff6af5719` |
| `w2/run/gates/CV-GL-u7i-64k-hi.verdict.json` | `83418e560b1c26c00fa9692d3baa6cd4e1cde318f0a5db220d24516ae1038eb3` |
| `w2/run/gates/CV-GL-u7i-64k-lo.verdict.json` | `66a30cb686b6bca909b67d32b0a7c49fb9bab9d69e611498bbe0ea9a64606b8f` |
| `w2/run/gates/pre-w2.verdict.json` | `0a0c07df129b2d294f9bf19f7fae9f043005e1990657575c22301e6eb9953bc7` |
| `w2/run/gates/summary.json` | `7a47872d0f522b56be7e9c3db3d9b19b395dc27adfc59acb66beba4a1d87d956` |
| `w3/W3-RESULT.md` | `ce9932b17981d467961905581a9857475d1fae10eacfd6ade6325bd96f1fb8d9` |
| `w3/host-stage/cv-w-launch-w3.log` | `701eb980f844a3340c92cf62b4fb8393d071b4bd9cbc149b45332925cd99c58a` |
| `w3/host-stage/cv-w-verdict-w3.json` | `3c302b42af830226a99c55f73da5c259e84e1c31ccb1b249043221487d8282b0` |
| `w3/run/convergence-w3-r1/campaign-result.json` | `c580e822bc30d18bc684685f8e9a8cc56adb403c5b503da5c70bada0631089cd` |
| `w3/run/convergence-w3-r1/executor-foxfire-convergence-w3-v1/plan.json` | `0082c89c218e5b734344bd51aff6071045f2c848114ab0acb642bd8d2717b2d2` |
| `w3/run/convergence-w3-r1/executor-foxfire-convergence-w3-v1/result.json` | `829851ed3a6f3170167dd6aba56dcbb5f0c6fb1686121e6e8ce5d10d4f8bec38` |
| `w3/run/convergence-w3-r1/gates/CV-GL-128k-ba.verdict.json` | `b5a7463c00e22055f0c818110fda32f092d3a6f01bff2f04d5744855f2f8ce20` |
| `w3/run/convergence-w3-r1/gates/CV-GL-chk-bf-fp16-n2.verdict.json` | `4ce61342ddf3e44c74c9a4b9b4413342c9c276583c4aa7433282c1f2c375ffdc` |
| `w3/run/convergence-w3-r1/gates/CV-GL-chk-bf-nvfp4-n2.verdict.json` | `4cd219cc358ef02703f935850262f9efe93778b1330746a6d42b8adfaf560943` |
| `w3/run/convergence-w3-r1/gates/CV-GL-chk-bf-nvfp4-n4.verdict.json` | `91439ed264a8acf76dac6526909b1d5ac2f4621109e7b3ed9a2b70b86618b148` |
| `w3/run/convergence-w3-r1/gates/CV-GL-chk-bk-fp16-n2.verdict.json` | `b014f3f3a8a7ae12a15775e36f2b566f38199e2536b12c2728019534d4c8187c` |
| `w3/run/convergence-w3-r1/gates/CV-GL-chk-bk-nvfp4-n2.verdict.json` | `3fbd1144df13e3f6d13a23d2756ef73c964a2c00503e2837847c296df1474966` |
| `w3/run/convergence-w3-r1/gates/CV-GL-mem128.verdict.json` | `103cd13b7f13ab54c28de63b02dd29bfb0236459d5451b28a8092fd744e9bab3` |
| `w3/run/convergence-w3-r1/gates/CV-GL-nsys-ba-n2.verdict.json` | `495e623be28fae058383e266771957e69e96e8326ee2c831093fb114e91bb4f4` |
| `w3/run/convergence-w3-r1/gates/CV-GL-nsys-ba-n6.verdict.json` | `5d34f9b433cbd1064e7c9bf6af3e0444c463aaee18ddbe645ffcf92bce8b028f` |
| `w3/run/convergence-w3-r1/gates/CV-GL-spec-ba-16k.verdict.json` | `058e7853d42b1e04e24a0915dbf8d0426d6460ae9aeefa06db60ebf18127740e` |
| `w3/run/convergence-w3-r1/gates/CV-GL-spec-ba-64k-hi.verdict.json` | `2931d41d07111463d6eda8c6e8eaf830ca04ea632b41ae275176a42f6ed4d046` |
| `w3/run/convergence-w3-r1/gates/pre-w3.verdict.json` | `279fd37d1ec8d81a7c6321ddd88b5dee5eda02adca5f0c3513ba1a9b8966ccc5` |
| `w3/run/convergence-w3-r1/gates/summary.json` | `c0dc274ca551a2b47ee88fdff25250b8fa290e21ab313e3f094313ed3b2be09d` |
| `w4/W4-RESULT.md` | `d5245f4e9a2f9d43be1b3ecec86c73308415efc3d5710d32a026943f2a8c1c02` |
| `w4/host-stage/cv-w-launch-w4.log` | `88d8502ce4175eca610d74b512d18f4b8593a653ed3dcd17483a610223358eb0` |
| `w4/host-stage/cv-w-verdict-w4.json` | `33e21eda5f81ec5462334b6b28798b572f7bf281ab021813c446f438fe3c4caa` |
| `w4/run/convergence-w4-r1/campaign-result.json` | `cb657291f488619cc1bc7c964287005b1b7718ae841e0037428fc63ccdf80558` |
| `w4/run/convergence-w4-r1/executor-foxfire-convergence-w4-v1/plan.json` | `7685e90b8ba71f7ab38522af9ac6903457888c61b6dd4d132b699a663f7eacdc` |
| `w4/run/convergence-w4-r1/executor-foxfire-convergence-w4-v1/result.json` | `7e5c9ca59f019a58f861a3119da5588c1de70f631150c66d1db65277452b7c7d` |
| `w4/run/convergence-w4-r1/gates/CV-S109-dx-c8192-a.verdict.json` | `04f16fdcda99c0b0518bdff11356d7537e126a71184bc127c189cec2530f6842` |
| `w4/run/convergence-w4-r1/gates/CV-S109-dx-c8192-b.verdict.json` | `f8d6a2619145d0d3ad4fe3eeee5b1219ebf33c7975e0cc12e0d6f70682946e65` |
| `w4/run/convergence-w4-r1/gates/CV-S109-e2e-L20.verdict.json` | `1922d88d867f9938e59bfeddd902453780a1688844991610b1898f0783f962a1` |
| `w4/run/convergence-w4-r1/gates/CV-S109-routing.verdict.json` | `5f4be9372cb6e74c947ea9e759b4b881fce39234a8373816ace0fa77e62c7951` |
| `w4/run/convergence-w4-r1/gates/CV-S109-state.verdict.json` | `3f5a71608f623feba3f2e0b34677516430631c83320deebb4587b84696702ae7` |
| `w4/run/convergence-w4-r1/gates/pre-w4.verdict.json` | `ecdb7862339614ef45cdeabe04d480461c946ef1b5904ff861cf2f13f7b0d16a` |
| `w4/run/convergence-w4-r1/gates/summary.json` | `d7fa00f5b8e10cf0462a45628ce607c80777ad65b920f1deb38ae6e268ce6ce6` |
| `w5/W5-RESULT.md` | `360ce00d5c4f3c21f31ce5b1153ed29cedf376a913966f4ce868d7eb3b54584a` |
| `w5/host-stage/cv-w-launch-w5.log` | `7afbf691fccb203a0f655ddde7c2b6d476a573b14b5baa0bc70eb9f8b4c27279` |
| `w5/host-stage/cv-w-verdict-w5.json` | `0636cb52cc0d3ce6d4a9490c308d94d26843590d303f22bc98cf79cefa0a99f0` |
| `w5/run/convergence-w5-r1/campaign-result.json` | `c440355c5a33576007fa9e46a33e1b23dd0a1b938b8c53f70ab3dbbdec5afff0` |
| `w5/run/convergence-w5-r1/executor-foxfire-convergence-w5-v1/plan.json` | `bfcf83357b83a841b28b8aae19c6f62d3fa2f63b2492fc06c4115a581d24801a` |
| `w5/run/convergence-w5-r1/executor-foxfire-convergence-w5-v1/result.json` | `b2261903795ff30a11962b7088f439e43d45a1ccb5040614c3fb6da1c9349d5c` |
| `w5/run/convergence-w5-r1/gates/CV-HW-conversation-snapshot-test.verdict.json` | `ff4f43b64d431068d19823fbb0023d61ae05a729d42eee56194a4d3ce07ff761` |
| `w5/run/convergence-w5-r1/gates/CV-HW-mem256.verdict.json` | `deaceb7fc53ec3aabb26532d52399b80003fd06683283014adc817ea80ef557c` |
| `w5/run/convergence-w5-r1/gates/CV-HW-occ-fp32-64k.verdict.json` | `90ed86b2feb95ad1e4b6233f25e4427ff6cafe1ae874d2d3b433af1c10e0cd0d` |
| `w5/run/convergence-w5-r1/gates/CV-HW-occ-fp8-64k.verdict.json` | `040993da78786441303423617261560ecc2a2873af8ceca8aed8f0e3d493576b` |
| `w5/run/convergence-w5-r1/gates/CV-HW-pool-fp32.verdict.json` | `56471824affded666d46c2d5479fe1ecb0574ab40f53351873685e4c7e498244` |
| `w5/run/convergence-w5-r1/gates/CV-HW-pool-fp8.verdict.json` | `b59bd73dcad60e308e7deeacb9008a6b69b14ef439c0991e72cf040b2a4ff83b` |
| `w5/run/convergence-w5-r1/gates/CV-HW-qsa-scores-parity.verdict.json` | `348c62c0d73b8efe086fd9c65dc0acdff8b696f47125656e824b486c28b0334d` |
| `w5/run/convergence-w5-r1/gates/CV-HW-ret-fp32-128k.verdict.json` | `f0ec92f62b084e8c03c2707813eb3abe23a9869f75b025e7cb1c9b2f8b20dd6c` |
| `w5/run/convergence-w5-r1/gates/CV-HW-ret-fp32-256k.verdict.json` | `4238fee05ab5a6f57a6d35aadc6fce4b5bd9a10db47214427247ef2d990cdd62` |
| `w5/run/convergence-w5-r1/gates/CV-HW-ret-fp32-64k.verdict.json` | `27fb3c31d197b52c3ad04088c3be6d27a9acd6072fef72a6389aba0e392bddd0` |
| `w5/run/convergence-w5-r1/gates/CV-HW-ret-fp8-128k.verdict.json` | `9437b502605c386e3e9a5e2d9d7d9922f3e52a3c2caaf03a13bc2df3638fbc2f` |
| `w5/run/convergence-w5-r1/gates/CV-HW-ret-fp8-256k.verdict.json` | `42d25965df0a628ff410ee583a2e79a4bc55c43eb0673f922f3c008bc4693717` |
| `w5/run/convergence-w5-r1/gates/CV-HW-ret-fp8-64k.verdict.json` | `f6d3c836266e48f22ea4233b6f2891a913239986face3adbb9ead0a78a7ac5a4` |
| `w5/run/convergence-w5-r1/gates/CV-HW-snapshot.verdict.json` | `2e15c2e117f7c0974c0553068eb1b47ce6adc9d85287d91eb5e29c803df6bc0c` |
| `w5/run/convergence-w5-r1/gates/CV-MS-u7-c133.verdict.json` | `4c91e16f0c700d1474973157c9fd3d5f5ba236a67339708756299bc8514e8971` |
| `w5/run/convergence-w5-r1/gates/CV-MW-accept.verdict.json` | `ae34f696eb5963528d8c4bd1d8b3103b79eebb3c2866d872d36dff2d47304171` |
| `w5/run/convergence-w5-r1/gates/CV-MW-mem.verdict.json` | `dfe570ea642e3a4b56eb0c85f733af4c1b7a6e26f815b64ef7dcee47d4778dd8` |
| `w5/run/convergence-w5-r1/gates/CV-MW-rollback.verdict.json` | `6c07666910b9d1e962eaac58ddfd7e67fa888e3445c2995b8e5ee7b761193f15` |
| `w5/run/convergence-w5-r1/gates/pre-w5.verdict.json` | `0523bc29afff0ba0e31064b601d0fcb52e4b0c13a0c91b575c23e9a81d695c3d` |
| `w5/run/convergence-w5-r1/gates/summary.json` | `cf8084c43013e66e1e4917cff562c202b3a0555c3c636cc2eb912e9180cb5f7e` |

Per-cell raw files (`requests.json`, `outputs.json`, `server.stdout`) hashes are in `results/phoenix/convergence/convergence-analysis.json` (sha256 `a9eb1e97697b118bea4be5fab706946e70f85bb413f0cafea23e0ed9c9bdc692`), together with the draft-log, bench and nsys SQLite hashes:

| Raw evidence | sha256 |
|---|---|
| `w1/run/CV-MTP-old/s2.draft.log` | `0690698403ab2d7f588da3682260ef1093ff5de277a1336cb2f76a42ecb08477` |
| `w1/run/CV-MTP-old/s4.draft.log` | `2ee4128bff81cf6220a32f0c9364a10490c6ce746953e6c0b94a25e844055b25` |
| `w1/run/CV-MTP-old/s8.draft.log` | `293a057dba07930eb65bbc64656c566a575360b7a6c007a1120e45b0a45b6541` |
| `w1/run/CV-MTP-new/s2.draft.log` | `53a312fa5f278ae35fd74bc900ab4197b8cce1387a459296764240a551cf9d7c` |
| `w1/run/CV-MTP-new/s4.draft.log` | `33814ba265d8b442a6820ac30dabb4480c641710d259c28d8999bab0af27bc5b` |
| `w1/run/CV-MTP-new/s8.draft.log` | `1279593d1fddbaf34a0b81a69775660a9a7a2bda3f9cf8fed2400fe044723c12` |
| `w1/run/CV-MTP-old/bench.json` | `67e57ab81066bbc92423a6be3604574d64a48e80210d01e1ec7fe5dc9db1f93c` |
| `w1/run/CV-MTP-old/s4/bench.json` | `b6f665b481787999edd5911016f8bbb5cddda6a0f53a92ff921f4456171b9b0f` |
| `w1/run/CV-MTP-old/s8/bench.json` | `5617c551325efe0f27b1819961f08270176d9330a4b2514cb837a1537aeadafc` |
| `w1/run/CV-MTP-new/bench.json` | `e32346d3cb5a113c6b04937bd9113baeeeedf1ecc9ce712fd8ce0fcf494d3d9b` |
| `w1/run/CV-MTP-new/s4/bench.json` | `49d9a5a408d93df0524a9dfe2d1809fbf7859fc5c5d1b3c1393ee9ae0b29d0b9` |
| `w1/run/CV-MTP-new/s8/bench.json` | `be4fcb9cb65924e108955eaa6ecf97643a013cd6ccd2225ef74a549bd95e5094` |
| `w3/run/convergence-w3-r1/CV-GL-nsys-ba-n2/CV-GL-nsys-ba-n2.sqlite` | `16bee23f9dfdc9f23e1c86aa168027c49541b12d10384296aa037168efe92ce7` |
| `w3/run/convergence-w3-r1/CV-GL-nsys-ba-n6/CV-GL-nsys-ba-n6.sqlite` | `d540f36c6e3ae305b6a8b62f75fadff341f858691f54710d72e4e0d1898a8b4e` |
| `CV-GL-128k-ba/requests.json` | `d38ee47ae8f5d2dca8a2f76e0079b11e778d9af4f894866d91faeed055b62f2c` |
| `CV-GL-128k-ba/outputs.json` | `a01116614f2c66e36fd6dfcfa14f210b9447cc8cc09a54a5d8aa73e55a979bfa` |
| `CV-GL-128k-ba/server.stdout` | `d97f95c0ee054b10e15fd5cc321b8872bcdfe999c725ad616a38f2dbb661070d` |
| `CV-GL-ba-16k/requests.json` | `dfacfe114d6a034094790822e5c7797fd21775d34be319cb62dd93b6b79f4451` |
| `CV-GL-ba-16k/outputs.json` | `eb9a4ce2e06a40c0d0dda843efac54c2b5b0b96bd1d79f5589aa15e5f986a62a` |
| `CV-GL-ba-16k/server.stdout` | `085087621d331656fd8f91cee03cf661674eda1f33ebda409c99322bf38a5aaf` |
| `CV-GL-ba-64k-hi/requests.json` | `22a2dc4691eaf04625da10c4e8be561e8f0d5cab1810af6dfeb85b457fd21cd5` |
| `CV-GL-ba-64k-hi/outputs.json` | `afd0580c0c518faa0de2cec2057c17a211c34c8678f72f30794243527f9e3c61` |
| `CV-GL-ba-64k-hi/server.stdout` | `3a9e9a3bb7da5476492f4d62ff1c7d29feabcb143558aadd1a965fc5f709cdeb` |
| `CV-GL-ba-64k-lo/requests.json` | `eda49f0a223533f7cf457e7c9b01abea4b12a68b7549b3d11f2084beafd9bbe0` |
| `CV-GL-ba-64k-lo/outputs.json` | `42fa350b8d811a68fb57bf4dcc28a0d31ac7af5e1fca31f5ecfa6be1c596074b` |
| `CV-GL-ba-64k-lo/server.stdout` | `99c7eccd23e68c1ea2564783b53cd39c02961a35b6fa9695e6a03c19fd944ae4` |
| `CV-GL-nsys-ba-n2/requests.json` | `fd594085d9ff4efba75bf2de58170b06dd8066e49a1575eb01550bb83df5bafa` |
| `CV-GL-nsys-ba-n2/outputs.json` | `40f9ef019f77d5698d92dccfae688c0b5346d1784a47b31f9a53026873d24709` |
| `CV-GL-nsys-ba-n2/server.stdout` | `1f877d94e21fcf9213c254a76efe38993c7e45063b1f4f1ebaf738f66b881522` |
| `CV-GL-nsys-ba-n6/requests.json` | `1a5f7186822812a2cd867b1b4f439de2d77b4d14aee3941673ce246b3b2dc65a` |
| `CV-GL-nsys-ba-n6/outputs.json` | `0128c6e750a1879383f6c29f36a7fe20397f0f167c62df11d50e2165d24a0900` |
| `CV-GL-nsys-ba-n6/server.stdout` | `0f7e164c4fd684d8376cb0ed9e90462d98f09ab84c0969484ca4508a1c229423` |
| `CV-GL-spec-ba-16k/requests.json` | `3b1207da56bb429151c9d69eb66fad23d0264c8b445cffb0008bf846c974007a` |
| `CV-GL-spec-ba-16k/outputs.json` | `eb9a4ce2e06a40c0d0dda843efac54c2b5b0b96bd1d79f5589aa15e5f986a62a` |
| `CV-GL-spec-ba-16k/server.stdout` | `8d90e998ec7baa813f95d0e93fc90487ac26e239e852539be63f0046f770d4aa` |
| `CV-GL-spec-ba-64k-hi/requests.json` | `72d72468e525f9028ca4ddcd9bc7a22aa7db0eeaf54ed9851b44c93fbac72aa6` |
| `CV-GL-spec-ba-64k-hi/outputs.json` | `afd0580c0c518faa0de2cec2057c17a211c34c8678f72f30794243527f9e3c61` |
| `CV-GL-spec-ba-64k-hi/server.stdout` | `df40c5a6e3325702899dc104d5e20a71bf8740b987a21983de67333c52f7e307` |
| `CV-GL-u7-16k/requests.json` | `0bd5c04010cc047b443497e907d8b884cafe80e976230f18410d20efb7eb1532` |
| `CV-GL-u7-16k/outputs.json` | `eb9a4ce2e06a40c0d0dda843efac54c2b5b0b96bd1d79f5589aa15e5f986a62a` |
| `CV-GL-u7-16k/server.stdout` | `c7ca02ba29f0276e1afeb3eb5cd26b20ecedab33a3abf5f30da2184ec423fa7f` |
| `CV-GL-u7-64k-hi/requests.json` | `8ee14d2dd6f7ea7d20fd83a626bd7c5a8c901d9583e4f31592321812a5716b1b` |
| `CV-GL-u7-64k-hi/outputs.json` | `afd0580c0c518faa0de2cec2057c17a211c34c8678f72f30794243527f9e3c61` |
| `CV-GL-u7-64k-hi/server.stdout` | `0f9f718b3971c31f148334cf314ce1d690411413a37810cd50696fcaa20d81f3` |
| `CV-GL-u7-64k-lo/requests.json` | `40a1f859db8c45e1e89a1c7d04ea582793718faffe83495873298e399d828495` |
| `CV-GL-u7-64k-lo/outputs.json` | `42fa350b8d811a68fb57bf4dcc28a0d31ac7af5e1fca31f5ecfa6be1c596074b` |
| `CV-GL-u7-64k-lo/server.stdout` | `efd8f474d48fedd90b6f0ce2c2769b861052da1770b85d0a8546c0a13e352a7f` |
| `CV-GL-u7i-16k/requests.json` | `438a6326d1c9ba99e3845d1a59cc8bab444f6dfa41cbef4f02188c7ae8cb7714` |
| `CV-GL-u7i-16k/outputs.json` | `c23417b1e6ad84035f30e7eaaa617cb09513df8b94b7e0e997efc69d340e4868` |
| `CV-GL-u7i-16k/server.stdout` | `ac2eeff240d55d09735fa1bdedd600e0702a06e55bfbb2444d3e7f562e0f0889` |
| `CV-GL-u7i-64k-hi/requests.json` | `ae238d50dfcdc3f6eae88fbc135717c60733ed4651b269d79a3cbfa9076914f3` |
| `CV-GL-u7i-64k-hi/outputs.json` | `3bd144af1d327c53342107c6e0c27ddef862236931196a5b3ad3536817f92137` |
| `CV-GL-u7i-64k-hi/server.stdout` | `8eed0a0bec17f526080a667206bfe0d9b4d6bf338c8322d258f8e81d2da9c955` |
| `CV-GL-u7i-64k-lo/requests.json` | `cf2b902d5168603fea8331f9557397e86f61aef626e887ec4bb50c43a79c42ab` |
| `CV-GL-u7i-64k-lo/outputs.json` | `fe7e70de1bf690d8162580453602ba65f84145726329aeb349df4ca9261c9193` |
| `CV-GL-u7i-64k-lo/server.stdout` | `6c3c0e62aed877ea1911a001eaee8cc329f699904d80972da16366b2d3783235` |
| score.tsv `c1024-a` | `7f6e69ff64e8e9864316448c5d437040422312dfa145b61b78f8f38c094f7a0d` |
| score.tsv `c1024-b` | `7f6e69ff64e8e9864316448c5d437040422312dfa145b61b78f8f38c094f7a0d` |
| score.tsv `c256-a` | `4375b426cc7d9941a13407e96a36e3718eb64d8d38eba4492610335bca3b7cd0` |
| score.tsv `c256-b` | `4375b426cc7d9941a13407e96a36e3718eb64d8d38eba4492610335bca3b7cd0` |
| score.tsv `c8192-a` | `4f24e8fad8eb9de32724bfe6e312ad2294bf20fdea9fdd775a3e2dec09072c11` |
| score.tsv `c8192-b` | `4f24e8fad8eb9de32724bfe6e312ad2294bf20fdea9fdd775a3e2dec09072c11` |

## Appendix B. Reproduction

`python3 tools/phoenix/convergence_results_analysis.py --exec .agents/tasks/foxfire-convergence2/exec --breakout .agents/tasks/foxfire-breakout/exec --out results/phoenix/convergence/convergence-analysis.json` (CPU only, 16 workers, no network).
