# SM120 static baseline of the compiled engine

Subject: `/nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt`, SHA-256 `2a4a5a79920ab250a1896b358d7673bc927714f86364044af5f1db070e2a8c7a` (216,924,216 bytes), built on `gremlin-1` from Basalt `53aa09a6` + patch 0001, nixpkgs `2786a2a7`, CUDA 13.3.73, gcc 15 host compiler (`cuda.backendStdenv`).

**What this is.** A static reading of the shipped machine code: `cuobjdump -lelf/-lptx/-sass/-res-usage` (13.3.73) over the binary, parsed by `tools/deploy/sass_audit.py`. **What this is not.** It is not evidence of what the engine runs. A kernel that is compiled may never be launched for this model, pack or flag set. Every statement below that names a path as *used* says so only where the engine source (read at `third_party/basalt`, same pin) makes the choice; otherwise it says *compiled*. Runtime dispatch evidence comes from FL-01 and later (section 8). Nothing here was run on a GPU.

Raw inputs on the builder (`~/sass/`): `sass.txt` (2.05 GB, SHA-256 `255a8846...495b`), `ptx.txt` (`23fd78f5...7bf5`), `res.txt` (`dbb80c94...3b27`). Committed summaries: `results/firstlight/sm120/sass-audit.json.gz` (per function: instruction classes, MMA opcode variants, registers, stack) and `results/firstlight/sm120/kernel-families.json` (per template family).

## 1. The binary

| Item | Value |
|---|---|
| Embedded cubins | 94: 93 `sm_120`, 1 `sm_120a` (cubin 66) |
| Embedded PTX | 93 files, all `.target sm_120`; none for `sm_120a` |
| Device functions with SASS | 3,752 (1,920 are the ggml `mul_mat_q` MMQ family) |
| Tensor Core instructions (static count) | IMMA int8 101,460 (`16816` 52,560 and `16832` 48,900); HMMA 3,028; OMMA 576; no QMMA (FP8 MMA), no DMMA, no `tcgen05`/`wgmma` (not present on SM120) |
| Native FP4 | `OMMA.SF.16864.F32.E2M1.E2M1.UE4M3.4X`, 576 instructions in **10 functions**, all in the `sm_120a` cubin |
| Hardware conversions | `F2FP.F16.E4M3.UNPACK_B` 1,484 (FP8 to F16), `F2FP.SATFINITE.E2M1.F32.PACK_AB_MERGE_C` 976 (F32 to FP4), `F2FP.SATFINITE.E4M3.F32.PACK_AB_MERGE_C` 188 |
| Other | `UTMALDG` (TMA) 126 in 78 functions; `LDGSTS` (cp.async) 3,970; integer dot product `IDP.4A` 215,410 |
| NEEDED / RUNPATH | `libcudart.so.13`, `libcublas.so.13`, `libcublasLt.so.13`, `libstdc++.so.6`, glibc; RUNPATH holds cudart, cublas, glibc, gcc-lib store paths only. `libcuda` is the host driver's (`/run/opengl-driver/lib`) |

The binary holds kernels for other model variants too: the `q4_flash`, `q4_moe` and `q4_a3b` namespaces are the same QSA and expert sources compiled for three Qwen4 shapes, and `mul_mat_q`, `exl3_*`, `vision::*` and `s2_*` are shared engine code. Counts per path below therefore describe **families**, not the subset this pack launches.

## 2. Instruction paths by component

Legend: **TC** = Tensor Core instruction present in the family. **CUDA-core** = no MMA, FFMA/HFMA2/IDP only. Registers are the maximum over the family's instantiations; `stk` is the per-thread stack frame (local memory) in bytes; `LDL/STL` is the static count of local loads and stores in the SASS (a spill or stack-array indicator, not a traffic measurement).

