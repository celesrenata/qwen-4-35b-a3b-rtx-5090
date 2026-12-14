# PHOENIX FEAT-003: CUDA 13.5 static SM120 audit of the UP07-R0D candidate

Extends `docs/CUDA135_STATIC_AUDIT.md` (which covers the 0.6.2-era `basalt-upstream-cuda135` against its 13.3 control) to the two engines FEAT-001 built from the selected baseline `jesdga95/basalt` `a8c99e072946458da9744423202cb2d3795cefa9` plus `patches/basalt/series.up07-r0d` (0004, 0020 to 0023). Static only: `cuobjdump -lelf`, `-lptx`, `-res-usage`, `-sass`, `strings`, header reads and `nix-store -qR`, run on the builder gremlin-1. No CUDA program was run, no engine binary was started, no GPU workload was run. One `nvidia-smi -L` device listing was issued on the builder to see what it has (an RTX 4070 Ti SUPER, not our card); nothing else touched a GPU.

Tags: **[V]** read directly from a file or command output in this step; **[C]** calculated from [V] values; **[H]** hypothesis; **[U]** unknown. No performance is claimed anywhere in this file.

Artefacts: `results/phoenix/cuda135-up07/` (`toolchain.json`, `compare.md`, `compare.json.gz`, the two `audit-*.json.gz`, `lelf-*`, `lptx-*`, `binsha.txt`, `README.md` with the SHA-256 of the raw SASS and resource text, which stay on gremlin-1 in `~/ph-feat3/out`).

## 1. The two engines [V]

