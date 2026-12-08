# FOXFIRE BREAKOUT results (W1 + W2, 2026-12-07 PST)

All performance numbers here are DIAGNOSTIC and UNQUALIFIED. No candidate is promoted, no service was replaced, and the original Stage 1 verdicts (S1-06 fail, S1-09 fail/SUSPECT, S1-11 fail) stay as recorded. This document answers directive section 9 of `.agents/tasks/foxfire-breakout/execute-directive.md` (sha256 `58ad58be05aef710f356b00db93a90cd3891f469f695996503698416b4778d89`). Labels: [M] measured in a result tree, [C] computed from measured values, [I] inferred, [N] not measured.

Source evidence (git-excluded, under `.agents/tasks/foxfire-breakout/exec/`): `w1/`, `w2/`, `hawkeye2/`, `mtp1207/`. The local verdict files were compared by sha256 against `root@192.168.133.3:/var/lib/foxfire/runs/breakout-w{1,2}-r1` (read-only): W1 11 of 11 and W2 18 of 18 identical.

## 0. Corrections to earlier reports (read first)

1. **Pooled probe did not exercise pooling.** `BO-MS-hw-pool` runs `basalt generate`, whose stderr says `basalt generate: warning: 4 slots are off: it needs --serve` (`BO-MS-hw-pool/greedy_short.mr4.r1.stderr`). `--max-running` is ignored in generate mode, so the identical allocation at 1, 2 and 4 slots (per-slot overhead 0 B) says nothing about pooled per-slot cost. The earlier report treated it as an allocation-only probe; it is not a probe of slots at all. [M]
2. **Pooled FP8 indexer saving is not demonstrated.** No serve-mode cell ran `--indexer-fp8`. The FP8 slope is a single-state generate-mode result only. [M]
3. **HAWKEYE2 is not a behavioural fix.** Patch 0040 already carried all four #1739 follow-up commits, so BREAKOUT_FINDINGS section 5 was wrong for the built HAWKEYE. HAWKEYE2 differs by a docs line and its identity (section 8).
4. **"16K context" in GRIDLOCK means configured context.** Every GRIDLOCK request had a 50-token prompt, a 512-token output cap, and `occupied_context_tokens_max` 562. The rates are for short occupied context. [M]
5. **Validator fields that mislead:** `effective_chunk_reported` holds the prompt token count, not the chunk size (use the engine line `prefill N tokens in K chunks`); `flips: 0` in BO-09-dx does not capture the top-1 change at position 1083; `native_fp4_prefill_kernels_seen` is empty only because its family map lacks the `basalt::prefill::fp4::*` names.

## 1. S1-09 earliest observed divergence (W1, BO-09-ab, U7/R0, `--kv fp16 --spec 2 --mtp-max-t 1`, ramp_1024, 1,051 prompt tokens, 64 generated)

- Engine log confirms the chunking per arm: 2 chunks at `--prefill 1024`, 5 chunks at `--prefill 256`. [M]
- **Earliest observed divergent stage: generated token ids, output position 32 of 64** (chunk 1024 vs 256). [M]
- Dumped stages that were byte-identical between chunk 1024 and 256: final-residual dump (32,776 B, sha256 `5f291d23f17127e22adb5049f5bef0cae64f619a0a05125255611d775c88c8d1` in the base arm) and head-input/mixed dump (8,192 B, sha256 `9f1dcbc35c350d6027f98be0f5c8b43b42ca52b7604459c0c42be3aa88913d47`). Each dump is a single vector, so it covers one position and does not show hidden state at position 32 or in the prefill KV. [M, I on coverage]
- **Routing: not observed.** The U7 engine accepts `--dump-routing` and writes 0 bytes in all 8 runs (sha256 `e3b0c442...b855`, the empty-file hash). The cell verdict `fail` comes from that missing evidence. Routing is **not** named as the cause. [M]
- Fixed expert placement (`--diag-fixed-experts`): `fx1024` equals base; `fx256` differs from base and `fx1024` at position 32. Fixing placement does not remove the chunk difference. [M]
- **Deterministic, not nondeterministic:** all four repeat pairs (base, c256, fx1024, fx256) are bitwise identical in ids and every dump. [M]
- Kernel difference between the two arms (nsys, section 3): chunk 1024 runs native FP4 prefill kernels and chunk 256 runs MMQ only, so the arms run different expert matrix-multiply families during prefill. That can change prefill KV contents without changing the single dumped vectors. This is a candidate mechanism, not a demonstrated cause. [I]
- Teacher-forced scoring (BO-09-dx, spec 0, 64 rows): repeats bitwise identical at 256 and at 1024. Chunk 256 vs 1024: max |dNLL| 0.507 at position 1114, max |dlogprob| 2.71. At position 1083 (target token 1149) the top-1 token changes: chunk 1024 gives the target (margin 0.049 nats), chunk 256 gives token 1 (margin 0.328 nats). [M]
- Reading: deterministic chunk-dependent arithmetic. No nondeterministic execution seen in any repeat. Prefill 1,052 tokens: 2,512.6 to 2,544.8 tok/s at chunk 1024 (warm), 1,980.8 to 2,002.3 at chunk 256, first cold run 213.8. Min free VRAM 10,880 MiB. [M]

