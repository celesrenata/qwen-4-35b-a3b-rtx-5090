# Smallest variant set for attributing R0M-KV error (plan; nothing built)

Rule: no new converter, reuse packs, not the full permutation matrix. Section sizes below come from `pack-sections.json` (header tables). R0 and R0D are never written; every variant is a new file under `/var/lib/foxfire/packs-candidates/r0mkv-variants/` made by copying R0 (or by the existing upstream converter's `--splice`, `tools/convert`, with `append_section` from `model_file.py` for section additions).

## Design choice: one-factor-at-a-time from R0, not leave-one-out from R0M-KV

| | OFAT from R0 | Leave-one-out from R0M-KV |
|---|---|---|
| Packs to make | 4 (V1-V4) | 4 |
| Work per pack | add one section to a copy of R0 (V1-V3), rewrite `gguf` once (V4) | remove a section and put the old representation back: needs R0's Q6_K/Q8_0 dense (809 MB), `hc8`, Q8_0 PLE `gguf` (24.8 GB) re-spliced into the 34 GB one-copy pack |
| Interactions | not seen, estimated by comparing the sum of single effects with the known R0M-KV total (mean delta NLL is close to additive for small perturbations) | seen directly |
| Boots on the FOXFIRE engine | yes, sections are additive and R0 is the base | R0M-KV's `dense` lacks the projections that LOO-dense would need |

OFAT is chosen. R0M-KV itself is the "all four" point and already exists, so no fifth pack is needed. If the single effects do not add up to R0M-KV within their confidence intervals, a single follow-up pack is added (the pair with the largest effects).

## Variants

Sizes: R0 = 44,442,523,556 B. Section bytes: `dense` 809,652,736 (R0) vs 130,175,488 (R0M-KV); `dense_i8` 1,420,887,040; `hc8` 377,236,736 (R0) vs `hc_fp8` 353,740,800; `head_i8` 509,552,640; `gguf` 24,803,921,920 (Q8_0 PLE, R0) vs 12,060,602,368 (IQ4_NL PLE, R0M-KV).

| Variant | Name | Built from | Section source | Expected size | Answers |
|---|---|---|---|---|---|
| V1 | `r0+dense_i8` | R0 + `dense_i8` section | `dense_i8` from R0M-KV (`6641abe615d2`; all 270 tensors equal to U's by value), appended with the converter's `--dense-i8 --splice` on the RadixArk checkpoint at `work/models/radixark-nvfp4` (R0's own source; this adds an int8 copy and the engine then prefers it) | about 44.44 + 1.42 = 45.86 GB (if the converter drops the Q6_K/Q8_0 copy as in `only` mode: about 45.18 GB, dense section 130 MB) | error of dense int8 weights and per-token int8 activations alone |
| V2 | `r0+hc_fp8` | R0 with `hc8` replaced by `hc_fp8` | `hc_fp8` from R0M-KV (`c4682b8f3fa9`); needs the engine's `hc_fp8` path, which the FOXFIRE engine has and the UPSTREAM-REF engine requires for any boot of a modern pack | about 44.44 - 0.377 + 0.354 = 44.42 GB | HC path: `gr_up_mix_q_kernel<true>`, E4M3 activations and weights (the term the directive asked to isolate) |
| V3 | `r0+head_i8` | R0 + `head_i8` section | `head_i8` from R0M-KV (`9a15060eb86b`, identical to U's) | about 44.44 + 0.51 = 44.95 GB | int8 lm_head rows (248,320 x 2048) |
| V4 | `r0+ple_iq4nl` | R0 with `gguf` replaced | `gguf` from R0M-KV (`3e6edee8446a`: PLE and embedding, IQ4_NL PLE) | about 44.44 - 12.74 = 31.70 GB | IQ4_NL PLE error |

Boot caveat for V1, V2, V3: the section combinations must be accepted by the FOXFIRE engine's loader (it accepts R0M-KV, which carries all three, and R0). A pack where `dense_i8` is added to R0's `dense` may report both representations; the engine log line for the chosen path ("prompt ... on int8" and the `hc_*` read path message) is recorded as boot evidence. If the FOXFIRE engine refuses a single-factor pack, the failure message is the finding and that factor is measured with the controlled comparison below instead of a pack.

Controlled comparison where a pack cannot boot or would be wasteful:

- **V2 on UPSTREAM-REF**: R0 with `hc_fp8` boots only if the engine finds `hc_fp8`, so the HC term can also be taken as UPSTREAM-REF + R0M-KV (config F) against FOXFIRE + R0M-KV (config E): the two are within 0.1% in prefill speed, and teacher-forced scores of F and E on the same stream give the engine contribution (expected zero).
- **V4 on CPU**: PLE is a table lookup. The IQ4_NL (R0M-KV) and Q8_0 (R0) PLE rows can be dequantized on the Mac and compared row by row (relative L2, max abs) against the FP8 source. This costs no GPU and may remove the need for the V4 pack (the V4 pack is still the check that the PLE error is what matters at the logit level).

## Activation-execution contrast

R0M-KV's expert bytes are R0's (`experts` `36bf0e63e417`), and the expert kernels are the same code (see `tensorfire-attribution.md`), so any residual after V1-V4 is explained by **changed activation execution**. Source reading puts that execution in the HC path (V2). The residual test is: `delta NLL(R0M-KV) - [delta NLL(V1) + delta NLL(V2) + delta NLL(V3) + delta NLL(V4)]`, with the paired clustered CI of the gate. A residual whose interval excludes zero means an interaction (not an unexplained kernel), and then the pair with the largest effects gets one combined pack.

## Evaluation of variants (FEAT-002)

- Each variant is scored with the gate protocol on the secondary corpus (six repo-text streams, 12,276 positions, same ids as AFTERBURNER) plus the toolcall and codeedit corpus subset needed for CIs: the reduced set is the `S1-20A` 32K prompts' first 512 teacher-forced positions per prompt for 30 prompts (toolcall 15, codeedit 10, needle 5) chosen by fixed seed. Single GPU session of at most 45 minutes per pair of variants (estimates, not measured: boot about 3 min each, scoring about 5 min each) under the shared `flock`; the variants are scored against R0 in the same session so the R0 determinism check is shared.
- Variants never become candidates for deployment. Packs are deleted from `packs-candidates/r0mkv-variants/` after the verdict, keeping only their section hashes in the results manifest.
- The gate thresholds apply only to R0M-KV. For variants, results are attribution numbers (dNLL, KLD, top-1 disagreement with CIs), not PASS/FAIL.
