# PHOENIX tranche II, priority 0a: selective QSA restoration

Pre-registered 2026-12-13 before the first measurement. Directive: `TRANCHE2_DIRECTIVE.md` section 2.

## What the incumbent holds
R0M-KV (`713ac2fb…`) keeps all 270 dense projections as a single INT8 copy (`meta.dense_i8`, `only_copy: true`, 1,420,887,040 bytes): codes int8 [out][in], **one FP32 scale per output row** (amax/127, round to nearest even), taken from "the checkpoint's projections as stored". The QSA family (CROWN's definition, `cr11_e_pack_diff.py`) is 40 tensors in the 10 QSA layers: `attn_q` 8192x2048, `attn_k` 512x2048, `attn_v` 512x2048, `attn_output` 2048x4096 = 27.26M parameters a layer, 272.6M in all. As INT8 rows they take 272.6 MB plus 0.11 MB of scales; as Q8_0 (per-32 FP16 scale) 289.6 MB: **+17 MB of weight storage**. The indexer projections (`indexer.q_proj`, `indexer.k_proj`) are not part of this family and stay INT8.

## Engine and pack work the candidate needs (from source, rc2)
- The loader already serves each projection from `dense_i8` or from GGUF blocks by name, but the prompt path picks one reader for the whole pack (`o.native_dense`, false when any `attn_output`/`ssm_out` is INT8), and QSA's `attn_output` can take INT8 attention-output rows with no FP16 copy (`rows_i8`). A mixed pack needs a per-call choice in `prefill/projection.cpp dense_proj` and FP16 rows for a native `attn_output`.
- R0M-KV's GGUF section holds only the two embedding tables; the Q8_0 QSA blocks must be added to it and the 40 names removed from `meta.dense_i8.tensors`, every other byte unchanged.

## Step 0 (CPU, no GPU): can it matter?
Read the BF16 QSA projections from the original checkpoint (`/var/lib/foxfire/crown/src/R0-HF`), and R0M-KV's INT8 codes and scales for the same tensors. For each tensor: (a) whether R0M-KV's INT8 is the per-row rounding of that BF16 (identity of source); (b) relative Frobenius error and per-row max relative error of R0M-KV INT8 and of Q8_0 (per 32, FP16 scale) against BF16; (c) the same for a fixed random activation batch: relative error of W·x.
Decision:
- **Build the mixed-representation candidate** if Q8_0 cuts the INT8 projection-output error (c) by at least 2x on the family and INT8's error is at least 0.3 % relative (large enough to plausibly move behaviour, given that CROWN's whole-dense restoration moved the corpus by +17 with the PLE, head and HC changes alongside).
- **Close** without building if INT8 per-row error is already below 0.3 % or Q8_0 does not halve it: the incumbent's QSA projections are then not a meaningful precision deficit, and restoring them cannot recover CROWN's dense-pack gains.

## Step 0 result (CPU, `results/phoenix/II/qsa_step0.json`)
All 40 QSA tensors found in R0-HF (BF16). R0M-KV's INT8 codes equal the per-row rounding of that BF16 exactly (fraction 1.0000 on every tensor): same source, so restoration changes only the representation. Median relative error of W.x (64 Gaussian vectors): **INT8 per row 1.94 % (1.26 to 3.24 %)**, **Q8_0 per 32 0.70 % (0.56 to 0.93 %)**: Q8_0 cuts it 2.76x. `attn_v` and `attn_k` carry the largest INT8 errors (up to 3.2 %). Rule met (>= 2x and >= 0.3 %): **build the mixed-representation candidate.**