## 2. S1-06 corrected scoring (W1, BO-06-w3 vs BO-09-dx-c1024-a)

Width-3 verification scoring (`ppl_t=3`) is bitwise identical to the supported width-1 scorer: 64 rows, max dNLL 0.0, 0 flips. The original S1-06 failure (no `--diag-logits` file, defect D1) was an instrumentation gap; the supported path works. Scope: one prompt, 64 rows, chunk 1024. [M]

## 3. Prefill throughput by chunk, effective chunk and kernel families

U7/R0, NVFP4 KV, `--spec 2` (the cell text says speculation off; the frozen argv carries `--spec 2 --mtp-max-t 1` and was left as frozen), fresh process per run. Effective chunk = engine log `prefill N tokens in K chunks` (final chunk partial). tok/s are harness prefill rates. [M]

| Chunk | 32K chunks | coding_32K tok/s | reasoning_32K tok/s | 128K chunks | 128K tok/s (coding_128K, 1 run) |
|---:|---:|---:|---:|---:|---:|
| 256 | 126 | 3,866 | 3,989 | not run | |
| 1024 | 32 | 8,828 | 9,180 | 127 | 9,445 |
| 2048 | 16 | 12,241 | 12,358 | not run | |
| 4096 | 8 | 13,075 | 13,062 | 32 | 14,511 |
| 8192 | 4 | 13,290 | 13,402 | 16 | 14,841 |
| 16384 | 2 | 12,949 | 13,099 | 8 | 14,938 |

- 32K prompts: coding 32,249 tokens, reasoning 32,190 tokens. Repeats (BO-PF-rep, 2 runs per prompt) agree within 1% at 256 (3,866 to 3,975), 4096 (13,055 to 13,129) and 8192 (13,293 to 13,343). Best 32K chunk 8192 (3.4x chunk 256).
- 128K prompt: 129,957 tokens, one run per chunk, no repeats. Fastest 16384 (14,938), 8192 within 0.6%, 4096 within 2.9%. Engine-log rates are 14,591.5, 9,460.2, 14,966.5, 15,160.5 tok/s for 4096, 1024, 8192, 16384. Decode after prefill 140 to 146 tok/s. Min free VRAM 9,582 MiB. Main KV 1,022.9 MB and draft KV 91.6 MB at 130,048 cells.
- Tokens: at 128K the first 8 generated ids are identical across all four chunk sizes. At 32K (16 ids) repeat pairs are identical; against chunk 256 some chunk sizes differ from token 3 to 13 (coding differs at token 4 for 1024, 4096, 8192, 16384 and equals 256 at 2048; reasoning differs at 3 for 1024 and 13 for 2048, equal at 4096, 8192, 16384). 4096 and 8192 give the same ids. Eight tokens at 128K are too few to compare with the 32K result.
- **Native FP4 dispatch confirmation (W1 nsys, kernel launch counts) [M]:**
  - 1,052 tokens, chunk 1024: `basalt::prefill::fp4::gemm_kernel` 808; fp4 plan/quantize/rebase 404/444/404; `mul_mat_q` 428.
  - 1,052 tokens, chunk 256: no `prefill::fp4` kernels; `mul_mat_q` 2,816 and `mul_mat_q_stream_k_fixup` 2,791.
  - 32K, chunk 256: no `prefill::fp4` kernels; `mul_mat_q` 119,450.
  - 32K, chunk 4096: `basalt::prefill::fp4::tma::kernel` 1,280; fp4 quantize/plan 960/320; fused count/place/scan 320 each; `mul_mat_q` 96.
  - Native FP4 prefill engages at chunk 1024 and above and does not run at 256. The engine startup line reads `prefill MMQ` at every chunk, so it is not evidence of the path. Dense projections use cuBLASLt `nvjet_sm120_*` and `dense_tc_*` at every traced chunk.
  - **Not traced:** chunks 2048, 8192, 16384 at 32K, and all 128K runs. FP4 dispatch there is inferred from the rate step, not observed. [I]
