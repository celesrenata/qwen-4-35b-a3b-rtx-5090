# LV-02C expert-kernel comparison (2026-12-10)

Question: does another expert kernel read the Qwen4 NVFP4 experts faster than the engine's own at DFlash2 verification geometries?
Answer: no. The deployed expert call is already at 73 to 90 percent of the memory floor at wide windows, and every candidate is 16 to 53 percent slower than it. Decision: **reject**, nothing is wired into the engine. Sources and licences: `docs/leviathan/LV02C_KERNEL_SOURCES.md`.

## What the control is

The task context assumed the dp4a multi kernels (`native_expert_grouped`) are the engine's expert path. Reading `Verifier::tile_type` (`expert_resources.cpp:32`) shows otherwise: for NVFP4 experts at n_embd 2048 and n_ff 512 on the zero-doorbell path (`ar_on()`, the deployed one) it returns 40, and `record_moe.cpp` then calls `moe::gate_up_tile` and `moe::down_tile` (`src/kernels/cuda/moe_tile.cu`, `expert_tile.cuh`, `expert_tma.cuh`): persistent TMA-fed tensor-core kernels, W4A16 with f16 activations. So:
- Control = `control_tile`, the tile experts, called exactly as `record_moe.cpp` does.
- `control_dp4a` (`native_expert_grouped`) is measured as a reference. It is what the engine runs for the formats and geometries the tiles do not cover. It is not interchangeable at the narrow geometry: its q8_1 activations give 1.2e-2 to 1.8e-2 relative error against the FP64 reference where the tiles give 3.5e-4, so using it for some windows and the tiles for others would change greedy outputs.
- The model geometry is n_embd 2048, expert n_ff 512, **top-8** of 256 experts, 40 layers (the engine's own window records: `k` 8, `blob` 1,769,488 bytes). The task brief said k 10; the Qwen4 path in this tree runs top-8.

## Method

Bench `lv02_expert_bench` (Basalt patches 0005 to 0010, `tests/models/qwen4exp/kernels/lv02_expert_bench.cpp` and `lv02_expert_kernels.cu`). Synthetic NVFP4 blobs in the engine's layout (36-byte blocks, 16-byte FP32 tail), 12 layers of 256 experts so the 96 MB L2 never holds a layer's experts. Each geometry runs a CUDA graph of 12 plans (a different set of experts per plan), 20 replays after 3 warm-ups, twice (the spread column). Reference: FP64 on dequantized weights and exact FP32 activations, on the first 48 entries of the first plan; every candidate also against the control on every entry.

Two plan sources:
- Sampled: each row picks 8 distinct experts from a popularity law fitted per R to the measured mean unique experts per layer of the 185-task corpus (`lv02a-profile`: 22.4 at 4.7 rows, 88.0 at 26.3 rows). That profile counted plan groups of at most 8 entries as experts; the corrected rerun (`lv02a2-profile`) gives 22.3 and 85.9, so the sampled plans have about 2% more unique experts than measured at the widest windows. The captured-plan sweep uses the engine's own routed ids and is not affected. Activations are Gaussian with a few outlier channels.
- Captured: the engine's own FFN input rows and routed ids (`BASALT_QWEN4_LV02_CAP`, opt-in, layers 2, 10, 20, 30, 38, every 12th window) from `spec_probe2` on synthetic prompts at concurrency 1, 2, 4, 6: 2,245 windows, row classes 1 to 48, 162 MB on esnixi under `/var/lib/foxfire/leviathan/lv02/lv02c-bench/cap`. Nothing left that host. The expert weights stay synthetic; plans and activations are real.

Kernels (all new, own code): `f16_*` W4A16 on `mma.m16n8k16` f16 with exact E2M1 x UE4M3 weights and per-token power-of-two scaled f16 activations; `fp4t1`, `fp4t2` native block-scaled `mma.kind::mxf4nvf4` m16n8k64 on the blob's own bytes, activations quantized to one or two FP4 terms; `m1`, `m2` one or two 16-row tiles a block; `fused_*` one persistent kernel with a grid barrier between gate/up+SwiGLU and down. All use 256-thread blocks, a k split over 8 warps, programmatic dependent launch between kernels, and load the down weights before the h rows are prepared. `roofline_read` reads only the plan's unique expert blobs with 16-byte loads (the memory floor of the call on that plan). A bench program is the parity test of a new kernel here: each candidate is compared against FP64 and the control, must write every entry row, must give identical bits on a second run, and its time includes its activation preparation.

## Results

Sampled plans (two repeats; us per call of one layer, GB/s of unique expert bytes):


**Native narrow geometry (R = 1, 2)**

| R | rows/expert | kernel | us | spread | GB/s | of roofline | err vs FP64 | err vs control_tile | numerics |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 1.00 | roofline_read | 9.9 | 0.0 | 1432 | 100% |  |  |  |
| 1 | 1.00 | control_tile | 17.5 | 4.9 | 811 | 57% | 3.7e-04 |  | control |
| 1 | 1.00 | control_dp4a | 16.1 | 2.2 | 880 | 61% | 1.7e-02 | 1.7e-02 | control |
| 1 | 1.00 | f16_m1 | 18.2 | 1.0 | 777 | 54% | 3.7e-04 | 4.7e-07 | ok |
| 1 | 1.00 | fused_f16_m2 | 18.4 | 1.2 | 770 | 54% | 3.7e-04 | 4.7e-07 | ok |
| 1 | 1.00 | fp4t2_m1 | 22.5 | 6.2 | 628 | 44% | 1.3e-02 | 1.3e-02 | worse than control |
| 2 | 1.16 | roofline_read | 16.9 | 1.5 | 1444 | 100% |  |  |  |
| 2 | 1.16 | control_tile | 22.9 | 1.0 | 1069 | 74% | 3.5e-04 |  | control |
| 2 | 1.16 | control_dp4a | 20.4 | 0.0 | 1203 | 83% | 1.5e-02 | 1.5e-02 | control |
| 2 | 1.16 | f16_m1 | 26.5 | 1.0 | 925 | 64% | 3.5e-04 | 2.4e-06 | ok |
| 2 | 1.16 | fused_f16_m2 | 30.3 | 1.0 | 808 | 56% | 3.5e-04 | 2.4e-06 | ok |
| 2 | 1.16 | fp4t2_m1 | 30.8 | 1.2 | 794 | 55% | 1.6e-02 | 1.6e-02 | worse than control |

**Wide speculative geometry (R >= 6)**

| R | rows/expert | kernel | us | spread | GB/s | of roofline | err vs FP64 | err vs control_tile | numerics |
|---|---|---|---|---|---|---|---|---|---|
| 6 | 1.78 | roofline_read | 29.8 | 0.0 | 1600 | 100% |  |  |  |
| 6 | 1.78 | control_tile | 41.0 | 4.7 | 1163 | 73% | 3.0e-04 |  | control |
| 6 | 1.78 | control_dp4a | 40.1 | 0.1 | 1188 | 74% | 1.6e-02 | 1.6e-02 | control |
| 6 | 1.78 | f16_m1 | 45.9 | 0.2 | 1037 | 65% | 3.0e-04 | 2.2e-06 | ok |
| 6 | 1.78 | fused_f16_m2 | 48.9 | 2.4 | 974 | 61% | 3.0e-04 | 2.2e-06 | ok |
| 6 | 1.78 | fp4t2_m1 | 53.8 | 0.5 | 885 | 55% | 1.5e-02 | 1.5e-02 | worse than control |
| 8 | 1.80 | roofline_read | 43.4 | 3.8 | 1448 | 100% |  |  |  |
| 8 | 1.80 | control_tile | 48.4 | 0.2 | 1299 | 90% | 3.3e-04 |  | control |
| 8 | 1.80 | control_dp4a | 52.7 | 1.3 | 1193 | 82% | 1.4e-02 | 1.4e-02 | control |
| 8 | 1.80 | f16_m1 | 61.9 | 1.3 | 1015 | 70% | 3.4e-04 | 3.4e-05 | ok |
| 8 | 1.80 | fused_f16_m2 | 59.8 | 3.4 | 1051 | 73% | 3.4e-04 | 3.4e-05 | ok |
| 8 | 1.80 | fp4t2_m1 | 68.8 | 0.5 | 913 | 63% | 1.4e-02 | 1.4e-02 | worse than control |
| 16 | 2.17 | roofline_read | 68.4 | 1.0 | 1526 | 100% |  |  |  |
| 16 | 2.17 | control_tile | 80.4 | 2.1 | 1299 | 85% | 3.6e-04 |  | control |
| 16 | 2.17 | control_dp4a | 86.0 | 0.6 | 1214 | 80% | 1.7e-02 | 1.7e-02 | control |
| 16 | 2.17 | f16_m1 | 105.5 | 0.1 | 990 | 65% | 3.6e-04 | 7.1e-06 | ok |
| 16 | 2.17 | fused_f16_m2 | 93.9 | 1.6 | 1111 | 73% | 3.6e-04 | 7.1e-06 | ok |
| 16 | 2.17 | fp4t2_m1 | 109.9 | 1.0 | 950 | 62% | 1.7e-02 | 1.7e-02 | worse than control |
| 24 | 2.34 | roofline_read | 91.5 | 1.8 | 1586 | 100% |  |  |  |
| 24 | 2.34 | control_tile | 107.0 | 2.3 | 1356 | 85% | 2.7e-04 |  | control |
| 24 | 2.34 | control_dp4a | 126.5 | 3.6 | 1147 | 72% | 1.8e-02 | 1.7e-02 | control |
| 24 | 2.34 | f16_m1 | 146.3 | 4.7 | 992 | 63% | 2.7e-04 | 6.0e-06 | ok |
| 24 | 2.34 | fused_f16_m2 | 124.9 | 5.9 | 1162 | 73% | 2.7e-04 | 6.0e-06 | ok |
| 24 | 2.34 | fp4t2_m1 | 143.6 | 2.9 | 1011 | 64% | 1.2e-02 | 1.4e-02 | worse than control |
| 32 | 2.46 | roofline_read | 116.7 | 1.2 | 1577 | 100% |  |  |  |
| 32 | 2.46 | control_tile | 132.7 | 0.5 | 1387 | 88% | 3.6e-04 |  | control |
| 32 | 2.46 | control_dp4a | 151.6 | 8.9 | 1214 | 77% | 1.7e-02 | 1.8e-02 | control |
| 32 | 2.46 | f16_m1 | 183.3 | 3.8 | 1004 | 64% | 3.6e-04 | 2.0e-05 | ok |
| 32 | 2.46 | fused_f16_m2 | 156.4 | 2.7 | 1177 | 75% | 3.6e-04 | 2.0e-05 | ok |
| 32 | 2.46 | fp4t2_m1 | 184.5 | 0.9 | 997 | 63% | 1.6e-02 | 1.6e-02 | worse than control |
| 64 | 3.18 | roofline_read | 177.8 | 4.7 | 1604 | 100% |  |  |  |
| 64 | 3.18 | control_tile | 205.1 | 2.3 | 1391 | 87% | 3.5e-04 |  | control |
| 64 | 3.18 | control_dp4a | 305.0 | 7.2 | 935 | 58% | 1.7e-02 | 1.8e-02 | control |
| 64 | 3.18 | f16_m1 | 283.2 | 0.9 | 1007 | 63% | 3.5e-04 | 1.7e-05 | ok |
| 64 | 3.18 | fused_f16_m2 | 235.2 | 4.9 | 1212 | 76% | 3.5e-04 | 1.7e-05 | ok |
| 64 | 3.18 | fp4t2_m1 | 278.3 | 0.6 | 1025 | 64% | 1.5e-02 | 1.5e-02 | worse than control |

us of the candidates includes their activation preparation (`us_prep`); control_tile prepares inside its first kernel; roofline_read reads the plan's unique blobs only.

Captured plans and activations:


**Native narrow geometry (R = 1, 2)**

| R | rows/expert | kernel | us | spread | GB/s | of roofline | err vs FP64 | err vs control_tile | numerics |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 1.00 | roofline_read | 9.9 | 0.1 | 1428 | 100% |  |  |  |
| 1 | 1.00 | control_tile | 15.4 | 0.9 | 917 | 64% | 3.5e-04 |  | control |
| 1 | 1.00 | control_dp4a | 14.7 | 0.0 | 965 | 68% | 1.4e-02 | 1.4e-02 | control |
| 1 | 1.00 | f16_m1 | 16.7 | 0.0 | 845 | 59% | 3.5e-04 | 7.8e-07 | ok |
| 1 | 1.00 | fused_f16_m2 | 17.8 | 0.0 | 796 | 56% | 3.5e-04 | 7.8e-07 | ok |
| 1 | 1.00 | fp4t2_m1 | 19.4 | 0.0 | 728 | 51% | 1.5e-02 | 1.5e-02 | worse than control |
| 2 | 1.28 | roofline_read | 14.7 | 0.0 | 1502 | 100% |  |  |  |
| 2 | 1.28 | control_tile | 21.7 | 1.0 | 1021 | 68% | 3.5e-04 |  | control |
| 2 | 1.28 | control_dp4a | 20.9 | 1.2 | 1056 | 70% | 1.2e-02 | 1.2e-02 | control |
| 2 | 1.28 | f16_m1 | 25.7 | 0.1 | 859 | 57% | 3.5e-04 | 5.1e-07 | ok |
| 2 | 1.28 | fused_f16_m2 | 27.5 | 2.6 | 804 | 54% | 3.5e-04 | 5.1e-07 | ok |
| 2 | 1.28 | fp4t2_m1 | 28.1 | 0.0 | 787 | 52% | 1.5e-02 | 1.5e-02 | worse than control |

**Wide speculative geometry (R >= 6)**

| R | rows/expert | kernel | us | spread | GB/s | of roofline | err vs FP64 | err vs control_tile | numerics |
|---|---|---|---|---|---|---|---|---|---|
| 8 | 1.97 | roofline_read | 36.2 | 1.2 | 1587 | 100% |  |  |  |
| 8 | 1.97 | control_tile | 47.9 | 7.6 | 1200 | 76% | 3.7e-04 |  | control |
| 8 | 1.97 | control_dp4a | 45.3 | 0.0 | 1271 | 80% | 1.2e-02 | 1.2e-02 | control |
| 8 | 1.97 | f16_m1 | 59.4 | 1.6 | 968 | 61% | 3.7e-04 | 6.5e-06 | ok |
| 8 | 1.97 | fused_f16_m2 | 54.2 | 1.1 | 1061 | 67% | 3.7e-04 | 6.5e-06 | ok |
| 8 | 1.97 | fp4t2_m1 | 63.9 | 0.2 | 900 | 57% | 1.6e-02 | 1.7e-02 | worse than control |
| 16 | 2.37 | roofline_read | 60.7 | 2.7 | 1577 | 100% |  |  |  |
| 16 | 2.37 | control_tile | 70.7 | 0.1 | 1353 | 86% | 3.6e-04 |  | control |
| 16 | 2.37 | control_dp4a | 78.8 | 4.0 | 1215 | 77% | 1.3e-02 | 1.3e-02 | control |
| 16 | 2.37 | f16_m1 | 97.8 | 1.9 | 979 | 62% | 3.6e-04 | 1.4e-05 | ok |
| 16 | 2.37 | fused_f16_m2 | 82.9 | 0.2 | 1154 | 73% | 3.6e-04 | 1.4e-05 | ok |
| 16 | 2.37 | fp4t2_m1 | 97.4 | 4.8 | 982 | 62% | 1.6e-02 | 1.6e-02 | worse than control |
| 24 | 3.23 | roofline_read | 65.6 | 3.6 | 1605 | 100% |  |  |  |
| 24 | 3.23 | control_tile | 78.0 | 2.5 | 1350 | 84% | 3.5e-04 |  | control |
| 24 | 3.23 | control_dp4a | 99.4 | 6.0 | 1059 | 66% | 1.2e-02 | 1.2e-02 | control |
| 24 | 3.23 | f16_m1 | 107.7 | 1.3 | 978 | 61% | 3.5e-04 | 1.7e-05 | ok |
| 24 | 3.23 | fused_f16_m2 | 92.5 | 3.1 | 1138 | 71% | 3.5e-04 | 1.7e-05 | ok |
| 24 | 3.23 | fp4t2_m1 | 110.6 | 1.0 | 952 | 59% | 1.6e-02 | 1.6e-02 | worse than control |
| 32 | 4.94 | roofline_read | 56.6 | 1.5 | 1621 | 100% |  |  |  |
| 32 | 4.94 | control_tile | 72.4 | 2.7 | 1267 | 78% | 3.6e-04 |  | control |
| 32 | 4.94 | control_dp4a | 117.2 | 0.5 | 782 | 48% | 1.2e-02 | 1.2e-02 | control |
| 32 | 4.94 | f16_m1 | 102.9 | 1.5 | 891 | 55% | 3.6e-04 | 1.9e-05 | ok |
| 32 | 4.94 | fused_f16_m2 | 92.8 | 5.0 | 989 | 61% | 3.6e-04 | 1.9e-05 | ok |
| 32 | 4.94 | fp4t2_m1 | 107.4 | 1.9 | 854 | 53% | 1.6e-02 | 1.6e-02 | worse than control |
| 39 | 4.07 | roofline_read | 84.1 | 4.9 | 1611 | 100% |  |  |  |
| 39 | 4.07 | control_tile | 102.8 | 0.3 | 1318 | 82% | 3.3e-04 |  | control |
| 39 | 4.07 | control_dp4a | 151.2 | 12.5 | 897 | 56% | 1.1e-02 | 1.2e-02 | control |
| 39 | 4.07 | f16_m1 | 142.4 | 0.6 | 951 | 59% | 3.3e-04 | 6.2e-06 | ok |
| 39 | 4.07 | fused_f16_m2 | 123.4 | 2.5 | 1098 | 68% | 3.3e-04 | 6.2e-06 | ok |
| 39 | 4.07 | fp4t2_m1 | 143.7 | 4.1 | 943 | 59% | 1.5e-02 | 1.6e-02 | worse than control |

us of the candidates includes their activation preparation (`us_prep`); control_tile prepares inside its first kernel; roofline_read reads the plan's unique blobs only.

Weighted by the corpus window mix (rows of each window mapped to the nearest measured R, `lv02c_verdict.py`):

| plans | repeat | control_tile us/call | best candidate (`fused_f16_m2`) | `f16_m1` | decision |
|---|---|---|---|---|---|
| sampled | 1 | 98.3 | 1.157x the control | 1.334x | reject |
| sampled | 2 | 97.4 | 1.197x | 1.375x | reject |
| captured | 1 | 75.7 | 1.170x | 1.334x | reject |
| captured | 2 | 74.7 | 1.189x | 1.344x | reject |

Candidates that beat the control at no geometry: all. Gain at the decision threshold (5 percent of weighted expert time): 0.0 percent in all four runs. The device's streaming read bandwidth (`roofline_read`) is 1.43 to 1.62 TB/s; the nominal peak is 1.79 TB/s.

Numerics: f16 candidates match the control's accuracy (3.0e-4 to 4.6e-4 against FP64; against the tile control 5e-7 to 3e-5, a different summation order). FP4 with one term: 0.14 to 0.19 error. FP4 with two terms: 1.2e-2 to 1.9e-2, about 40 times worse than the tiles and equal to the dp4a path's activation rounding, so it fails the parity rule (at most 1.25x the control's error) at every geometry.

Nsight Compute counters (`lv02c-ncu4`, R = 2 and R = 24 plans mixed, kernel replay, so times are the replay's; L2 hit rate and bytes are the useful part): the deployed `xt::gate_up_tma` L2 hit 47.6 percent (reads 116 MB through L2 for 58 MB from device memory), `xt::down_tma` 43.4 percent (53 MB for 29 MB). The dp4a kernels: `native_gu_multi` 19.3 percent, `native_down_sub8` 36.4 percent. The candidates: `gu_kernel` 32 to 52 percent, `down_kernel` 8 to 15 percent, `fused_kernel<0,2>` 10.9 percent, `read_blobs` 0.5 percent (a pure stream). A miss is a 32-byte read from device memory (`dram__bytes_read.sum` is not available on this card and driver).

## Reading the numbers

- Wide windows (R >= 8): the tile experts move 1.2 to 1.4 TB/s, which is 73 to 90 percent of the floor of the same plan. The most the experts could still gain here is 10 to 27 percent of their time, about 4 to 11 percent of a window, and only with a kernel that beats a TMA-fed persistent design; the best candidate (`fused_f16_m2`) reaches 61 to 76 percent of the floor. Loads straight from global memory with 4-byte words (candidates) do not keep the memory system as full as the bulk TMA copies of the tiles.
- Narrow windows (R = 1, 2, the native path): the tiles take 15 to 23 us against a floor of 10 to 17 us; dp4a is 1 to 2.5 us faster but changes outputs (above). The remaining gap is launch and dependency latency of a two-kernel call, which a fused kernel did not remove here (the fused candidates are 1 to 8 us slower than the tiles). Native windows are not the deployed throughput mode.
- Bytes read per window do not change with the kernel: LV-02A found 302 to 412 MB of unique expert weights per committed token at 1.7 to 2.45 rows per expert (corrected profile). A faster reader cannot lower that; only fewer unique experts per committed token can, and the audit showed the scheduler cannot change it without changing routing.

## Closed negative

- W4A16 f16 mma kernels, one or two tiles a block, split or fused: slower than the deployed tile experts at every geometry (1.16x to 1.54x the time).
- Native FP4 block-scaled mma, one or two activation terms: slower and numerically worse (error about 40x the control's).
- Fused gate/up+SwiGLU+down persistent kernel: best of the candidates at R >= 8 (61 to 76 percent of the floor), still 15 to 20 percent behind the tiles.
- dp4a as a replacement: not permitted (changes outputs); it is 5 percent faster to 8 percent slower than the tiles up to R = 12 and 7 to 50 percent slower from R = 16.
- Not reopened: TENSORFIRE generic tensor-core kernels (this work is a comparison at one geometry, with the results above).

## Limits

- Expert weights are synthetic random NVFP4 (scale profiles taken from the packs); throughput of a kernel that reads each byte once does not depend on their values, the error figures do depend on the activations and weights and are relative to an FP64 reference of the same weights.
- Captured activations come from five layers every 12th window of five synthetic prompt kinds; no homelab traffic.
- The bench measures expert calls on an otherwise idle card in a graph of 12 plans. In the engine they overlap with attention and GDN work through PDL and graph scheduling; the expert share of a window (about 40 percent at R = 24: 40 layers x 107 us against the 10 ms window of the corpus profile) is derived, not measured in place.
- L2 and device-memory counters mix R = 2 and R = 24 plans.

## Runs

| item | id / path |
|---|---|
| bench binary (final) | `/nix/store/awc7incm5561al6a322rh9j1zj57pvjz-basalt-qwen4-lv02-tests-0.7.2/bin/lv02_expert_bench`, sha256 `0bd291cbec1bcede5cf92bfb5745e4ac4b15e762fb904eadedaec1a4a5542b8e` (patches 0001 to 0010; `ctest -L cpu` 136/136) |
| capture engine | `/nix/store/fsvfgvaxrakkz0ssw4l8i2d1rzbkpykd-basalt-qwen4-lv02-0.7.2`, `bin/basalt` sha256 `25ab2d13412b917a5aeefdf27c30fc21b74b61ee70d13ecd46a385b02ab255e6` (patches 0001 to 0006) |
| final comparison (two repeats, sampled and captured) | gpuq `20261210-094311-lv02c5-bench`, succeeded, verdict pass; data `/var/lib/foxfire/leviathan/lv02/lv02c5-bench/` |
| counters | gpuq `20261210-094311-lv02c-ncu4`, succeeded; `/var/lib/foxfire/leviathan/lv02/lv02c-ncu4/summary.txt` |
| capture run | gpuq `20261210-085523-lv02c-bench`, succeeded (v1 kernels, dp4a as control); captured plans in `lv02c-bench/cap` |
| earlier runs (kernels v1 and v2, dp4a as control) | `20261210-085257-lv02c-smoke`, `-085523-lv02c-bench`, `-090902-lv02c2-bench`; `-092615-lv02c3-bench` and `-092917-lv02c4-bench` (tile control) |
| failed counter runs of the engine server under ncu | `20261210-013906-lv02a-ncu`, `-070250-lv02a-ncu2`, `-085332-lv02a-ncu3`: the server's 300 s engine-silence watchdog ends the engine while a kernel is replayed; replaced by ncu on the bench (`lv02c-ncu2` to `-ncu4`) |
| tools | `tools/leviathan/lv02c_verdict.py` (validity, decision, capture check), `lv02c_table.py`, `lv02c_ncu.py`, `mk_lv02c_jobs.py`; tests `tests/leviathan/test_lv02c_verdict.py` |
