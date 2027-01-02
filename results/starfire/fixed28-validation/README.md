# Fixed packed 28-bit vs fixed FP32 on shared N64

**Recommendation.** Keep FP32 as the throughput baseline. Fixed 28-bit is an option when 40 MiB matters at full context. It preserved every tested continuation and graded answer but reduced throughput on the longest prompts. No change was deployed.

## Comparison

The [build script](build.py) links uninstrumented engines. The FP32 executable is byte-identical to the existing shared N64 binary (SHA-256 b8c10e558b968f7c5738d8f1fc31d36b58dd5776c4c977b0549ee05746030265). Both variants keep the full-precision live tail and dead vector. The packed variant applies the [consistent fused writer](../history132/fix/packed.patch) to the [physical 28-bit layout](../packed-index/METHOD.md), removing the previous extra E4M3 conversion. Both use the same STQ model pack, NVFP4 KV, 10,240 expert slots, 512-block selection, seed 4468 and greedy generation. No production settings were changed.

The [frozen inputs and binary hashes](validate.lock) identify the files run through the queue. The reference inputs are the [counting prompts](../packed-index/bench.json), [long files](../continuations1024/prompts.json.xz) and the [16K suites](../longfix16k/METHOD.md). No new model training or packing was performed.

## Long files and request history

The four independent engine sessions ran FP32 long, packed long, packed short, FP32 short. Each started with the same 4K and 32K warmups. The original 131,072-token prompt generated 1,024 tokens for long history or 256 for short history. The same original 258,048-token prompt and four held-out files followed in each session, generating 1,024 tokens each.

| Prompt | Long history, equal positions | Short history, equal positions |
|---|---:|---:|
| Original 128K | 1,024 / 1,024 | 256 / 256 |
| Original 258K | 1,024 / 1,024 | 1,024 / 1,024 |
| argparse.py, 128K | 1,024 / 1,024 | 1,024 / 1,024 |
| bench_main.cpp, 128K | 1,024 / 1,024 | 1,024 / 1,024 |
| tarfile.py, 258K | 1,024 / 1,024 | 1,024 / 1,024 |
| quality_suite.cpp, 258K | 1,024 / 1,024 | 1,024 / 1,024 |

The [paired comparisons](history.json) cover 11,520 positions per variant, including 8,192 held-out positions. Each variant also reproduced the same 5,120 tokens across the two histories after the varying request. Both reproduced the original file outputs from the [earlier traces](../history132/report.json). These are repeated generation checks on a small file set. Exact output parity does not establish functional code correctness or identical hidden selections on held-out files. The first matching source prefixes for the four held-out files were 0, 10, 18 and 10 tokens, respectively.

## Single-client performance

Median tokens/s from engine prompt and generation timers, excluding the first 4K warmup. The percentage is the ratio of medians minus one. Each prompt length is a separate comparison with a different workload mix. Token rates across lengths need not be monotonic. [Counting details](bench.json) and [file details](long.json) include each pair, elapsed wall time and variation.

| Reservation | Prompt | Paired runs | FP32 prefill | Packed prefill | Change | FP32 decode | Packed decode | Change |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 20,480 | 16,384 | 12 | 28,234 | 28,163 | −0.25% | 1,464 | 1,456 | −0.54% |
| 262,144 | 16,384 | 12 | 28,317 | 28,214 | −0.36% | 1,460 | 1,452 | −0.54% |
| 262,144 | 32,768 | 2 | 27,656 | 27,408 | −0.89% | 1,006 | 998 | −0.74% |
| 262,144 | 65,536 | 6 | 27,994 | 27,805 | −0.67% | 1,408 | 1,399 | −0.66% |
| 262,144 | 131,072 | 6 | 26,135 | 25,560 | −2.20% | 715 | 713 | −0.34% |
| 262,144 | 258,048 | 6 | 24,980 | 24,045 | −3.74% | 913 | 897 | −1.65% |

