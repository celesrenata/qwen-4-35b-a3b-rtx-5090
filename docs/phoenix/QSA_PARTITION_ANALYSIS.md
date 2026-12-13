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

## Results
(appended after the jobs)