| Component | Compiled kernels (family) | Instruction path | reg | stk | LDL/STL | Notes |
|---|---|---|---:|---:|---|---|
| **Native NVFP4 routed experts, decode** | `dm_vram_kernel` (35), `dm_vram_tma_kernel` (35), `dm_gu_kernel` (26), `dm_peer_kernel` (4), `pk_moe_kernel` (10), `native_gu*_kernel`, `native_down*_kernel` | **CUDA-core.** Weights are expanded in registers (PRMT and LOP3 table lookups, 4 to 8 per 32-bit word) and multiplied against `block_q8_1` activations with `IDP.4A` (int8 dot product); scales applied in FP32/FP16. No MMA, no E2M1 conversion | 80 to 255 | 8 to 720 | see below | **The decode expert path does not use native FP4 Tensor Cores.** `dm_vram_tma_kernel` adds TMA staging (`UTMALDG`) for the VRAM tier |
| Native NVFP4, prefill | `prefill::fp4::gemm_kernel` (6), `gemm_kernel_256` (2), `batch_gemm_kernel` (2), `quantize_kernel` (15), `quantize_bf16/f16_kernel` | **Native TC:** `OMMA.SF.16864.F32.E2M1.E2M1.UE4M3.4X` (block-scaled FP4 x FP4, UE4M3 scales). Activations are quantized to E2M1 by `F2FP.SATFINITE.E2M1` | 161 to 255 | 0 to 16 | `gemm_kernel_256`: 2/2 | Only these 10 functions carry OMMA. They need the `sm_120a` cubin. `prefill::fused::native_kernel` (18) is the int8-IMMA alternative for expert prefill |
| **Q6_K dense projections** | `dense_tc_kernel` / `_one` / `_pair` / `_tile` (types 11 to 14, 21, 23, 42, 8), `qproj_half_kernel<14>`, `mkmid::k_mid<..14..>` (30), `native_q6_k_mmvq_kernel` (2), `native_q6_k_staged_kernel` (49) | **TC (int8):** `IMMA.16816.S8.S8` / `IMMA.16832.S8.S8` after in-kernel expansion of the 6-bit weights to int8 (LOP3 27,593 and PRMT 5,714 in `k_mid`). The GEMV forms (`native_q6_k_mmvq`, `_staged`) are `IDP.4A` CUDA-core | `k_mid` 128; `_staged` 255 | `_staged` 232; `k_mid` 16 | `_staged`: 148 / 127 | `native_q6_k_staged_kernel<8,7>`: 255 registers and a 232-byte frame. Type id 14 is GGML Q6_K |
| **Q8_0 output head** | `q80p_rows_kernel` (8), `q80p_screen_kernel` (8), `native_small_q80*_kernel` (11), `native_q80_mma_kernel` / `_seg` (2), `native_q8p_chain*` (6), `q80_proxy_final_kernel`, `q80p_*` | `q80p_*` (a proxy screen followed by an exact rescore): **CUDA-core `IDP.4A`** (rows 1,440; screen 1,312). `native_q80_mma_kernel` and `native_q8p_chain_kernel`: **TC `IMMA.16832.S8.S8`** (28 and 44) | 128 | 8 | `screen`: 1 / 1 | Which of the IDP and IMMA forms the head uses at M=1 versus M>1 is decided by the engine's launch code (not read here): **unverified** |
| **Q2_0 MTP experts** | `native_q2_0_mmvq_kernel<bool>` (2) | **CUDA-core `IDP.4A`** (56) with PRMT unpacking (112). No Tensor Core variant exists for Q2_0 | 55 | 0 | 0 / 0 | The name appears only in this one family. That the drafter's experts launch it, rather than a templated `native_gu/down` form, is **unverified** |
| **Gated DeltaNet** | prefill: `gdn_chunk_kernel` (4), `gdn_prepare_kernel` (4); decode: `gdn_step_*`, `gdn_conv*`, `gdn_commit_*` (about 20), `fused_gdn` | prefill **TC**: `HMMA.16816.F32.BF16` (192) and `HMMA.1688.F32.TF32` (160) with `F2FP` packing and `LDGSTS`. Decode and state commit: **CUDA-core FFMA** (the state update is sequential) | `chunk` 128; `commit_pipe` 248 | 0 | 0 / 0 | No spills anywhere in the GDN family. `gdn_commit_layers_pipe_kernel` runs at 248 registers |
| **Qwen Sparse Attention** | prefill `q4_flash::prompt_attn_kernel` (4), `prompt_attn_warp_kernel` (2), `draft_attn_chunk` (1); decode `attn_chunk_kernel` (6), `attn_chunk_v2` (6), `attn_merge*`, `kv_post*` | prefill and draft **TC:** `HMMA.16816.F32` (FP16 inputs). Decode over the cache: **CUDA-core** (`attn_chunk_*`, FFMA 1,281 and 2,160) | `prompt_attn_warp` 254; `attn_chunk_v2` 162 | `prompt_attn` 16; `v2` 32; `kv_post_seg` 264 | `prompt_attn` 128 / 1; `kv_post_seg` 36 / 44 | `kv_post_seg_kernel` has a 264-byte frame |
| **Indexer scoring** | `block_scores_*` (8 forms), `qsa_index_kernel`, `tp_score1/tp_rescore_kernel`, `proxy_score_kernel`, `block_topk_*` (5 forms), `topk_kernel`, `indexer_key_append_kernel` | `block_scores_tc_kernel`, `tp_*`: **TC `HMMA.1688.F32.TF32`**. The other `block_scores` forms and `qsa_index_kernel`: CUDA-core FFMA/HFMA2 (FP32 and FP16). `proxy_score_kernel`: `IDP.4A` (504). Top-k: integer/half CUDA-core | `block_scores_rg` 126; `tp_score1` 116 | `block_topk_reg` 104 | `block_topk_reg`: 77 / 52 | Indexer keys are FP32 in the engine's cache (KV model, finding 1). FP8 storage and CUB batched top-k are not present in this binary |
| **Hyper-connections** | `hc_fused_kernel` (16), `hc8_up/down/norm/quant_kernel`, `hc8_dequant_bf16_kernel` | `hc_fused_kernel`: **TC `HMMA.16816.F32`** (640), TMA (96), F2FP 1,344, PRMT 4,502 (int8 to BF16 expansion of the hc8 weights). `hc8_up/down`: CUDA-core FFMA fallback | `hc_fused` 248 | 0 | 0 / 0 | No spills, near the register ceiling |
| **NVFP4 attention (KV cache, `--kv nvfp4`)** | writers `kv_append_q4_*_kernel`, `kv_post*`, `fwht256_kernel`; readers `attn_chunk_*`, `kv_gather_q4_kernel` | There is **no FP4 Tensor Core path in attention**. K/V rows are written with scalar `F2FP`/`PRMT` packing and read back by software dequantization into FP16/FP32 for FFMA or FP16 HMMA. No `OMMA` and no E2M1 PTX conversion in any attention family | 22 to 60 | 0 to 264 | `kv_post_seg`: 36 / 44 | FL-04 measures the allocation; the 144-byte row (two 16-value groups in an 18-byte slot) is from `docs/KV_ALLOCATION_MODEL.md` |