- Gate-B note: W1's plan stopped at `gate-B` (frozen 10 s timeout, needs 42.5 s on esnixi), which skipped BO-PF-128K in W1. W2 re-ran BO-PF-128K with its own gate and imported W1's BO-PF-32K verdict (sha256 `cf953ad55e7082986c265a1f217fb651fd6121e6320da132202e233d2e58c919`) unchanged.
- R0-MODERN rule (BREAKOUT_FINDINGS section 8): best 32K chunk 13.3K to 13.4K tok/s is below the 15K trigger. The 128K best is 14.9K. The nsys attribution of dense dequantization time was not computed here; the trigger's second condition is open.

## 4. U7 vs BATCH-A concurrency (W2, 2 sessions, `--max-running 6`, `--spec 0`, configured ctx 16,384, 3 bursts each, seed 20260101)

Aggregate = server decode rate in the saturation window (median of 3 bursts is the verdict figure). Per-session = server `tg` rate per request. [M]

| Cell | Engine | KV | Agg tok/s (3 bursts) | Median agg | Per-session tok/s (median burst) | Overlap | Min free MiB |
|---|---|---|---|---:|---|---|---:|
| BO-GL-u7-nvfp4-n1 | U7 | nvfp4 | 342.1, 358.3, 358.2 | 358.2 | 358.3 | 1.00 | 10,872 |
| BO-GL-u7-nvfp4-n2 | U7 | nvfp4 | 327.8, 341.3, 345.6 | 341.3 | 165.6, 175.7 | 0.93 to 0.94 | 10,636 |
| BO-GL-ba-nvfp4-n2 | BATCH-A `12e78e2b` | nvfp4 | 439.3, 462.5, 462.2 | 462.2 | 222.7, 239.8 | 0.88 to 0.94 | 7,416 |
| BO-GL-u7-int8-n2 | U7 | int8 | 442.8, 458.8, 462.4 | 458.8 | 226.0, 232.8 | 0.92 to 0.97 | 7,642 |

- Ratios [C]: BATCH-A / U7 NVFP4 n2 = 1.354; BATCH-A / INT8 n2 = 1.007; BATCH-A n2 / U7 n1 = 1.290; U7 n2 / U7 n1 = 0.953. Mean per-session rate at 2 sessions: 170.7 (U7 NVFP4), 231.3 (BATCH-A), 229.4 (INT8), against 358.2 for one session. Whole-request wall rate is 165 to 170 tok/s aggregate in all 2-session cells (it includes TTFT and the thinking cap), so the aggregate gain is a decode-window gain.
- Active sequence overlap: all four cells record 3 of 3 bursts with valid overlap; overlap fraction 0.88 to 0.97. Attribution `exact` in every burst. The `numerator_outside_interval` flag is set on every request and is retained.
- **Packed-path execution: not directly observed.** W2 had no nsys cell and the server log has no packed-path line. The evidence is indirect: overlapping decode intervals with a 1.35x aggregate step over the unpatched NVFP4 path and a match to the INT8 path. U7 INT8 is the "packed" control only by that same indirect evidence. [I]
- **Numerical differences:**
  - The engine's own segmented-batch parity check (`BO-GL-parity-ba-n2`, `BO-GL-parity-u7-fp16-n2`) prints `DIFFERS` in every round (20 lines each) and exits 1 on both BATCH-A and the U7 FP16 packed control. The check did not complete and cannot discriminate, so **no bitwise parity of BATCH-A windows is claimed**, and it is not specific to BATCH-A. Cause not investigated. [M]
  - Isolation and rollback on BATCH-A (`BO-GL-iso-ba`): six simultaneous sessions, a reused slot, and natural speculative rejection all report 0 mismatches against the solo runs and 0 failed assertions (reported cached tokens 7 to 1,030 per session). Min free VRAM 7,066 MiB (the window minimum). [M]
  - Output ids of the U7 and BATCH-A 2-session cells were not compared with each other. [N]