All 30 paired counting requests produced equal tokens. They used counterbalanced engine order at each reservation, repeated 16K and 64K prompts and 256 generated tokens. The file tests used the two histories described above. At 258K, packed prefill was 3.36–4.26% slower and decode was 1.18–1.74% slower across individual pairs. Median wall time rose 3.43%. The [telemetry](telemetry.json) records varying clocks and temperature on this single RTX 5090. These measurements describe these runs without a claim of statistical significance.

## Memory

| Full reservation | FP32 process MiB | Packed process MiB | FP32 board peak MiB | Packed board peak MiB | Saved MiB |
|---:|---:|---:|---:|---:|---:|
| 20,480 | 19,130 | 19,126 | 20,338 | 20,334 | 4 |
| 262,144 | 20,808 | 20,768 | 22,020 | 21,980 | 40 |

Process values are post-request NVIDIA readings. Board peaks come from 100 ms telemetry samples, with boundaries from the launch log. Full reservation keeps the allocation fixed across prompt lengths. Saving four bits on 128 components in each four-token pool across ten layers saves 160 bytes per reserved token, or 40 MiB at full context. This is 12.5% of pooled storage and about 0.19% of the measured FP32 process. At the smaller reservation allocator granularity affects the observed delta.

## Accuracy at 16K

The [full-vocabulary comparison and task scores](accuracy.json) used identical token IDs, flags, and the existing grading code. Both full score files matched FP32 bit for bit and FP32 reproduced the archived shared N64 hashes.

| Suite | Exact rows | Same top choice | Mean KL | FP32 and packed perplexity |
|---|---:|---:|---:|---:|
| Original | 448 / 448 | 448 / 448 | 0 | 205.447992 |
| Assistant continuation | 448 / 448 | 448 / 448 | 0 | 1.498084 |

Each row covers all 248,320 log probabilities. The suites use the same targets with different prefixes. Each compares seven cases times 64 positions. The [original rows](original.csv) and [continuation rows](continuation.csv) record individual results. The [sampled prefill data](raw/sampled.json.xz) include 4,570 identical 512-block sets and all 18 original screening generations, which also matched. Ambiguous early screening tasks were excluded from the quality totals.

Both engines produced the same tokens on [all 24 clean tasks](clean.json) and [all 24 distributed tasks](distributed.json). Each passed 24/24 coding tasks, 12/12 clean retrieval and 7/12 distributed retrieval. The same five distributed requests failed (fetch-6, 7, 8, 10 and 11), with 31/36 individual labels correct. The grader checks ordered six-digit labels and restricted Python arithmetic on 203 inputs, without executing generated programs.

## Concurrent requests

Two counterbalanced runs per engine with simultaneous 4,096-token prompts, 128 generated tokens per client and an 8,192-cell reservation. The [concurrency results](waves.json) include admission, prefill and generation in the aggregate output rate. Each engine process starts with a separate 16-client warmup. All 58 measured client pairs had identical outputs.

| Clients | FP32 output/s | Packed output/s | Change | Median first token, FP32 / packed (ms) |
|---:|---:|---:|---:|---:|
| 1 | 501.2 | 497.1 | −0.82% | 165 / 166 |
| 4 | 641.6 | 639.5 | −0.33% | 634 / 636 |
| 8 | 686.1 | 685.3 | −0.11% | 1,257 / 1,258 |
| 16 | 709.5 | 707.1 | −0.33% | 2,487 / 2,499 |

## Evidence and restoration

Run `python3 -B verify.py` in this folder to replay the archived comparisons and grades. Score CSVs and SHA-256 digests stand in for the large raw logits. Recomputing those CSVs from scratch requires the original job directory and NumPy. The [primary job](queue.txt) and [concurrency job](wave-queue.txt) ran consecutively through the GPU queue. The [live check](wave-after.json) verifies the expected launch arguments, model, context and chat response after restoration.