## 3. Registers, spills, local memory

- 501 of 3,752 functions have a stack frame (`STACK > 0`), all of them with `LDL` or `STL`; none use `LOCAL` as a separate segment. 33,569 static local load/store instructions in total, 2,554 of them in 137 `mul_mat_q` instantiations (ggml MMQ, not on a measured Qwen4 path).
- 250 functions use exactly 255 registers and 475 use 240 or more.
- Largest spills outside MMQ: `dm_peer_kernel` (4 forms, **64 registers, 432 to 720 bytes of stack, 3,988 to 5,967 local instructions each**), `rec_tree32_kernel<20>` (255 regs, 464 B), `rec_kernel`/`rec_seg_kernel` (about 200 regs, 240 B), `route_prior` (343), `native_q6_k_staged_kernel<8,7>` (255 regs, 232 B), `block_topk_reg_kernel` (104 B), `sampler_*` (576 B frames, 12 / 17), `kv_post_seg_kernel` (264 B), `dm_gu_kernel` (up to 384 B at 255 regs).
- `dm_peer_kernel` is the standout: a 64-register cap (`__launch_bounds__`) forces a 720-byte frame. This is a **hypothesis for a launch-bound change**, not a finding about time: whether this kernel runs for FL-01's configuration (peer expert sharing) is unknown, and local traffic hits L1 first.
- `LDL/STL` counts are static. They say nothing about how often an instruction executes or whether it reaches DRAM. `ncu` (section 8) gives `l1tex__t_bytes` for local memory per kernel.

