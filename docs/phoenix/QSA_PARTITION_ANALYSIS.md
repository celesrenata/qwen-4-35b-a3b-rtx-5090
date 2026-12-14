# PHOENIX C: QSA partition dependence

Pre-registered 2026-12-13 before the first fixture job. Results are appended below; the text above the results line does not change except by dated amendments.

## Starting evidence (CR-15, `docs/crown/CR15_RESULTS.md` section P1)
- Prompt B0 (9,778 tokens) read cold in one chunk vs read with checkpointing on: the engine ends a chunk at the checkpoint boundary 9,753. The 25 rows after it get different QSA selections (240 of 250 selection rows differ), logits differ (up to 4.13 nats in the top-20) and replies part at token 17.
- The same prompt read cold at `--prefill 8192` (chunk boundary 8,192) and at 16,384 (one chunk) gave byte-identical prefix-bench replies on both engines (CR-15 `Fp|F` and `Rp|R`, mode `off`, 10/10).
- 8,192 is a multiple of 4; 9,753 is not (9,753 mod 4 = 1). The QSA indexer pools keys in 4-cell blocks (`CR07_ELASTIC_MEMORY.md`: "4-cell blocks").

## Hypothesis H-align
A prompt-chunk boundary that falls inside a 4-cell pooling block changes the pooled indexer key of that block for later rows (the block is pooled from the cells present when its chunk is read, and is not re-pooled identically when the block completes), so selections and logits after the boundary change. A boundary on a multiple of 4 leaves every block whole and the read is bitwise identical to a one-chunk read.

## Fixture (C1), frozen
`results/phoenix/qsa_fixture-B0.json` (sha256 `5b063c284195199c94329915ea2a57ea758ee73c07af8d0a05ecee5df6d2b510`; messages sha256 `ac13b179…edaa`): the CR-14 prefix workload step B0, seed 1, scale 1.0, public Basalt tree. Harness `tools/phoenix/qsa_partition_fixture.py`: one fresh server per arm, `--prompt-cache 0`, `--max-running 1`, greedy, `--prefill N` per arm, top-20 logprobs for 48 tokens, `BASALT_QSA_DUMP` on. Every arm must report the same prompt token count.

Arms (chunk sizes; reference = 16384, one chunk): 8192 (boundary 8192, aligned), 4096 (4096, 8192 aligned), 2048 (aligned), 8193 (1 mod 4), 4097 (4097, 8194: 1 and 2 mod 4), 2050 (2 mod 4 and others), 9753 (the checkpoint boundary itself, 1 mod 4). Run on the deployed rc2 engine with speculation off, then the reference, 8193 and 9753 again with DFlash2 depth 8.

## Decision rule
- H-align **supported** if every aligned arm is bitwise equal to the reference (logprobs and QSA rows) and every unaligned arm differs, with the first differing QSA row at or after the first unaligned boundary.
- H-align **rejected** if any aligned arm differs, or any unaligned arm is bitwise equal.
- If supported, the next step (C2/C3) is to read the pooling code for the open-block handling and test a bounded correction (pool a block only when complete, or re-pool on completion), evaluated across chunk sizes, checkpoint positions and both speculation modes. Aligning checkpoints to multiples of 4 is recorded as a mitigation, not a correction.
- Budget: one fixture job (about 10 GPU-minutes) per engine; at most 1 GPU-hour for C before a correction exists.

## Amendment 1, 2026-12-13 11:45 (second hypothesis, declared while job `20261213-111324-phx-qsa-rc2` is still queued)

Reading `prefill/qsa.cpp` (v0.7.2 and main): the prompt path picks the block scorer per chunk from a cascade (BF16 MMA scorer when ready; the two-pass scorer when the chunk's block count reaches `tp::kMinBlocks`; the 3xTF32 tensor-core scorer, "FP32-level, not bitwise"; the FP32 scorer), and the select window from the chunk length. The indexer header states that a batch append leaves the pooled state exactly as single appends would, which argues against H-align.

**H-kernel:** the scorer (or select) kernel depends on the chunk's shape, the scorers are not bitwise equal, and near-tie top-k decisions flip. Prediction on the fixture: arms whose chunks are all long (8192, 8193, 4096, 4097, 2048, 2050 against a 9,778-token prompt: every chunk at least about 1,580 rows) are bitwise equal to the reference whatever their alignment; the 9753 arm (last chunk 25 rows) differs. H-align predicts 8193, 4097 and 2050 differ. The fixture's arms separate the two; if both fail, neither holds. Next step if H-kernel holds: log which scorer each chunk used (one engine line per chunk) and test a fixed-scorer engine.

## Results 1: fixture on rc2 (job `20261213-111324-phx-qsa-rc2`, succeeded/pass; `results/phoenix/C/fixture_rc2_*.json`)
The engine does not cut at the requested `--prefill N`: it reads the 9,778-token prompt in equal chunks of its own choosing (engine record per chunk, layer 0):

| requested | actual chunks | vs one-chunk read (16384) |
|---|---|---|
| 8192, 8193, 9753 | 5120 + 4657 | **bitwise equal** logprobs (48 tokens, top-20), same reply |
| 4096, 4097 | 3328 + 3328 + 3121 | differs: max top-20 |dlogprob| 5.81, different reply |
| 2048, 2050 | 2048 x 4 + 1585 | differs: 5.81, different reply |

DFlash2 depth 8 (16384, 8193, 9753): the same as native (8193 and 9753 bitwise equal to 16384).
- **H-align rejected**: every actual boundary is a multiple of 256, and two partitions still differ.
- **H-kernel rejected as stated**: `tp::kMinBlocks` is 16,384 blocks, so the two-pass scorer never runs on this prompt; and long chunks (2048, 3328) differ.
- The fixture's QSA row comparison is not usable: it reports differing rows even for the bitwise-equal arms (it compares every selection slot, including slots past each row's valid count). Logits are the clean evidence.
- The requested chunk sizes 8193 and 9753 are therefore not the partitions the fixture was meant to create; the CR-15 checkpoint split at 9,753 (a cut the serve layer makes, not `--prefill`) is not reproduced by `--prefill` alone.