- Reading: a successful batch admission alone is not a performance claim. The measured step is aggregate decode throughput at short occupied context with a short 512-token output; BATCH-A does not exceed the INT8 ceiling (1.007x). The 60% INT8 ratio is an exploratory screen only. By arithmetic BATCH-A (462.2) is above 60% of INT8 (275.3) and above U7 NVFP4 (341.3), so the rule would read "promising"; the gate step `BO-GL-promise` was **not run** (dropped to fit the 6,000 s cap).
- **4- and 6-session performance scaling: not run.** The conditional BATCH-A 4 and 6-session cells were removed from W2 with the promise gate. Six-session behaviour exists only as the correctness cell above (isolation, no throughput). [N]

## 5. FP32 vs FP8 indexer allocation (W2, generate mode, single state, same HAWKEYE2 binary `dda21214...`)

Allocation = `basalt load: kv` bytes at the allocated `--max-context`; prompts are 33 tokens, so slopes are bytes per allocated position, not per occupied position. Fits are exact (R² 1.0, residual 0) for main and draft KV over 8,192 / 32,768 / 65,536 / 131,072 cells. [M]

| Quantity | U7 FP32 (reference) | HAWKEYE2 FP32 | HAWKEYE2 FP8 | FP8 vs FP32 |
|---|---:|---:|---:|---:|
| Main KV slope, B/position | 7,300 | 7,300 | 6,340 | -960 (-13.2%) |
| Draft (MTP) KV slope, B/position | 704 | 704 | 608 | -96 (-13.6%) |
| Main + draft, B/position | 8,004 | 8,004 | 6,948 | -1,056 (-13.2%) |
| Main fixed, B | 73,591,808 | 73,591,808 | 73,584,128 | -7,680 |
| Draft fixed, B | 3,552 | 3,552 | 2,784 | -768 |
| Main KV at 131,072 cells, B | 1,030,417,408 | 1,030,417,408 | 904,580,608 | -125,836,800 |
| Draft KV at 131,072 cells, B | 92,278,240 | 92,278,240 | 79,694,560 | -12,583,680 |
| Verify buffer | about 102.5 MB fixed, 4.3 B/position (R² 0.978) | same | same | none |
| Min free VRAM, MiB | 10,078 | 10,078 | 10,332 | |