| | UP07 + CUDA 13.3 | UP07 + CUDA 13.5 |
|---|---|---|
| flake output | `basalt-up07-r0d` | `basalt-up07-r0d-cuda135` |
| store path | `/nix/store/fhkrmwkxf1kj0zshy147xvfixynvvmg5-basalt-qwen4-up07-r0d-0.7.0` | `/nix/store/srg316fy5xkj8ydvpnqjmya4hhjmi14y-basalt-qwen4-up07-r0d-cuda135-0.7.0` |
| derivation | `lbvaxwpghgd212hlfw8pmas4viiy2a4p` | `zq6361fp8rb5jgpi16pf6zk39qgy12pd` |
| `bin/basalt` SHA-256 (recomputed on gremlin-1 in this step; equals FEAT-001's value) | `286945e044724e9868a537b9a112d70055af922d057ca54212086d36ce799236` | `845175a0dc4127565301f1865fac479dd0a4c9f099f33738ef7e3b7a851b392b` |
| `bin/basalt` size | 264,292,488 B | 261,244,224 B |
| build exit status (FEAT-001) | 0 | 0 |
| cpu-tests companion (FEAT-001, 13.3 only) | `/nix/store/s8rsp8md5dps99fzbsbgw9snxbgsbb7f-basalt-qwen4-up07-r0d-cpu-tests-0.7.0`, 117/117 ctest plus the `pdl_order` audit | not built (`basalt-up07-r0d-cuda135` has no `-cpu-tests` variant) |

The 13.5 engine has no host-test run. Its only correctness evidence is that it compiled and linked; the CPU test suite ran on the 13.3 toolchain [V].

## 2. Toolchain fields (`results/phoenix/cuda135-up07/toolchain.json`) [V]

| component | 13.3 control | 13.5 candidate |
|---|---|---|
| nvcc | `Cuda compilation tools, release 13.3, V13.3.73`, build `cuda_13.3.r13.3/compiler.38244171_0`, built `Tue_Jun_09_02:43:40_PM_PDT_2026` | `release 13.5, V13.5.37`, build `cuda_13.5.r13.5/compiler.39125733_0`, built `Mon_Oct_12_19:25:48_PDT_2026` |
| nvcc ident strings in the binary | 114 occurrences, all 13.3.73 | 114 occurrences, all 13.5.37 |
| cudart | 13.3.29 `/nix/store/pd0hdhxvi43zzkla60cbxjc3a0jknrvg-cuda13.3-cuda_cudart-13.3.29` | 13.5.37 `/nix/store/y2dc9n2agwb0qgd800h0z21j3sj8hhb1-cuda13.5-cuda_cudart-13.5.37` |
| cuBLAS | 13.6.3.23 `/nix/store/il8blp8gq1g12i6pfsbfwyv9c1p5kk12-cuda13.3-libcublas-13.6.3.23-lib` | 13.10.0.20 `/nix/store/qjq68fhjdpgvzxncawdqnnqlb5bp4gs4-cuda13.5-libcublas-13.10.0.20-lib` |
| nvrtc | 13.3.33 `/nix/store/93xp7zwsg356cpqpvn5xhs28p9s3n6k2-cuda13.3-cuda_nvrtc-13.3.33-lib` | 13.5.37 `/nix/store/gvy1pwdiic80gpqsgpz6lfb3710wsnil-cuda13.5-cuda_nvrtc-13.5.37-lib` |
| CCCL nixpkgs package | 13.3.3.4.1 `/nix/store/k726y8wp1sgsf2mkvjkwm5f00w80va49-cuda13.3-cccl-13.3.3.4.1` | 13.3.5.0.6 `/nix/store/q07fipdw36ibp0ykghf5ydjrd1dkbz5k-cuda13.5-cccl-13.3.5.0.6` |
| CCCL header `CCCL_VERSION` | 3003004 (3.3.4) | 3005000 (3.5.0) |
| CUB inline namespace in the binary | `_V_300304_SM_1200`, 164 string matches | `_V_300500_SM_1200`, 176 string matches |
| host compiler | gcc 16.2.0; the binary also carries one `GCC: (GNU) 15.3.0` comment string | gcc 16.2.0 only |
| glibc, libstdc++/libgcc | glibc 2.44-57, `/nix/store/myhwfdgqm39yms5clinafii9i1nmq43h-gcc-16.2.0-lib` | identical |
| cuobjdump / nvdisasm used here | 13.3.73 (`/nix/store/rg74r48q...-cuda13.3-cuda_cuobjdump-13.3.73`, `/nix/store/mny1i7qx...-cuda13.3-cuda_nvdisasm-13.3.73`) | 13.5.37 (`/nix/store/457qc5m0...-cuda13.5-cuda_cuobjdump-13.5.37`, `/nix/store/qa8kn9wv...-cuda13.5-cuda_nvdisasm-13.5.37`) |

The component store paths are the ones in the `nix-store -qR` closures of the two engines and are the same paths recorded for the 0.6.2-era builds in `results/wildfire/cuda135/toolchain.json`. The two engines therefore differ in nvcc, cudart, cuBLAS, nvrtc and CCCL together, so every difference below is a toolchain difference, not a compiler-only difference. The driver is not part of either closure. `libcublas` is linked by RUNPATH; the earlier audit noted that a newer 13.10.1.6 output also exists in the builder store but the engine links 13.10.0.20 [V for the 0.6.2 build; the closure of this build lists 13.10.0.20].

## 3. Embedded code: sm_120 against sm_120a, and OMMA retention [V]

| | 13.3 | 13.5 |
|---|---|---|
| cubins (`cuobjdump -lelf`) | 116: 106 `sm_120`, 10 `sm_120a` | 116: 106 `sm_120`, 10 `sm_120a` |
| PTX files (`-lptx`) | 106, all `sm_120` | 106, all `sm_120` |
| `OMMA.SF.16864.F32.E2M1.E2M1.UE4M3.4X` instructions in the whole SASS dump | 704 | 704 |
| of those, inside `sm_120a` cubins | 704 | 704 |
| of those, inside `sm_120` cubins | 0 | 0 |
| functions with native E2M1 OMMA (`sass_compare.py`) | 12 | 12 |
| functions listed under `sm_120a` | 193 | 193 |
| HMMA / IMMA / QMMA totals | 7,900 / 106,306 / 1,392 | 7,900 / 106,306 / 1,392 |

Reading [C]: the native block-scaled FP4 tensor-core instruction exists only in the ten `sm_120a` cubins, in both toolchains, with identical counts. Compiling with CUDA 13.5 neither drops the `sm_120a` target nor reduces the OMMA count (704 against 704), and no `sm_120` cubin gained it. The earlier 0.6.2 audit had 576 OMMA in 10 functions; the baseline has 704 in 12 (two more functions and 128 more instructions, all in `prefill::fp4`: 37 matched functions now against 33 then). The count change comes from the engine source, not from the toolchain [C]. The `pdl_order` audit of FEAT-001 (335 PDL functions) ran on the 13.3 build only [V]. The later 13.5 cpu-tests build reported 331; the four-function difference is explained in `PDL_AUDIT_DISCREPANCY.md` (B3), and CUDA 13.5 qualification must account for it.

Which cubin the driver loads on an RTX 5090 (an `sm_120` cubin or the `sm_120a` one) was not observed. The static facts are that both exist and that the FP4 instruction is only in the `a` cubins [U for runtime selection].

## 4. Function-level comparison (`tools/wildfire/sass_compare.py compare`) [V, counts]

| | 13.3 | 13.5 | delta |
|---|---|---|---|
| functions | 4,421 | 4,423 | +2 (both `cub::...DeviceRadixSortInitKernel` instantiations; none missing) |
| instructions | 9,784,728 | 9,745,312 | -0.40% |
| code size | 156,555,648 B | 155,924,992 B | -0.40% |
| LDL / STL | 22,992 / 10,249 | 20,756 / 10,072 | -9.7% / -1.7% |
| LDGSTS | 6,714 | 7,029 | +4.7% |
| UTMALDG | 937 | 937 | 0 |
| functions with stack or local | 559 | 572 | +13 |
| functions at the 255-register cap | 276 | 270 | -6 |

Over the 4,421 matched functions: 2,441 differ in instruction count and size, 533 use more registers (largest +100), 483 use fewer, 71 gain stack or local memory where the control had none, 18 change MMA instruction mix, 13 change async-copy counts, 427 change local-memory instruction counts.

Key kernels (matched instances; registers are the maximum over instances, 13.3 to 13.5) [V]:

| kernel | matched | registers max | worst single instance | stack in 13.5 | other |
|---|---:|---|---|---|---|
| `dm_peer_kernel` | 4 | 64 to 64 | 0 | up to 640 B | CAS scope change, section 5 |
| `dm_gu_kernel` | 26 | 255 to 255 | +31 | up to 528 B | 17 up, 4 down; 5 changed stack or local |
| `dm_vram_kernel` | 35 | 80 to 80 | +10 | up to 40 B | 21 up |
| `dm_vram_tma_kernel` | 35 | 92 to 123 | +41 | 8 B | 14 up, 19 down |
| `native_q6_k_staged_kernel` | 49 | 255 to 255 | +23 | up to 144 B | 1 new spill instance |
| `gdn_commit_layers_pipe_kernel` | 2 | 248 to 248 | +2 | 0 | |
| `hc_fused_kernel` | 32 | 255 to 255 | +29 | up to 16 B | 20 up, 4 down; 1 new spill instance; HMMA 1,152, IMMA 288, UTMALDG 192 unchanged |
| `block_topk_reg_kernel` | 1 | 64 to 64 | 0 | 104 B | |
| `kv_post_seg_kernel` | 8 | 64 to 64 | 0 | up to 296 B | 4 down |
| `prefill::fp4` | 37 | 255 to 255 | +8 | up to 16 B | OMMA 704 and LDGSTS 628 unchanged; 1 new spill instance (`gemm_kernel_256<true,true>`, 0 to 16 B stack) |

Two kernels not in the 0.6.2-era spotlight list change a lot and are in the baseline's new code:
- `q80p_rows_kernel<NB, NC>` (`kernels/q80_vhead.cu`, the Q8_0 bit-plane head): registers 70 to 170, 64 to 163, 66 to 156, 82 to 168, 86 to 172 and similar across ten instances (+62 to +100). No spill is reported for these. The source chooses its launch shape with `cudaOccupancyMaxActiveBlocksPerMultiprocessor` at run time (`q80_vhead.cu:727`), so the register jump can change which template instance is selected [H]. Whether R0 or R0D reaches this kernel is [U]: R0's head is stored in the GGUF form, and FEAT-001 found no `head_i8` section.
- `native_down_sub8_kernel<N, ...>`: 64 to 128, 127 and 120 registers (+56 to +64) in five instances, with 8 to 24 B of stack that the control did not have. This is the all-resident expert down projection of the old form path, so it is on the path R0 uses [H, from the function name and `q_kernels.cu` call sites; not traced to a dispatch].

New stack where the control had none, largest instances: `prefill::i8::gemm_kernel<Cfg<128,256,2,4,2>>` 72 B (168 registers, unchanged), and `mul_mat_q` template instances of 24 to 48 B at 254 to 255 registers. The full list is in `results/phoenix/cuda135-up07/compare.md` (20 shown) and `compare.json.gz` (all 71).

What this means [C, H]: no kernel is removed, none loses the native FP4 target, the code is 0.4% smaller, and local-memory load/store counts fall. Register pressure moves both ways and rises sharply in two kernel families. Register counts do not rank speed. Nothing was timed, so the audit says only that the 13.5 build needs a measured A/B before anyone claims it faster or slower.

## 5. `dm_peer_kernel` CAS scope [V SASS, V source, H consequence]

Count of atomic instructions inside the four `dm_peer_kernel` instances in the full SASS dump:

| instruction | 13.3 | 13.5 |
|---|---:|---:|
| `ATOMG.E.CAS.STRONG.SYS` | 314 | 0 |
| `ATOMG.E.CAS.STRONG.GPU` | 0 | 314 |
| `ATOMG.E.ADD.STRONG.GPU` | 170 | 170 |
| `ATOMG.E.MAX.STRONG.GPU` | 8 | 8 |
| `ATOM.E.ADD / MAX .STRONG.GPU` | 4 / 4 | 4 / 4 |

Every CAS in the peer kernel changes from system scope to GPU scope. The 0.6.2-era audit saw the same change (77 to 80 per kernel).

Source (`src/models/qwen4exp/kernels/dec_moe.cuh` `dm_abort`, included by `dec_moe_peer.cuh`, baseline `a8c99e07`): `if (atomicCAS(w.abort, 0u, 1u) != 0u) return;` followed by `__threadfence_system()` and volatile stores to `done_m` and `mdone_m`. The plain `atomicCAS` has device scope in CUDA's semantics; the system-scope form is the separate `atomicCAS_system`. The source does not ask for system scope, so the 13.5 output (`.GPU`) matches what was written, and 13.3 emitted a stronger scope than the source asked for [C; the reason 13.3 chose `.SYS` is [U]]. The abort word is also released by the host ("3 released by the host" in the comment) and is polled through a volatile load, which suggests it lives in host-visible memory; the allocation site was not read [U]. If it does, a device-scope RMW is not guaranteed atomic against a concurrent host store, and the system scope would have mattered on that word [H].

Consequence: this kernel is the peer-GPU window (peer share was 0% in FIRST LIGHT) and its abort path only fires on a wait timeout. A single-GPU RTX 5090 run does not enter it. Before a multi-GPU use, read where the abort word is allocated, and run a forced-abort test on both builds. For the planned single-card qualification this is not a gate.

## 6. Upstream notes, CUDA 13.5, CCCL, FlashInfer

- **CCCL 3.5.0** (`NVIDIA/cccl` tag `v3.5.0`, tag object `fdd478c37a86771755cdbb34e67085f9871a1de7`, release published 2026-10-07T16:11:10Z, fetched with `gh api repos/NVIDIA/cccl/releases/tags/v3.5.0` in this step [V]). The release text lists public CUB tuning APIs, reproducible floating-point scans, batched Top-K selection and reductions that accept problem sizes stored on the GPU. Basalt does not use these features by name in the files read here [U for a full grep]; the CUB effect visible in the binaries is the inline-namespace rename and the two `DeviceRadixSortInitKernel` instantiations that exist only in the 13.5 build. A nixpkgs string `13.3.5.0.6` carries CCCL 3.5.0 headers (section 2).
- **CCCL issue #12918** (closed, updated 2026-12-03T14:39:06Z): "Deterministic DeviceBatchedTopK triggers forced-baseline static_assert on SM120 / compute_90" [V title, search result; contents not read]. It concerns a CCCL 3.5 API. Basalt's top-k kernels are its own (`block_topk_reg_kernel`), so no dependency is shown [H].
- **FlashInfer** (`UPSTREAM_DISCOVERY.md` section 3): issue #10391 (open) asks for a deterministic, graph-safe `top_k_ragged_transform` on SM120/SM121; QSA tracking issue #6803 targets SM80 to SM90. No FlashInfer kernel replaces a Basalt kernel on our path. Nothing in the 13.5 audit depends on FlashInfer.
- **Basalt upstream and CUDA 13.5**: the PR #1445 author tested on CUDA 13.5 (RTX 5070 Ti Laptop, Windows; `NVFP4_BATCHING_PR_COMPARISON.md`) and the #1494 author on CUDA 13.2 (RTX PRO 4500). Neither compared 13.3 and 13.5. We have no upstream statement that 13.5 is faster or slower for Basalt [V by absence in the sources read for those documents].
- **Known earlier A/B**: `docs/CUDA135_UP_AND_PREFILL_QUALITY.md` and the prior campaign results (for example the prefill 14,598 tok/s row, UP135, which the mission lists as a historical optimized figure) used CUDA 13.5 on the 0.6.2-era engine; that evidence does not describe the UP07 engine.

## 7. What remains before 13.5 can be adopted

1. [U] A 13.5 `-cpu-tests` output for UP07 (`basalt-up07-r0d-cuda135-cpu-tests`) so ctest and `pdl_order` run on the 13.5 toolchain. This is a CPU-only builder job and needs a flake output addition (FEAT-001 added only the three outputs listed in section 1).
2. [U] A runtime A/B on the RTX 5090 (an authorised window): `recipes/foxfire/wildfire/wf-06-cuda133-vs-135.yaml`-style ABBA, identical token ids as the gate, throughput never a pass criterion. See `PHOENIX_QUALIFICATION_PLAN.md`, stage 1.
3. [U] Whether `q80p_rows_kernel` and `native_down_sub8_kernel` (largest register growth) are reached by R0/R0D decode and how their occupancy changes.
4. [H] The CAS scope reading in section 5 is only a source and SASS observation.

Sibling documents: `UPSTREAM_DISCOVERY.md`, `LOCAL_PATCH_COMPATIBILITY.md` (build record), `CANDIDATE_DEPENDENCY_GRAPH.md`, `PHOENIX_QUALIFICATION_PLAN.md`; earlier audit `../CUDA135_STATIC_AUDIT.md`.
