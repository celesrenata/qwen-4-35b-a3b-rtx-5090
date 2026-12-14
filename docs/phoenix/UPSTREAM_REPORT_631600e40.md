# Draft upstream report (not published): NVFP4 decode attention precision since 631600e40

Prepared for separate owner authorization (PHOENIX III section 8). Contains no private benchmark material, prompts, serving configuration or hardware names beyond what the repository's own tests use.

## Summary
Since `631600e40` ("qwen4exp: NVFP4 verify and batch windows on the tensor-core attention"), `--kv nvfp4` decode attention runs `verify_attn<FP4>` instead of the FP32 `attn_chunk_v2<6>`. On captured real decode inputs, the merged attention output is about 400 times further from an FP64 reference than before: relative L2 error 7.7e-5 median, 1.5e-4 max, against 2.1e-7 for the FP32 kernel on the same inputs. Most of the error comes from rounding q to FP16 before K.q, and a smaller part from rounding the probabilities to FP16 before V^T.P. Both can be removed with high/low FP16 splits, which bring the kernel to 3.6e-7 (FP32 level). The repository's own `qsa_verify_attn_parity` already reports relative errors of 4.1e-4 to 5.2e-4 against FP32 for this kernel, which is consistent with this.

## Behavioural effect (summary only)
Greedy decoding with `--kv nvfp4` changes from that commit on. On a fixed set of agentic tool-use and code-edit tasks, an engine built from main with only the dispatch sent back to `attn_chunk_v2<6>` reproduced the 0.7.2 engine's validated task set and its exact completion-token count, while main validated three tasks fewer in every run. A first-parent bisection over 0.7.2..main with a bitwise six-request comparison isolated this commit.

## Reproduction
1. Capture: a debug hook in `qsa_dec_attn` / `qsa_dec_attn_seg` copies each call's first rows' q, ids and steps and gathers their selected NVFP4 K/V rows through the page table into a device ring, then runs both kernels on those inputs into the ring (graph-safe: the slot is chosen by a device counter). Patch available on request.
2. Reference: decode the gathered rows in float64 (8 blocks of [E4M3 scale lo, E4M3 scale hi, 16 code bytes], byte j = dim j low nibble and dim 16 + j high nibble), compute softmax(q.K^T / 16) V in float64 per KV head, apply the normalized Hadamard (H/16) to the merged output.
3. Stage attribution with a float32 emulation:

| stage | relative L2 error vs FP64 |
|---|---|
| FP32 kernel `attn_chunk_v2<6>` | 2.1e-7 |
| FP32 emulation | 3.5e-7 |
| + q rounded to FP16 | 6.9e-5 |
| + P rounded to FP16 | 4.5e-5 |
| + both | 8.4e-5 |
| tensor-core `verify_attn<FP4>` | 7.7e-5 |

The NVFP4 decode to FP16 is exact. Accumulation, softmax, the span merge and the inverse rotation are FP32 and do not contribute measurably.

## Proposed change (measured)
In `verify_attn` with `FP4`:
- q as a high/low pair: `qf = fp16(q)`, `ql = fp16(q - fp16(q))`; one more `mma_16816` per K fragment into the same FP32 accumulators;
- P as a high/low pair: `pl = fp16(p - fp16(p))`, exchanged like `pk`; one more `mma_16816` per V fragment.

| variant | error vs FP64, median (max) |
|---|---|
| current | 7.7e-5 (1.5e-4) |
| q high/low only | 2.3e-5 (3.9e-5) |
| P high/low only | 6.7e-5 (1.4e-4) |
| both | 3.6e-7 (4.5e-7) |

This doubles the kernel's MMAs. The end-to-end cost and the interaction with the direct-decode kernel of #2606 are in the PHOENIX record (`ATTENTION_PRECISION.md`) and should be measured again on upstream's own benchmarks before any proposal.
