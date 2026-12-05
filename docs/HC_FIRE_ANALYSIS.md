# HC-FIRE: hyper-connection dispatch analysis (OVERDRIVE FEAT-003)

Evidence classes used below: **trace** (Campaign R Nsight Systems, `results/combustion/raw/cr-w1-r1/cr-05-nsys/nsys_decode_8K_spec2.sqlite`, 8K decode, `--spec 2`), **source** (control `53aa09a6` under `third_party/basalt`, upstream `bd262913` under `work/upstream/basalt`), **CPU numerics** (`tools/wildfire/hc_reference.py` on the real pack), **not measured** (kernel bit-exactness, ncu counters, any speed claim of a candidate). Nothing here ran on a GPU.

## 1. The 243 launches, reconciled from the trace

`python3 tools/wildfire/hc_reconcile.py <sqlite>` groups the `hc8_*` kernels by `graphId` and counts launches as distinct correlation ids (one per `cudaGraphLaunch`):

| graphId | kind | verifier width (norm gridY) | launches | hc8 kernels | per launch | hc8 kernel time per launch |
|---|---|---|---|---|---|---|
| 2 | verify | 1 | 5 | 1,215 | 243 | 1.340 ms |
| 11 | verify | 2 | 27 | 6,561 | 243 | 1.681 ms |
| 17 | verify | 3 | 1 | 243 | 243 | 1.920 ms |
| 23 | verify | 4 | 2 | 486 | 243 | 2.196 ms |
| 8, 14, 20, 26 | MTP draft | 1 to 4 | 5, 26, 1, 2 | 45, 234, 9, 18 | 9 | 0.055 to 0.065 ms |

Total graph kernels 8,811 = 2,937 of each of `hc8_norm`, `hc8_down`, `hc8_up` (35 verify launches x 243 + 34 draft launches x 9). Eager `hc8_dequant_bf16_kernel` (4,920) is load time, not decode.

**243 = 3 x (40 x 2 + 1)**: three kernels per read; a read per attention half and per FFN half of each of 40 layers (`hc_attn_*`, `hc_ffn_*`; `record_layer.cpp` `gr_read_group` halves 0 and 1) plus one read for the output head (`record_head.cpp`, no inject matrix: its `hc8_down` grid is 128 CTAs against 130 elsewhere, see the trace). Every verify graph has the same 243 nodes whatever its width; the width only sets the norm grid's Y and the per-token loops. Draft graphs hold 3 reads (the drafter has one layer: 2 halves plus its head).

Mean kernel time per verify launch over the 35 launches is 1.669 ms, which is the 1.66 ms of the directive. It is a sum of kernel durations (3 kernels x 81 reads x about 20.6 us), not an elapsed time: the trace does not say how much of it overlaps other streams. Per-kernel means: norm 2.20 us, down 10.58 us, up 7.80 us.

## 2. The contract (source: `hc8_gr.cu`, comments and code)

Dimensions: n = 2048 (n_embd), hc = 4 streams, D = hc x n = 8192, lr = 256 (`hc_lr`), T = 1 to 4 tokens per verify window (`MT = kFusedGrMaxT = 8` is the compiled maximum). Residual state R is `[T, 4, 2048]` fp32.

1. **norm** (grid (4, T) x 256 threads, 26 regs): when `apply`, `R' = R + bo_prev * 2 sigmoid(inj_prev[c] / hc)` written to `R_out` (in place in the decode graph), then `rs[c] = rsqrt(mean_i R'[c,i]^2 + eps)`, eps = 1e-6 (`verify/common.hpp:13`).
2. **down** (grid 130 x 160 threads, 128 regs, 320 B static smem, `DOWN_ROWS = 2`; 128 CTAs for the head): `xn[c,i] = R'[c,i] * w_norm[c*n+i] * rs[c]` is formed on the fly. Rows k < lr of the down matrix give `lo[k] = silu((Wd[k] . xn) / hc)`; the four rows of the inject matrix give `inject[c] = Wi[c] . xn`. Per thread: whole 32-wide scale groups, `acc[2][8]` registers, the int8 code times `w_norm` times the activation in fp32 fma, one f16 scale per group applied to the group's partial sum together with `rs`.
3. **up** (grid 256 x 256 threads, 70 regs, 16 KiB smem for `lo`): one warp per output column d: `mixed[d] = mean_c xn[c,d] * sigmoid(Wu[c*n+d] . lo)`; a lane takes 4-value chunks of the 256-wide `lo`, the f16 scale is per 32 values.

Normalization order: residual update, then sum of squares and rsqrt, then the weighted normalization, then the matrices. Accumulation: fp32 fma with a per-token independent order, so a token's values do not depend on the window width (asserted for the float64 contract in `tests/wildfire/test_hc_reference.py`; for the kernels it is the claim at the top of `hc8_gr.cu` and a Campaign O cell).

**Weights**: the pack's bf16 tensors (`blk.L.hc_{attn,ffn}_{down,up,inject}.weight`, `output_hc_{down,up}.weight`, `*_norm.weight` fp32 with 8192 values) plus the `hc8` section (250 entries, 0.351 GiB): int8 codes and f16 scales per 32 consecutive values of a row, `s = f16(absmax/127)`, `q = clip(rint(w/s), -127, 127)`. The decode graph reads only the int8 copy. **Activations** are fp32 (no activation quantization in hc8). Per read: weights about 4.4 MB (down 2.0 MiB + 0.125 MiB scales, up the same, inject 32 KiB), `w_norm` 32 KiB, residual 32 KiB per token.

