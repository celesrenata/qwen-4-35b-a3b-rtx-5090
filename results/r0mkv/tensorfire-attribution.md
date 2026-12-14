# Attribution of R0M-KV modernization error: gr_up_mix_q_kernel versus R0's path (CPU analysis)

Sources: engine source snapshot `work/refs/basalt-pin` (`src/models/qwen4exp/prefill/{layer.cpp,kernels_body.inc,expert_fp4.cpp}`; the directory sits inside the FOXFIRE git checkout, so its own revision is not recorded; its kernel names match the AFTERBURNER profiles), TENSORFIRE harness `.worktrees/tensorfire` @ 59ccc79 (`tools/tensorfire/README.md`, `results/tensorfire/NUMERICS.md`), AFTERBURNER `attribution.md`.

## 1. Correction: gr_up_mix_q_kernel is the hyper-connection path, not the routed-expert path

The directive and AFTERBURNER section 6 describe `gr_up_mix_q_kernel` as the int8-activation entry into expert up/mix. In the source it is not an expert kernel.

- `layer.cpp` (`half == 0/1`, attention and FFN halves): per layer and half the engine runs the **hyper-connection (HC)** read, an HC down projection to the low-rank `lo` (LR = 256, HC = 4 streams, `qwen4exp.hyper_connection.low_rank 256`), `gr_silu`, then `gr_up_mix*`, which is the HC up product (`hc_*_up.weight`) fused with the mix `gr_mix_r` that produces the next block's input rows (`mixed`, `mixed16` BF16, `mixed_h` FP16).
- Three variants are chosen by what the pack holds (`layer.cpp` lines near 60-125): `bf` (BF16 matrices or their 8-bit copy `hc8`): `hc_read` to a BF16 image, BF16 projection, `gr_silu`, `gr_up_mix_kernel<ushort>`; `f8` (`hc_fp8`): `hc_read_f8`, `fp8_a8_gemm_f32`, `gr_silu_q_kernel<true>`, `gr_up_mix_f8` which is `gr_up_mix_q_kernel<true>` with E4M3 on both sides; int8 (`dense_i8` rows) : `hc_read` int8 image, `i8_multi`, `gr_silu_q_kernel<false>`, `gr_up_mix_q` = `gr_up_mix_q_kernel<false>`. **R0M-KV holds `hc_fp8`, so it takes the FP8 variant** (`gr_up_mix_q_kernel<true>`, `mma.sync m16n8k32 ... f32.e4m3.e4m3.f32`). R0 takes the `bf` variant.
- The routed experts are separate: `expert_fp4.cpp` quantizes the HC output rows to NVFP4 (`fp4::quantize_tokens` on FP32 rows when `mixed32_ok`, otherwise `quantize_tokens_f16` on `mixed_h`) and runs the fused NVFP4 kernels (the `tma::kernel` launches). The same code runs for R0 and R0M-KV, and the expert bytes are identical (`experts` section `36bf0e63e417`).

Consequence: with identical expert bytes and identical expert kernels, the experts' own SwiGLU, requantization, accumulation and weighted reduction are identical between R0 and R0M-KV. What differs is the **input** to the experts (and to attention and the next layer): the HC mix output, which is produced with FP8 weights and FP8-quantized `lo` activations in R0M-KV and with BF16 matrices and BF16 activations in R0. The AFTERBURNER profile difference (`gr_up_mix_kernel<ushort>` 115.2 ms vs `gr_up_mix_q_kernel` 86.2 ms) is the HC up/mix kernel pair, which is consistent with this.

## 2. Path comparison (source-derived)

| Stage | R0 | R0M-KV | Differential error source |
|---|---|---|---|
| HC down product | BF16 (or hc8 copy) matrix, BF16 image of normed rows | `hc_fp8` rows (E4M3, BF16 row scale), activations E4M3 with per-token scale amax/448 (`hc_read_f8`, `fp8_a8_gemm_f32`) | **activation representation** (BF16 to E4M3 per token) and **weight representation** (BF16 to E4M3 per row) |
| HC low-rank SwiGLU (`gr_silu`) | FP32 `lo/HC`, SiLU in FP32, BF16 rounding of the result | FP32 SiLU then E4M3 quantization of the result (`gr_silu_q_kernel<true>`), amax/448 per token | **SwiGLU placement/precision**: the rounding after SiLU is E4M3 instead of BF16 |
| Requantization points | none between HC stages | one per half: `lo` to E4M3 (above) | **requantization**: new in R0M-KV |
| HC up product + mix | `gr_up_mix_kernel`: BF16 `m16n8k16` MMA, FP32 accumulate, the mix in FP32 | `gr_up_mix_q_kernel<true>`: E4M3 `m16n8k32` MMA with FP32 accumulate, epilogue scales `sum * s_token * s_row`, mix as `gr_mix_r_kernel` | **arithmetic**: FP8 products with FP32 accumulation instead of BF16 products (accumulation order and width differ; source comment says the mix arithmetic is the same) |
| HC outputs | `mixed` FP32 (taps only), `mixed16` BF16, `mixed_h` FP16 | same set | none (same rounding to BF16/FP16 of the FP32 mix) |
| Routed-expert input quantization | NVFP4 from `mixed_h` | same | inherited difference only |
| Routed-expert gate/up, SwiGLU, requantization to NVFP4, down | fused NVFP4 kernels | same kernels, same bytes | none |
| Expert weighted reduction (`combine`) | engine code | same code | none |
| Dense projections | Q6_K/Q8_0 dense section (809,652,736 B) | `dense_i8`, int8 per-row weights, per-token int8 activations (`i8_gemm`) | **dense_i8 representation** (not examined at kernel level here; separate variant V1) |
| LM head | R0's head path | `head_i8` (509,552,640 B) | **head_i8** (variant V3) |
| PLE table | Q8_0 | IQ4_NL | **PLE representation** (variant V4; also CPU-estimable) |

