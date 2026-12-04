# NVFP4 reference format (weights)

Implementation: `tools/quantize/nvfp4_ref.py` (CPU, NumPy). State: **CPU-qualified**. Semantics derive from ModelOpt v0.48.0
(`e2f328a19de789e73b91aca2908042388cf6d496`), `qtensor/nvfp4_tensor.py`, and were checked against 24 real RadixArk tensors.

- E2M1 codes: sign|exp(2)|man(1), bias 1; magnitudes 0, .5, 1, 1.5, 2, 3, 4, 6. Two per byte, element 2i in the **low** nibble.
- Block of 16 along the last axis; scale is E4M3FN (bias 7, no inf, S.1111.111 = NaN), one per block, clamped to [2^-9, 448].
  An all-zero block gets scale 1.0.
- Per-tensor FP32 `weight_scale_2` = amax / (6*448). Decode: `E2M1[code] * E4M3[scale] * weight_scale_2`.
- Rounding to E2M1: nearest, ties to the even code (0.25->0, 0.75->1, 1.25->1, 1.75->2, 2.5->2, 3.5->4, 5->4); saturate at 6.
  Sign from `x < 0`: a negative that rounds to zero is code 8 (-0.0); real RadixArk tensors contain ~43,000 such codes per matrix.
- Non-multiple-of-16 columns are zero-padded on the right. Non-finite input raises by default.
- Fused experts: BF16 source `gate_up_proj [E, 2*ff, h]` has gate rows first then up rows (verified: correlation 0.48 vs 0.005
  swapped). RadixArk stores per-expert `gate_proj`, `up_proj`, `down_proj`; **gate and up share one weight_scale_2**, computed over the
  fused gate_up amax. `down_proj` has its own.

## Known-answer and independence
Tests use hand-derived vectors, `ml_dtypes` E2M1 and E4M3FN casts, and a literal NumPy transcription of ModelOpt's `_cast_fp4`
and scale code. Basalt's own `nvfp4_quantize` was **not** used as an oracle because it differs on exact ties:
it uses `searchsorted(side="left")` on midpoints, sending 0.75, 1.75 and 3.5 to the lower (odd) code, while ModelOpt sends them to the even code.
This is an observed difference in source reading; its effect on real packs is rare (exact ties after division) and unmeasured.

## Layout adapters
ModelOpt safetensors: codes U8 `[rows, cols/2]`, scales F8_E4M3 `[rows, cols/16]`, scalar F32 `weight_scale_2`, F32 `input_scale`.
Basalt: 64-value blocks of 4 scale bytes + 32 code bytes with nibbles reshuffled (`checkpoint.py::nvfp4_rows`), plus an FP32 scale tail.
The Basalt adapter is still pending (docs/IGNITION_STATUS.md).
