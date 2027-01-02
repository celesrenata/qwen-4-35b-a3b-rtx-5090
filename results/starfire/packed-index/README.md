# Shared N64 compressed indexer on RTX 5090

**The 28-bit pooled indexer saved 40 MiB at a 262,144-token reservation and preserved the protected variant’s measured accuracy.** Keep shared N64 as the default. The saving is 12.5% of pooled keys and about 0.19% of the measured total process VRAM. The longest workloads pay a throughput cost.

## Memory

| Full KV reservation | Shared N64 | Packed | Reduction |
|---|---:|---:|---:|
| 20,480 tokens, process | 19,130 MiB | 19,126 MiB | 4 MiB |
| 262,144 tokens, process | 20,808 MiB | 20,768 MiB | 40 MiB |
| 262,144 tokens, KV floor | 1,826 MiB | 1,786 MiB | 40 MiB |
| 16 slots × 8,192 tokens, KV floor | 1,892 MiB | 1,860 MiB | 32 MiB |

The last two rows are components of the engine allocation and should not be added to the process savings. The 128-component key row shrank from 512 to 448 bytes. All 10,240 experts remained on the GPU.

## Accuracy

* Against the protected run, all 4,570 sampled block sets and all 896 full-vocabulary score rows were identical. All 48 generated task responses matched token for token.
* Clean retrieval scored 12/12, two-step retrieval 7/12, and coding 24/24. The five retrieval failures were shared with the protected reference.
* On file continuations at 32,768, 131,072 and 258,048 tokens, both packed runs reproduced all 256 output tokens of the protected reference at each length. Stock shared N64 produced different continuations on all three prompts. These are fidelity checks, with no correctness labels at those lengths.
* The GPU codec check passed 1,048,576 values and 8,257,544 guard words. The format retains full precision in the common exponent range and reduces precision outside it. Equivalence beyond the tested data is not guaranteed.

## Throughput

Median committed tokens per second at 262,144-token capacity, with speculative decoding. The 16K and 64K cases request predictable counting. The remaining prompts request file continuation. Compare within each row.

| Prompt | Prefill N64 | Prefill packed | Change | Decode N64 | Decode packed | Change |
|---|---:|---:|---:|---:|---:|---:|
| 16,384 | 27,858 | 27,784 | −0.26% | 1,441 | 1,435 | −0.42% |
| 32,768 | 27,623 | 27,615 | −0.03% | 1,003 | 1,018 | +1.43% |
| 65,536 | 27,882 | 27,637 | −0.88% | 1,408 | 1,398 | −0.71% |
| 131,072 | 26,944 | 26,558 | −1.43% | 960 | 961 | +0.06% |
| 258,048 | 25,470 | 24,614 | −3.36% | 915 | 842 | −8.01% |

At 258,048 tokens, stock N64 accepted 212 of 278 draft tokens in the first reference run. Packed and protected each accepted 208 of 295. Protected decoded at 860 tokens/s in one diagnostic run, putting packed about 2% behind that matched-output comparison. The full 8% difference includes changed generation behavior.

At 1, 4, 8 and 16 concurrent clients with 4,096-token inputs, aggregate throughput including prompt time fell 0.28–0.46%. At 16 clients it went from 711.5 to 709.5 output tokens/s. All 58 measured packed responses matched the corresponding stock output.

[Implementation patch](packed.patch) · [CUDA codec](pool28.cuh) · [Isolated builder](build.py) · [Procedure and limits](METHOD.md) · [Results](summary.txt) · [Offline verification](verify.sh)