## Amendment 2, 2026-12-13 11:56 (H-tie, declared before its job)
On the 5090 the prompt path scores with the BF16 MMA scorer (`qsa_block_scores_bf16_ready` is true), followed by the partitioned radix select (`qsa_block_topk_part`) over `active` blocks with a row stride and a select window derived from the chunk's last row. Index scores are per-head ReLU sums, so many blocks score exactly 0 and BF16-rounded scores tie.
**H-tie:** the score of a given row and layer is identical across partitions, but when the cap-th score is tied the selected set depends on the select's partitioning (window, stride, active), which depends on chunk geometry.
Test: engine `basalt-phx-qsadbg` = rc2 + `BASALT_QSA_SCORE_DIGEST` (debug only; per row and layer: hash of the valid scores, hash of the sorted selected ids, cap-th score, its tie count, zero count). Arms 16384 and 4096 of the frozen fixture. Reading: at the first (position, layer) whose selected-set hash differs between the arms, (a) equal score hashes and a tie count at the cutoff > 1 support H-tie; (b) different score hashes reject it (the scores themselves depend on the partition; the cause is upstream of the select); (c) no differing selected set anywhere rejects the QSA selection as the cause (look at attention or GDN next).
(appended after the jobs)

## Results 2: score digest (job `20261213-120813-phx-qsa-digest`, engine `basalt-phx-qsadbg` `5b3fa92a…`, succeeded/pass; `results/phoenix/C/digest_compare_16384_vs_4096.json`)
Arms 16384 (one 9,777-row chunk) and 4096 (first chunk 3,328 rows); replies part at token 17 as in Results 1.
- Rows compared (10 QSA layers x 9,777 positions): 97,770. Valid-score hashes differ in **97,740**; selected sets differ in 91,435; selected sets differ with equal scores in 30.
- The first position whose scores can differ (position 3: one completed block) already differs **in every QSA layer, including the first (model layer 3)**, although positions 0 to 3 have the same tokens and are in the first chunk of both arms (the chunks differ only in length: 9,777 against 3,328 rows; scorer stride 2,496 against 896, active blocks 577 against 833).
- Digest caveat: the selected-id hash counts padding entries (a padded slot can read 0 or −1 depending on the window), so the selection-difference counts are an upper bound; the score hashes cover only each row's valid columns and are exact.

**H-tie rejected** (rule (b): the scores differ, so the cause is upstream of the select). Combined with Results 1, the divergence is a **row-count (batch) dependence of the prompt path that begins at or before the first QSA layer**: a row's indexer query or keys come out different when the same row is computed inside a chunk of a different length. Everything per-row in that path (norms, RoPE, the indexer's append, which the header defines as batch-invariant) does not depend on the chunk length by construction; the projection GEMMs, which choose their tiling or kernel by row count, are the prime suspect. Not yet instrumented to the GEMM level.

## Current conclusion (open finding, not resolved)
- Not speculation, not the cache restore, not tie-breaking in the select, not boundary alignment: the prompt path is not batch-invariant in its row count. Any change of chunk length (cold read, checkpoint resume, `--prefill`) can change the bits of every later row.
- General correction = batch-invariant (row-count-invariant) prompt GEMMs and reductions. Cost is unmeasured and likely substantial; the directive forbids paying substantial throughput for exactness without a demonstrated accuracy or reliability benefit, and no accuracy benefit is demonstrated (cold and warm results are equally valid computations; E4 moves by 2 slots under a partition change, `INDEXER_NOISE_FLOOR.md`).
- Mitigation (not a correction): a fixed absolute chunk grid for prompt reads plus checkpoints aligned to that grid would give a warm read the same last chunk as a cold read of the same prompt. Not implemented in this tranche.
- The CR-15 open finding stays open, now with its mechanism narrowed.

