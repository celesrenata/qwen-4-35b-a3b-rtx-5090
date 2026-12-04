# WILDFIRE: performance workstreams (prepared; none touches the FIRST LIGHT baseline)

The FIRST LIGHT engine (`2a4a5a79...`, CUDA 13.3) and R0-Basalt stay immutable. Every workstream builds a separate engine or tool, gets its own store path and plan, and needs its own GPU authorization. No GPU measurement of Qwen4 exists yet, so the order below is a **procedure**: each item names the measurement that admits it. A static count from `docs/SM120_BASELINE.md` is a reason to look, never a cost.

## Gate 0: a profile window (prerequisite for W1 to W5)
After FL-01, one separately authorized window runs the FL-01 configuration under `nsys profile --trace=cuda,nvtx` (kernel list, launch counts, time per kernel for prefill and decode) and `ncu` on the top kernels (`launch__registers_per_thread`, `sm__warps_active`, `l1tex__t_bytes_pipe_lsu_mem_local_op_ld/st`, `dram__bytes`, `sm__inst_executed_pipe_tensor`). Needs `cudaPackages_13_3.nsight_systems` and `nsight_compute` in a staged closure. The output is the **dispatched-kernel table**: name, share of decode step time, share of prefill time, local-memory bytes. This table ranks everything below.

## Measured by FL-01 (docs/FL01_RESULTS.md)
Single sequence, 8K: decode 251 to 258 tok/s with MTP at 1.93 tokens per verify round (27 of 29 drafts accepted, drafting 0.57 ms per round). All 10,240 routed experts are resident in VRAM (16.9 GiB), so the expert tier and PCIe paths are idle at this size. The engine log says prefill experts run on **MMQ** (int8), so the native FP4 `OMMA` prefill kernels are not chosen for this pack. The 32-token prompt is too short to rank prefill. This changes W1: its first question is why `prefill MMQ` is chosen over `prefill_fp4`, which is a dispatch rule to read, before any new kernel. No kernel time shares exist yet; Gate 0 is still the prerequisite for ranks 2 to 6.

## Order
| Rank rule | Workstream | Admitted when | First measurement |
|---|---|---|---|
| 1 | **W6 CUDA 13.5, compiler only** | now: CPU-only, the build is running on `gremlin-1` | the same static audit on the 13.5 binary, diffed kernel by kernel (registers, frames, instruction classes, OMMA still present in the `sm_120a` cubin); GPU comparison only after Gate 0 |
| 2 | **W1 native FP4 decode experts** | expert kernels (`dm_*`, `native_gu*/down*`, `pk_moe`) hold a large share of decode time at the MTP window FL-01 runs (verify window 4) | M = 1, 2, 4, 8, 16, 32, 64, 128 for gate-up (2 × 512 × 2048) and down (2048 × 512) per expert, with routing drawn from the measured router distribution (top-8 of 256) |
| 3 | **W3 registers and spills** | a kernel in the dispatched table has local traffic (`l1tex` local bytes > 0) and > 2 % of step time | `ncu` before and after a launch-bound or `maxrregcount` change for that kernel only; CompileIQ searches only for these |
| 4 | **W4 native MTP experts** | FL-02 gives the acceptance rate and the drafter's share of step time | accepted and committed tokens per GPU millisecond, Q2_0 versus NVFP4 versus FP8 drafter experts quantized from the BF16 source |
| 5 | **W2 FP8 sparse indexer** | indexer scoring plus selection exceed a set share of step time at 32K and above (FL-04 context), or the indexer cache limits capacity (KV model: FP32 keys, 128 B per position and layer) | scoring and selection latency, temporary storage, block-selection agreement with the FP32 reference, long-context recall |
| 6 | **W5 native attention and fused KV writing** | QSA attention kernels hold a large decode share at long context | software dequantization versus block-scaled MMA where the geometry allows it; partial RoPE and the post-RoPE Hadamard stay the reference; the CPU-qualified Four Over Six writer as a separate variant |

The ranks after 1 are provisional. The Gate 0 table reorders them, and an item whose kernels are not dispatched is dropped, not optimized.

## W1: what is already known (static, no GPU)
- **Why the native FP4 kernels are prefill-only.** The 10 `OMMA.SF.16864 ... E2M1.E2M1.UE4M3` functions are `prefill::fp4::{gemm_kernel, gemm_kernel_256, batch_gemm_kernel}` in `src/prefill/moe_fp4.cu` and `fp4_dense.cu`, the `prefill_fp4` library (built for `sm_120a`). The decode expert path is `dm_*` and `native_*` in `dec_moe*`/`native_moe.cu`, which unpack E2M1 in registers and use `IDP.4A` against `block_q8_1` activations. Which path runs is decided by the token count, in the prefill and decode engines separately. Reading that dispatch and measuring it is W1's first task.
- **Why `window_gemm_nvfp4.cu` is absent from `bin/basalt`.** The `window_gemm` static library (`window_gemm.cu`, `window_gemm_f8.cu`, `window_gemm_nvfp4.cu`) is compiled, but only `model_gemma4`, `model_inkling2`, `dense` and its parity tests link it (`CMakeLists.txt` lines 281, 320, 428, 1307 to 1315). `model_qwen4exp`'s link line (line 209) does not, so the linker pulls none of its objects into the executable. It is not native FP4 either: it expands E2M1 to BF16 (`e2m1x8_bf16x2_scaled`) and runs `mma.sync.m16n8k16.bf16`. A W1 candidate therefore compares three kernels at the same geometry: dp4a (current), BF16 window GEMM (exists, unlinked), and block-scaled FP4 MMA (exists for prefill tiles).
- **Hybrid dispatcher.** Choose per call by the measured crossover in M: dp4a below it, FP4 MMA above it, with the window GEMM as a middle candidate. The crossover comes from the M sweep, not from instruction counts.

## W6: status
Branch `foxfire/cuda-13.5-candidate` (`50dd103`), derivation `/nix/store/vh2nh0fza19bmn8icmwxb24fk4xx67ak-basalt-qwen4-0.6.2.drv`, build started on `gremlin-1`. The host driver 620.70.06 reports CUDA 13.5, so no driver change is needed to run it later. The 13.3 binary is not touched.