- U7 FP32 and HAWKEYE2 FP32 allocate byte for byte the same at every point, so the saving comes from the FP8 indexer representation and not from the newer engine. [M]
- Expert cache: 18,124,761,989 B, 10,240 slots in every run at every context (also in the 128K prefill runs). The count equals the size the expert profile was built for, so the cache is capped by the profile and was never shrunk. Expert displacement by KV growth was **not exercised**. Load log reported 26.6 to 27.4 GiB free before the cache and 1,024 MiB reserved. [M, I]
- Indexer representation and stride: the engine logs no indexer-stride line (searched all generate stderr). Only the byte slopes above exist; a one-byte representation is [I] from the 960 B per position difference, not a logged stride.
- `--mtp-window 8192` (issue #1798, U7, unpatched): draft KV bytes are identical with and without it at 65,536 cells (46,140,896 B) and 131,072 cells (92,278,240 B), confirming the unpatched flag bounds nothing without `--kv-resident`. The only difference is the engine's "draft layer loaded" VRAM, 306 vs 312 MiB at 64K and 350 vs 356 MiB at 128K (6 MiB each); cause not investigated. The bounded-KV patch was not built or run. [M]
- Draft KV is linear in allocated context: 704 B per position (FP32 indexer) or 608 B (FP8). Six agents at 262,144 positions would hold 1.11 GB (FP32) or 0.96 GB (FP8) of draft KV unbounded. [C]
- Prefill rate in these 2-token generate runs (about 71 to 74 tok/s, 32 prompt tokens) is not a prefill throughput measurement.

## 6. Pooled multi-session behaviour

- Generate-mode pooled probe: invalid for slots (section 0, item 1). Load-time allocation was identical at max-running 1, 2, 4 only because the flag is off in generate mode. [M]
- Serve-mode evidence (BATCH-A and U7 servers, `--max-running 6`, ctx 16,384): the engine printed `kv 0.4/1.3GiB cuda0 elastic slots=6` for NVFP4 (U7, BATCH-A) and `kv 0.4/1.8GiB ... elastic slots=6` for INT8, with `slots 6 x up to 16384 ctx, others queue`. The meaning of the two figures was not decoded here (the first is read as in use, the second as the elastic budget). [M]
- Six simultaneous sessions ran on BATCH-A (isolation cell) with no failed assertions, at short occupied context. Pooled FP8 allocation and conversation snapshots on HAWKEYE2 were not run; the two HAWKEYE2 pooled-ownership and scoring-parity tests are GPU-labelled and were compiled but not executed. [N]

## 7. Six-agent context capacity: PROJECTED, not demonstrated

Computed with `breakout_validate.py capacity` on the local W2 tree (read-only). Terms: free after reserve 10,529,800,192 B (Stage 1 S1-01 minimum free 11,066 MiB less the 1,024 MiB reserve, experts resident); fixed 834,250,240 B (5 extra sessions x 66,186,752 B, plus 360 MiB batch-window and 120 MiB granule upper bounds that remain unmeasured). [C]

| Indexer | Main + draft B/position | Pool positions | Per agent (6 agents) |
|---|---:|---:|---:|
| FP32 (U7 and HAWKEYE2) | 8,004 | 1,211,338 | 201,889 (about 197K) |
| FP8 (HAWKEYE2) | 6,948 | 1,395,444 | 232,574 (about 227K) |

- Under this model six 256K agents (1,572,864 positions) do not fit with either indexer, and FP8 buys about 15% more positions. This extrapolates single-session slopes and Stage 1 constants and ignores any pooled overhead, which is unmeasured (section 6).
- **Demonstrated simultaneous occupancy:** one session allocated and prefilled at 130,048 cells (main 1.02 GB, draft 0.09 GB; min free 9,582 MiB); six concurrent BATCH-A sessions at short occupied context (min free 7,066 MiB). No run held six sessions at long occupied context, and none was forced. [M]

## 8. Identities and evidence hashes

**W1** (U7/R0, host `/var/lib/foxfire/runs/breakout-w1-r1`):
- Manifest `cec5ae1e7c39b83fe9abde3b30c53e32aa46f56a103efbda9200d1ae700e3773` (unchanged before and after). Plan `foxfire-breakout-w1-v1`, sha256 `f01b059ea22d6432fe53f4ebb4a32ee941fdc6f28b827a279bbcfad45aeac87c`.
- Authorization `2f1a11a99b244ccaa489c19c7d1bba53`, recorded 03:07:07Z, consumed 03:08:08Z; cites `execute-directive.md`.
- Tree archive `9a1ee017ca518dfdd39c1c7fd8f9b671f7fda2ae58c2cba3459eb8494542ac81` (commit 5975e08); tree content hash excluding `__pycache__` `2e7613f7eff46ba59ca021609dbe255cfa2308e3a5f5b3db6d9bd737defdf50c`.
- U7 `bin/basalt` `8ca943963fa98714222b98fc0c8e514b99b30cb58d94ea4b788dc21846991297`. Pack R0 sha256 `6dd4272abd94d718be6436c9ebd5400fd3cc23f45afe9d4b64b940a0303f45aa`.
- `campaign-result.json` `92f34db6bd868aeb225ab2bcf856763bed1d0c6d6342e00b7ff66b1b565897f0`; verdicts: BO-09-ab `7eaba1a2ac319e6da073bb867c02a7aca89f7775187ce98684e58bda2fa6bd34`, BO-06-w3 `85e22556f9c13bf09dfa4e6b41610b8048bfff9fe20e5e28e29e8793364afe92`, BO-09-dx-c1024-a `60cb5f77fb34f33bdeb673716cea2855bb97567e5e885ae1f8ea4ac250a4c5f8`, c1024-b `a8a5d74e484aef954c52c55fc55ca82507f38aa203c00ece179df2773250c995`, c256-a `7210da7e51e7929efa4113bd678afebf302d097ef0b04c6d2b7df487e10b87b2`, c256-b `32b10534aae21f76d71dc1ded1518915f07cc28cbf5ed6ac05e5f1bae5537a46`, BO-PF-32K `cf953ad55e7082986c265a1f217fb651fd6121e6320da132202e233d2e58c919`. Record `exec/w1/W1-RESULT.md` `0377865fc44ee10b8e9933be0fadb561ce2d4462963b084e11e2706bef79ee3c`.
- Plan status `failed` at gate-B (frozen timeout 10 s); BO-PF-128K and the summary step did not run. All experiment cells exited 0.
- Scripts: `bo-authorize.sh` `68709b43c4a693d8014442b8eb0b9d36c7c37546d9f0142c083c01cd2b68dc2c`, `bo-window.sh` `350abda0bd9059d89866ef307ed5b211fff0772d86a613ca0c2a6e84c775bc5e`, `bo-run-sequence.sh` `43931880c520a44a1f4e2d036bf5662d3474e78f5bac353ae7071636693c842c`.

**HAWKEYE2** (CPU build, gremlin-1; record `exec/hawkeye2/HAWKEYE2_RECORD.md` `944496b5e7ad712d1f0b74d0e1cdcd712b8688b85c8ed996327485ac7b3b6db7`):
- #1739 head `7a3cd03d5f808405e2a478617f3e6c776e3898dc`; four commits beyond `e9633b6e`: `5e879bda850b7908590279e453ba04cf3b63c0c6`, `31df609c4ea63f8d3a6424ccf81823b3f8c7d96e`, `9964cdc3f1a34fff908b2eaf67dc077e4f43bb62`, `7a3cd03d5f808405e2a478617f3e6c776e3898dc`. Patch 0040 (sha256 `02107a85d3d9394ca3731df5eadbeb5823ef3161c55bac6c75119eb5c3cd3ffa`) already carries them; patch 0041 adds only the `docs/models/qwen4-35b-a3b.md` sentence.
- Branch `ascension-hawkeye2` commit `b20e4d3`; flake outputs `basalt-up07-hawkeye2`, `basalt-up07-hawkeye2-cpu-tests`.
- drv `/nix/store/8z24k3qy3n03kn5k3q4dgaxabc3j33i2-basalt-qwen4-up07-hawkeye2-0.7.0.drv`; out `/nix/store/f684c4asqqcb8cfsmi0j92xniqwz81i6-basalt-qwen4-up07-hawkeye2-0.7.0`; narHash `sha256-YkauWz5DafNEZMv+vH8crx85zahz9oae8R7iJlq454w=`; closure 18 paths, 1,052,533,984 B.
- `bin/basalt` `dda21214b154f6be8a1aaaddd9536341ba06d29f0cdfba7760be5bef06b546ae`; `basalt-bench` `f5669f8ee89ef9243f789916622a9187bf15169fa55b1a50e8b7c49333d9c411`; `basalt-probe` `ed2897a9483ebbfdd5d4611158e0cc7ff0d6e04f7d25e2a6d62f7d68c2b4c8d9`; `basalt-vision` `3d4a824aedfaf0e00bee4a03653d9c285ed59b4a99beca12d68de789c33626f9`.
- cpu-tests drv `/nix/store/sn46bx5sm41b6m449x3rl75wsvxqxxcd-basalt-qwen4-up07-hawkeye2-cpu-tests-0.7.0.drv`, out `/nix/store/gqcz7nkrlirmxrc2mg687xwb5by9y62y-...`: ctest 117/117; pytest `test_fp8_indexer_reference.py` + `test_memory_model.py` 24 passed. GPU-labelled `conversation_snapshot_test` and `qsa_scores_parity` compiled, not run.
- Delta export sha256 `afde92503e1075b47a9661d4a26465eb98721f9394d2cfce5d96ee384d9e9ec3`, imported on esnixi as root; `nix-store --verify-path` 0. GC roots `/home/celes/gcroots-hawkeye2/` (`hawkeye2`, `hawkeye2-cpu-tests`, `ba`, `u7`, `hawkeye-orig`). The original HAWKEYE (`nx62wji9...`, bin `d6c2bf3f...`) is untouched.

**W2** (HAWKEYE2, host `/var/lib/foxfire/runs/breakout-w2-r1`, staging `/var/lib/foxfire/phoenix/breakout-w2-hw2/`):
- Manifest `/var/lib/foxfire/phoenix/breakout-w2-hw2/bo2-host-frozen-plans.json` sha256 `7e8b3bc71a7b73fbf8ccab6890bb72e5e8131776d4a959be523cc803e7d9422d`. Plan `foxfire-breakout-w2-v1` sha256 `23680a659ac8c19a370618fac51915cee2940c2f738c9986808c4ad5922ca797` (replaces `07825ea7...`). Double freeze identical (58 s and 56 s).
- Authorization `29e9fff98f8a4cf3bcff4e21dd7f7338` (the only one for this step), cites `execute-directive.md`.
- Tree archive `1160b6caa91b9926965b3e00e89e95a7f58966a872a81b3eae31da4abfb0a64f` (commit 30540bd); tree content hash `8ea1fde493b6938c5c9ed39199c52bbd0617415f316d731d43f5cc98d073a0ea`; campaign env `3a817bc3450b3ecd145d639485b14255915c5b093b2ee2cf09f685f43f8f1e73`.
- Engines: HAWKEYE2 `dda21214...46ae` (above); BATCH-A `bin/basalt` `12e78e2b2dca11b6836c6b6623108d2f4259708b1db0f7953180666f3b15650b` (store `g4bxvj3b...`); U7 `8ca94396...1297` (store `fhkrmwkx...`).
- Regenerated W1 plan `dc5c100c3bc80ff525a6ef584e95688bf49475a13c47f4e757b461d232bd9952` is NOT FOR EXECUTION (rejected by `campaign.py validate`); the executed W1 stays `f01b059e...`.
- `campaign-result.json` and `gates/summary.json`: `ae0d8b9373e9f7ccfe13c775cec2ad9c6f2b63fcd97dc91c9c03480af12e7b93`, `298979d62cbd16c6ed3598e31a714d7c02f27dbc897b8c162c3403552a10b993`. Verdicts: BO-PF-128K `66db182374a9c2f75292f735eedd9b81b98b247ae726c4d5be47981c5ca6f3ee`, BO-GL-u7-nvfp4-n1 `dbf20bb214573630d66ab775bb2e42abc624901ef14d4dce6ac852285933b4cd`, BO-GL-u7-nvfp4-n2 `43d0684635298bcbeb2f60390f936e3199842deef7fdc438700136f15132cbf9`, BO-GL-ba-nvfp4-n2 `756c9a66ac47725ed7690a9b4d946edd5494b6ff9c9fd4eeaf867ede5ba8c600`, BO-GL-u7-int8-n2 `532550a52b1a21d69fab492f08bcdc03be4959d195d5d48fae3ebfde437870c8`, BO-GL-iso-ba `706ac3acf5d6d5e3fbf48bb92030b2d0511172ab401c7af3b4baa3dd8b8573db`, BO-GL-parity-ba-n2 `ca4803294dec840b51f34c7444d2a08e5e8baba079449ee30b781ff6a6f0d44d`, BO-GL-parity-u7-fp16-n2 `de56460f317c498c634864e46b34afaabdbe2362f3457c97201079c1a6aa65b4`, BO-MS-hw `a3f11aac92365f8434bf118ffd969782dcada68409a8a043b141349c258dc7a8`, BO-MS-hw-fp32 `430c6a938d99732f5944e2d11507d27f03b519d57346f68ca4a427989e90d1aa`, BO-MS-u7 `4b194dff919f9fcfa9400b3a0f02cab565e96d19efe8efac09bede3b7fb71c66`, BO-MS-hw-pool `1da6f9112b5b5c640caf8ea2bb88f54c4e3d7cda5b11a56a15ce73d948895fee`, BO-11-prefix `d1502ed9252cc757a8288f50a63fecbe70864d0f2b52d6295659316efe807ee4`, BO-04-cut `e2abfc204cb21e2a4faf7711fb38a7511085ab3420b14e2f5b47ea9942f3dc2b`.
- Plan status `failed` only because `gate-final` exits 1 when any cell verdict is fail. Failed cells: `BO-GL-parity-ba-n2`, `BO-GL-parity-u7-fp16-n2`. All other 12 cells `recorded`.
- Scripts: `bo2-authorize.sh` `3c50d04b13ad7b8e8a4bf8aa012c91e859c7eedd3769cac5f0a9d4e52a4079d2`, `bo2-window.sh` `252a9465d23d15022a4b9175c952116da815b0301f7cd08e712d026d8f95542b`, `bo2-run-sequence.sh` `02636f101d33b38b1de1b238f1f28c39435297499e099a5e4956fe94c62a2b48`.
- Commits (worktree `.worktrees/phoenix-w2`, branch `phoenix-w2-hawkeye2`): `30540bd`, `02148d3`. Nothing is committed on phoenix for this results step.

**MTP1207 (issue #1796), status: tool built and candidate pack assembled, NOT loaded or measured:**
- Tool `tools/mtp1207/section_replace.py`, branch `mtp1207-tool`, commit `e1d8aa6`. Self-test reproduces R0's `mtp/dense`, `mtp/dense.index`, `mtp/experts` byte for byte (`selftest.json` `6984af9c53ed6629228d5e67df16185c84805cea15bfc7789998886fa6d5589b`).
- New pack `work/packs/r0-mtp1207/qwen4-radixark-nvfp4-text.r0-mtp1207.basalt`, 44,442,524,060 B, sha256 `fa593c1366296a09ea2da6ed4e88204ce690db321bc402bf13c95dd6327ed34f`. Base R0 re-hashed `6dd4272abd94d718be6436c9ebd5400fd3cc23f45afe9d4b64b940a0303f45aa` (unchanged). New `mtp/dense` `5c081e3d...e662e7e`, `mtp/experts` `6b8dae3e...728c8b`, MTP source `05525c1a...49cf2` (full hashes in `exec/mtp1207/new-sections/` and `verify.json` `09ab61a2e12186b150ed3af330a151dc10f5030de74deb1c4e8e130ca7a6ab3b`).
- Verified: 31 of 31 changed `mtp.*` BF16 tensors; every other section byte-identical to R0 except `hc8` (regenerated) and `meta`; stored section hashes verify. Record `STATUS.md` `0b94ccb67a9c14f1762e75c9771a116aac0d61f759c13ab421975bd984f46825`.
- Open: engine load and A/B (needs GPU), `inspect_pack.py --deep`, whether the engine ignores the extra `meta.mtp.mtp1207` key, an R0D variant, and the Q2_0 drafter-expert limiter. No acceptance or speed claim exists for MTP1207.

## 9. Corrected prefix-cache behaviour (W2, BO-11-prefix, U7, chat API, `reasoning_effort` none, `--prompt-cache 6 --prompt-cache-root 2048`)

All assertions pass at both lengths (single run each). The original S1-11 `fail` (4 failed cache assertions, defect D3) is retained as a Stage 1 verdict; the corrected cell does not reproduce those failures. Outputs vs the cold reference: 0 mismatches. [M]

| Length | Same-conversation continuation | Cross-conversation (two new chats) | After 20 s idle (parked) | API `cached_tokens` |
|---|---|---|---|---|
| 4K | 4,158 of 4,180 | 4,123 of 4,144 and 4,123 of 4,143 | 4,123 of 4,236 (recorded, not asserted) | reported: 0, 4,158, 4,123, 4,123, 4,123 |
| 8K | 8,235 of 8,257 | 8,203 of 8,224 and 8,203 of 8,223 | 8,203 of 8,313 (recorded, not asserted) | reported: 0, 8,235, 8,203, 8,203, 8,203 |

Min free VRAM 7,430 MiB. Other W2 observation: `BO-04-cut` records that the engine reports no `cut=` on the serve-stdin path (missing instrumentation, not a numerical failure).

## 10. Time

**GPU experimental time [M]** (outage = Inkling stopped to Inkling verified healthy):

| Window | Stop to verified | Outage s | Ceiling s | Controller s | Executor s | Peak GPU MiB | Min free MiB | Restoration |
|---|---|---:|---:|---:|---:|---:|---:|---|
| W1 | 1796699256 to 1796699692 | 436 | 5,800 | 426.8 | 398.05 | 22,721 | 9,886 | VERIFIED, 13 of 13, MainPID 4160704 to 1514401 |
| W2 | 1796703922 to 1796704374 | 452 | 6,000 | 443.36 | | 25,541 | 7,066 | VERIFIED, 13 of 13, MainPID 1514401 to 2159307 |
| Total | | 888 | 11,800 | 870.2 | | | | |

Inkling ExecStart identity `d1d79869788401f4` before and after both windows; ledger inode 820033 (vllm:vllm 0640) unchanged; no chown or chmod; deadman timer and watcher inactive afterwards. 888 s is 7.5% of the combined ceiling.

**CPU preparation time** (wall clock, PST; per-step CPU-seconds were not recorded except where stated): directive received 19:03:44 (file time). MTP1207 tool and pack: finished 19:17:57, about 14 min after the directive, `nice 19`, concurrent with W1. HAWKEYE2 build, tests, export and import: finished 19:37:56, about 34 min after the directive, concurrent with W1 and MTP1207 (start time not recorded). W2 regeneration, certification and double host freeze: committed 20:18:39, freeze record 20:23:16 (freeze runs 58 s and 56 s), W2 authorization 20:24:52. Directive to W2 restoration verified: about 89 min (19:03:44 to 20:32:54). Gate-B offline reconstruction: 42.5 s on esnixi, 17 s locally. The `capacity` figures and this document were computed on the Mac at no GPU cost. No GPU work was done by any analysis step.

## 11. Not measured or open

- Routing divergence (U7 writes empty routing dumps); hidden state at position 32 and prefill KV for S1-09.
- Kernel families for 128K and for 32K at 2048, 8192, 16384.
- Packed-path execution by kernel trace; 4- and 6-session throughput; U7 vs BATCH-A output comparison; the engine's batch-parity DIFFERS cause.
- Pooled slot overhead (needs a `--serve` probe); pooled FP8; HAWKEYE2 GPU-labelled tests.
- Expert displacement under KV growth; indexer stride line; #1798 bounded-KV patch; MTP1207 A/B.
- 128K repeats (one run per chunk).