## 4. Where the Tensor Cores are and are not used

| Format | Prefill (batched) | Decode (M = 1 to 8) |
|---|---|---|
| NVFP4 experts | native FP4 OMMA (`sm_120a`) or int8 IMMA (`fused::native_kernel`) | CUDA-core int8 dp4a |
| Q6_K, Q8_0 dense | int8 IMMA | int8 IMMA (`dense_tc_one`, `k_mid`) or dp4a GEMV |
| Q2_0 | dp4a only | dp4a only |
| BF16/F16 dense (GDN, hc) | HMMA BF16/FP16 | CUDA-core or small HMMA |
| NVFP4 KV | software dequant | software dequant |

## 5. Obvious SM120-specific opportunities (unmeasured; ranked by what the static evidence supports)

1. **Decode experts use dp4a, not FP4 MMA.** The prefill path proves the toolchain emits `OMMA.SF.16864 ... E2M1.E2M1.UE4M3`; the decode path (`dm_*`) does not. At 10.6% of single-token bytes (OPTIMIZATION_BACKLOG) the expert kernels are a small share at B=1 and a larger one at B>=4, so the value depends on MTP window width. Needs a decode profile first.
2. **`dm_peer_kernel` spill.** 64 registers with a 720-byte frame. A relaxed launch bound or `-maxrregcount` for this one kernel is a one-line experiment, if the kernel runs.
3. **`native_q6_k_staged_kernel` at 255 registers with a frame.** Same class of change.
4. **`hc_fused_kernel` and `gdn_commit_layers_pipe_kernel` at 248 registers** leave no headroom; occupancy is whatever the launch grid gives.
5. **No FP8 Tensor Core use.** There is no QMMA. FP8 is used only as a storage format converted by `F2FP.F16.E4M3.UNPACK_B`. Backlog items for MXFP8 dense projections would add a new instruction class here, not replace an existing one.
6. **Indexer.** Keys are FP32. `block_scores_tc_kernel` shows a TF32 Tensor Core form exists; the FP8-storage and batched-top-k work in the CUDA 13.5 workstream has no counterpart in this binary.
7. **The `sm_120a` cubin is separate** (one of 94). If a toolchain or flag change drops the `120a` target for a translation unit, the OMMA kernels disappear silently. A build-time check that cubin 66 still contains OMMA belongs in the staging verifier.

## 6. Reproduction

```
nix build --impure github:NixOS/nixpkgs/2786a2a7...#cudaPackages_13_3.{cuda_cuobjdump,cuda_nvdisasm}
PATH=<nvdisasm>/bin:$PATH cuobjdump -sass -ptx -res-usage -lelf <engine>/bin/basalt
python3 tools/deploy/sass_audit.py sass.txt res.txt audit.json
```

## 7. Limits of this audit

- Per-instruction counts are static program text, not executed counts.
- Function-to-component assignment is by kernel name and source file (`third_party/basalt/src/models/qwen4exp/kernels/*`, `src/prefill/*`). Templates are folded into families.
- The `sm_120a` cubin carries no PTX, so the OMMA kernels cannot be JIT-recompiled on another architecture. This is correct for an RTX 5090.
- The `window_gemm*` translation units (including `window_gemm_nvfp4.cu`) were compiled but contribute no function to this executable; they are not on any path of `bin/basalt`.

## 8. What would turn compiled into dispatched

FL-01 prints the engine's placement and component lines (log evidence only). The campaign (docs/FL02_04_CAMPAIGN.md) adds `nsys` kernel launch lists and `ncu` metrics per kernel from the run. Dispatch evidence is the set of kernel names launched during decode and prefill, intersected with this audit's families.