## 3. What the TENSORFIRE harness can and cannot attribute

The harness (`tools/tensorfire`, paths `base`, `dp8`, `dp4`, `tc`) is an expert-only benchmark at the expert geometry (gate/up N=512 K=2048, down N=2048 K=512, NVFP4 weights with real R0 expert bytes). Its A/B/C columns (A = exact activations with independently dequantized weights, B = same quantized operands in FP64, C = the path's own arithmetic against FP64 on identical operands) separate representation error from arithmetic error for **expert kernels**.

- It models the **decode** dp4a path with q8_1 activations (`base`, `dp8`) and the native-FP4-activation recipes (`dp4`, `tc`). It has no model of the prefill NVFP4 `tma::kernel` path and none of the HC kernels. It **cannot measure `gr_up_mix_q_kernel`**, and extending it to the HC path (a new bench path) is outside the instruction "no new tooling beyond the smallest variant set".
- Numbers already in `NUMERICS.md` for the expert stage (median rel_l2 over 68 records at rpe <= 4):

| Quantity | base (q8_1) | tc / dp4 (FP4 activations) |
|---|---|---|
| C: gate/up arithmetic vs FP64 on own operands | 7.5e-08 | 3.5e-08 |
| C: down arithmetic vs FP64 | 6.2e-08 | 3.5e-08 / 3.6e-08 |
| C: weighted reduction vs FP64 | 6.7e-08 | 6.7e-08 |
| A/B: gate activation representation error | 9.3e-03 | 9.1e-02 |
| A/B: SwiGLU `h` (incl. requantization) | 1.26e-02 | 1.23e-01 |
| A: end-to-end y vs exact | 1.53e-02 | 1.45e-01 |

 Arithmetic (C) is about 1e-7 on every path and weighted reduction is shared bit for bit. The expert-stage error is almost entirely **activation representation** (q8_1 1.5e-2, FP4 1.45e-1 end to end) and the **requantization of `h`**. Since R0 and R0M-KV run the same expert kernels, this error is common to both and is not a modernization difference. The harness therefore attributes **zero differential error** to expert arithmetic, SwiGLU, requantization and weighted reduction, and it identifies the HC path as where the two packs differ. The NVFP4-activation recipe used by the prefill kernels is a different, larger-error activation format than q8_1, so prefill and decode have different expert error floors for both packs equally.
- Separated error terms for R0M-KV vs R0 (what is known and what is not):

| Term | Differential vs R0 | Evidence now | How to measure |
|---|---|---|---|
| activation representation (HC `lo` and normed rows to E4M3; dense int8 activations) | present | source only | CPU FP64 reference of the HC stage on captured layer inputs (A/B/C columns by analogy), then variant V2; or the dense V1 |
| SwiGLU (HC `gr_silu` rounding) | present (BF16 vs E4M3 target) | source only | same CPU reference |
| requantization | present (one E4M3 requantization per HC half) | source only | same |
| arithmetic (FP8 MMA with FP32 accumulate vs BF16 MMA) | present, expected near 1e-7 relative like the harness's C column | analogy with C columns | same |
| weighted reduction (expert combine) | none (same code, same bytes) | source + harness C column (6.7e-08) | n/a |
| expert kernels | none | source + identical `experts` hash | n/a |

## 4. Harness run

The harness's CPU-only self-test (`tensorfire_bench --selftest --cpu-only`) needs the CUDA 13.5 build (`nix build .#tensorfire-bench`, which runs it in `checkPhase`) and tests formats, quantizers and MMA fragment maps. It does not examine the HC path, so it was not run here. The `--check` path (device FP64 comparison on real R0 expert bytes) needs a GPU and is deferred to FEAT-002:

```
tensorfire_bench --pack /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --layers 40 --paths base,tc,dp8,dp4 \
  --dists rpe --tokens 8,32 --rpe 4 --iters 20 --warmup 5 --check-out raw/r0mkv.check.jsonl --out raw/r0mkv.csv
```

It is only useful in FEAT-002 if the session budget allows, because the expert comparison is already in `NUMERICS.md`. Priority in FEAT-002 is the variant that isolates the HC path (V2 in `variants-plan.md`).
