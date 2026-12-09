# ASCEND-05: hyper-connection precision, and the indexer-NVFP4 candidate

## Indexer NVFP4 (NW-04): closed
The NVFP4 F6 indexer candidate did not meet its gate on real captured data (top-512 block overlap with the FP32 selection 0.89 to 0.93 against 0.96 to 0.97 for the shipping FP8 indexer; `docs/nightwatch/NW04_INDEXER_MMA_STUDY.md`). No engine work follows from it. Closed, not carried into ASCEND.

## HC matrices: what was measured
Study `tools/ascend/hc_study.py`, result `results/ascend/a05_hc_study.json`, CPU only, source the BF16 checkpoint (`work/models/radixark-nvfp4`, the matrices the pack's `hc_fp8` section rounds once). Coverage: the `input_mix_weight_down` (256 x 8192) and `input_mix_weight_up` (8192 x 256) of the attention and MLP hyper-connections of all 40 layers plus the mixer: 162 matrices, 339.7 M parameters (the `block_inject_weight` rows, 4 x 8192 each, are not in the study). Formats, all quantized from the BF16 original along the reduction axis:

| format | bytes per parameter | HC storage (MiB) | weight relative error | projection error, weight only | projection error, weight + activation quantized | composed up(down(x)) error |
|---|---|---|---|---|---|---|
| BF16 original (reference) | 2.000 | 648 | 0 | 0 | 0 | 0 |
| FP8 row (shipping `hc_fp8`) | 1.004 | 325 | 2.56 % | 2.58 % | 3.59 % (FP8 per-token activations) | 3.1 % |
| NVFP4 ordinary | 0.5625 | 182 | 9.30 % | 9.31 % | 13.0 % (NVFP4 activations) | 11.0 % |
| NVFP4 F6 (block scale amax/6 or amax/4 by block SSE) | 0.5625 | 182 | 8.70 % | 8.70 % | 12.6 % | 10.3 % |
| NVFP4 MSE-optimized block scale (best of 13 scale codes per block) | 0.5625 | 182 | 8.22 % | 8.21 % | 12.3 % | 9.8 % |

Projection errors are means over 162 matrices on three proxy activation distributions (Gaussian, Student-t with 3 degrees of freedom, per-channel log-normal gains), 256 tokens each. The ordering FP8 < MSE-optimized < F6 < ordinary NVFP4 holds in every one of the 162 matrices on every distribution, weight-only and with quantized activations (0 violations); the maximum over matrices is within 4 percent of the mean.

## Reading
- **Storage.** NVFP4 saves 143 MiB over FP8 (325 to 182 MiB), 0.5 percent of a 30 GiB resident set; FP8 itself saves 323 MiB over BF16. The BF16 originals would cost 323 MiB more than shipping and buy only the 2.6 percent FP8 error.
- **Error.** Every NVFP4 variant has 3.2 to 3.6 times the error of FP8, and the best scale search (MSE-optimized, an upper bound for any scale rule) is still 3.2 times worse. F6 recovers 6 percent of the ordinary NVFP4 error, the MSE scale search 12 percent; neither closes the gap. Quantizing the activations to the same family adds about 40 percent error on top for both (FP8: 2.6 to 3.6 percent; NVFP4: 9.3 to 13 percent).
- **Weight-only against activation quantization** are separated in the table: weight-only NVFP4 is already 3.6 times the error of FP8 weights.
- **Residual path**: the composed down then up projection (the path that writes into the residual stream) carries 10 to 11 percent error with NVFP4 against 3.1 percent with FP8; the residual stream is summed over 40 layers, so this is the quantity that would reach the logits.

## Does HC acceleration help native decode? (ASCEND-02 evidence)
See ASCEND02_DECODE_ATTRIBUTION.md for the kernel-time share of the HC path. Whatever that share is, the ceiling for a faster HC read is bounded by it, and the only format that would use the SM120a block-scaled tensor-core path (NVFP4/MXFP4) has 3.2 to 3.6 times the shipping error on a path that sums into the residual. No block-scaled tensor-core kernel was written: no NVFP4 variant comes within 3 times the FP8 error on the composed path (an error at most 1.5 times FP8 would be a reasonable bar for a path that sums into the residual), and the geometry (256 x 8192 down projections, 8192 x 256 up projections with K = 256) is a skinny read at decode (rows = sessions times window tokens), where a tensor-core path is not expected to help; that last point is an expectation, not a measurement. Decision: **keep FP8 HC. Not worth a kernel.**
Model-level divergence (NLL, KLD, task score) was not measured: the engine has no NVFP4 HC reader, the activations at the HC inputs are not captured on this host, and a fake-quantized pack cannot hold NVFP4 values in the FP8 row format exactly. The proxy-activation errors above rank the formats; they do not predict a divergence number, and that gap is stated rather than filled. Target routed experts were not touched.