## Amendment 3, 2026-12-13 (tranche II; H-cpu, declared before its job)
Upstream #1108 (merged 2026-12-05, in v0.7.2 and rc2) pins one cuBLASLt algorithm per FP16/BF16 prompt product shape (split-K 1); R0M-KV's dense projections do not use those products: they run `Gemm::i8_multi`, an INT8 GEMM whose split-K partial sums are int32 (exact, order-independent). Neither digest arm logged a pinned-algorithm fallback. The arms differ elsewhere: before the read the engine reports `pinned cache complement ready: resident 4.64 GiB` (one 9,777-row chunk) against `2.61 GiB` (3,328-row chunks): the prompt path lends expert-cache slots for its buffers in proportion to the chunk, so a different set of routed experts is streamed from host memory for the read, and `--prefill-cpu-share` (default 0.6) computes part of the streamed experts on the CPU.
**H-cpu:** the row-count dependence comes from which routed experts of a prompt chunk are computed on the CPU (AVX) instead of the GPU, which depends on the chunk's buffer size; GPU and CPU expert arithmetic differ in their bits.
Test: the frozen fixture, arms 16384 and 4096, rc2, native, with `--prefill-cpu-share 0` (the GPU computes every streamed prompt expert). **Supported** if the two arms become bitwise equal (logprobs). **Rejected** if they still differ (then the streamed-vs-resident GPU expert path or another chunk-dependent product is next).

## Results 3 and amendment 4 (2026-12-13, tranche II)
**H-cpu rejected** (job `20261213-170515-phx-qsa-cpushare`): with `--prefill-cpu-share 0` the 16384 and 4096 arms still part at token 17 (max top-20 |dlogprob| 5.81, unchanged; the 4096 arm's reply is byte-identical to its earlier run).
Source reading (rc2, `prefill/experts.hpp`, `layout.cpp`, `load/qfn_run.cpp`): the routed-expert path of a prompt chunk is chosen by the chunk's row count T: `fp4_l` (NVFP4 block-scaled tensor cores) needs T >= `FP4_MIN_TOKENS` (1024); the streamed walk and the fused flat NVFP4 path (`fp4_fused_layout`) need T >= `stream_all_min()`; smaller chunks keep MMQ (INT8 activations). `stream_all_min` = 2048 x 50 / (timed host-to-device GB/s), rounded up to 1024, clamped: about 4096 on this card's 28 GB/s link, and re-timed at every start unless `--reproducible`. Each path quantises activations differently, so the same row gets different bits. This matches every earlier arm: 9,777 and 5120+4657 (all >= 4096, fused flat NVFP4) are equal; 3328x3 and 2048x5 (below) differ; the checkpoint tail of 25 rows (below 1024) differs from the same rows inside a long chunk.
**H-path** (declared before its job): the partition dependence is the expert-path choice by chunk length. Predictions on the frozen fixture against the one-chunk read: `--prefill 6000` (two chunks of 4,889, both above the threshold) **bitwise equal**; `--prefill 3500` (three chunks of about 3,259, below) **differs**. Both predictions must hold; otherwise H-path is rejected.
**Results 4 (job `20261213-170833-phx-qsa-hpath`, succeeded/pass): H-path SUPPORTED.** `--prefill 6000` (2 x 4,889) is bitwise equal to the one-chunk read (48 tokens, top-20 logprobs, same reply); `--prefill 3500` (3 x about 3,259) differs exactly as the 3328 and 2048 arms did (token 17, 5.81). The partition dependence is the routed-expert path chosen by chunk length (fused flat NVFP4 with FP4 activations at or above `stream_all_min` of about 4,096 rows; MMQ with INT8 activations below it, and below 1,024 rows always). It is not the projection GEMMs: R0M-KV's projections run the INT8 GEMM with exact int32 sums, and upstream #1108's pinned cuBLASLt plan (already in rc2) covers only FP16/BF16 products, none of which logged a fallback.

## Decision for workstream C (tranche II)
Mechanism located: three prompt expert paths chosen by chunk rows T (MMQ below 1,024; host-grouped `compute_fp4` from 1,024 to `stream_all_min`; GPU-grouped fused flat NVFP4 above it); the 3,328-row chunks run `compute_fp4` and still differ from the fused flat path, so the two FP4 groupings also differ in their bits. A uniform path would need the prompt layout's MMQ planes, group-row caps and ring slots resized for every chunk length (`prefill/layout.cpp` sizes them from these thresholds): not a bounded change, and no accuracy or reliability benefit has been demonstrated (E4 moves 2 slots under a partition change). **Not corrected in this tranche; finding open with its mechanism identified.**
Operational mitigation recorded (not general invariance): `stream_all_min` is re-timed from the host-to-device probe at every start, so the same prompt can take a different path after a restart; `--reproducible` plans from the reported link instead and removes that run-to-run variation. Not adopted for the default without a throughput measurement.