Intermediate traffic per read and token (source-derived, not measured): norm reads R (32 KiB) and writes R_out (32 KiB) and `rs` (16 B); each of the 130 down CTAs re-reads the whole R_out row for its token and `w_norm` (L2 hits are expected, DRAM traffic is not measured); `lo` (1 KiB) and `inject` go out; each of the 256 up CTAs copies `lo` into shared memory and reads its 8 columns' worth of `R_out`, `w_norm`; `mixed` (8 KiB) is written. Three dependent launches per read, serial on one stream.

Floor guide: 4.4 MB of weights at 1.8 TB/s is about 2.4 us, against 20.6 us measured for the three kernels. That gap is a latency and occupancy problem (130 and 256 CTAs on 170 SMs, a short norm kernel ahead of each, three launches per read), not a bandwidth one. The 2x target is therefore plausible in principle; it is an engineering target, not an outcome.

## 3. Why the fused Tensor Core read is not selected (source)

Control: `decode/verify/record.hpp:59` `dec_hc = hc_fused_supported() && shape_is_flash() && !g.dense()`; the draft path has the same gate (`mtp/forward.cpp:18`). `hc_fused.cu` is compiled for Flash-Next constants (N = 2560, LR = 320, 512 experts, router part), and this model is `kA3b` (2048, lr 256, 256 experts), so `dec_hc` is false and every read takes `fused_gr_read_multi` -> `hc8_gr_read_multi` (three kernels). Eligibility facts that matter for a port: batch dimension T <= 8 per tile (`MAXT`, windows up to 64 tile), int8 copies required (`hc8_prepare`), `pub_ctr` (published accept counts) only on the single-tile path, and the read must not alter state that the speculative rollback restores: the read writes only R_out (in place), `lo`, `rs`, `inject`, `mixed`, all rewritten per window, so rollback needs nothing from it (source reading; confirmed only by the cr-02 rollback cell for the existing path).

Upstream `bd262913` (PR 1263 and later): `hc_fused_a3b.cu` is seven lines that define `HC_FUSED_N 2048`, `HC_FUSED_LR 256`, variant 1 (no router) and re-include `hc_fused.cu`; `hc_fused_read` hands `n_embd == 2048` reads to `hc_fused_read_a3b`. `record.hpp:60` becomes `dec_hc = hc_fused_supported() && !g.dense() && (shape_is_flash() || shape_index() == kA3bShape)`. Contract of that kernel (source): one launch per read, 256 threads, 98 KiB dynamic smem, TMA tensor maps of the int8 copies, 8-bit mma, the same hc8 section (no repack, `pack_equiv.py` already shows `hc8` unchanged), tiles of 8 tokens, same fp32 bits as `fused_gr_read_multi` by its own claim ("whose bits are fused_gr_read_multi's"). So the custom HC-2 port is dropped: HC-2 is the upstream candidate (`basalt-upstream-assimilation`) and its benefit is a Campaign O cell (dispatch check by kernel name, numerical equality of outputs, hc time per verify launch).

Where hc8 stays active on the upstream engine (source): `dec_draft_hcf()` in `mtp/forward.cpp` is still `hc_fused_supported() && shape_is_flash()`, so the MTP draft graphs keep three-kernel reads, 9 kernels per draft launch, 0.055 to 0.065 ms per launch in the trace, about 1% of the 6.44 ms round. Verify windows up to 64 rows are covered by the fused tiles.

## 4. Candidate disposition

| id | disposition |
|---|---|
| HC-0 | control, unchanged |
| HC-1 (template T, DOWN_ROWS = 1, patch 0006) | **not built.** Plan rule: only if upstream leaves hc8 active where it matters. The only remaining hc8 use is the draft graph, about 1% of a round, so a bit-exact retiling would gain at most a fraction of that |
| HC-2 | upstream fused read, benchmarked as part of the assimilation candidate (not measured) |
| HC-3, HC-4 | subsumed by the upstream kernel (one launch, int8 mma) |
| HC-5 (FP8/MXFP8) | not compiled: 1 byte per element like int8 with fewer mantissa bits, no bandwidth gain |
| HC-6 (CompileIQ) | not justified: hc8 kernels show 0 local memory per thread in the trace and no spills; the workstream doc gates it on local traffic |

## 5. CPU numerics on the real pack

`python3 tools/wildfire/hc_reference.py check work/packs/qwen4-radixark-nvfp4-text.basalt --out results/wildfire/overdrive/hc_reference_real_tensors.json`

- The 8-bit rule above reproduces the stored `hc8` copies **bit for bit** (codes, f16 scales, zero padding of the scale rows) for layers 0, 19, 39 (attention and FFN halves) and the output head: 7 cells, 20 matrices.
- Float64 contract with the 8-bit copy against bf16 weights, on synthetic N(0,1) activations of the real shape (real activations are not available on the CPU, so these are bounds, not production errors): relative L2 error of `lo` 0.5% to 1.1%, `inject` 0.2% to 1.5%, `mixed` 0.4% to 0.9%. This is the cost of the existing int8 copy that the control already pays; it is not a candidate's error.
- Not validated here: any CUDA kernel result, fp32 fma ordering (Python 3.13 `math.fma` and numpy do not reproduce it), and timing. Those are Campaign O cells and stay "source-derived" until measured.

## 6. Nsight Compute

Not run (no GPU use). The minimum metric set and the permission path (`FL_USER=root` for the window unit, no global profiling change) are in `docs/NSIGHT_STAGING.md` and the plan decision 1; the hc8 ncu cells are Campaign O's O-03 work.
