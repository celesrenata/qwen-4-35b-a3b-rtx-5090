# CUDA 13.3 control versus CUDA 13.5: static toolchain audit (WILDFIRE WS-B, OVERDRIVE)

Static only. `cuobjdump -lelf/-lptx/-sass/-res-usage` (13.3.73 and 13.5.37 builds, each with its own `nvdisasm`), `readelf`, `strings`, `nvcc --version` and header reads, run on the
builder (gremlin-1). No CUDA program was run and no GPU was touched. Artefacts are in `results/wildfire/cuda135/`; the tool is `tools/wildfire/sass_compare.py`.

| | CUDA 13.3 control | CUDA 13.5 candidate |
|---|---|---|
| `bin/basalt` SHA-256 | `2a4a5a79920ab250a1896b358d7673bc927714f86364044af5f1db070e2a8c7a` | `86a4db349a6b9a650c88dc98c7e1a240e949fc3688cb8b2ecd44eafdb9b74c75` (verified on gremlin-1 before use) |
| store path | `/nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2` | `/nix/store/5c5m225dhrflyzigmwx4l4if8kmm7m33-basalt-qwen4-0.6.2` |

## Toolchain (results/wildfire/cuda135/toolchain.json)

| component | 13.3 | 13.5 |
|---|---|---|
| nvcc | 13.3.73 (`cuda_13.3.r13.3/compiler.38244171_0`) | 13.5.37 (`cuda_13.5.r13.5/compiler.39125733_0`) |
| cudart | 13.3.29 | 13.5.37 |
| cuBLAS / cuBLASLt | 13.6.3.23 | 13.10.0.20 |
| nvrtc | 13.3.33 | 13.5.37 |
| CCCL, nixpkgs package version | 13.3.3.4.1 | 13.3.5.0.6 |
| **CCCL, header version** (`CCCL_VERSION`, `CUB_VERSION`, `THRUST_VERSION`) | **3.3.4** (3003004, 300304) | **3.5.0** (3005000, 300500) |
| host compiler | gcc 16.2.0 (13.3 binary also carries one `GCC: (GNU) 15.3.0` comment) | gcc 16.2.0 |
| glibc, libstdc++/libgcc | 2.44-57, same store path | same |

The nixpkgs `cuda_cccl` version string is not the library version: the headers say 3.3.4 and 3.5.0, and the binaries agree (cub inline namespace `_V_300304_SM_1200` against `_V_300500_SM_1200`).
Everything else that differs is part of the CUDA 13.5 package set, so the comparison below and the runtime A/B are toolchain comparisons: compiler, cuBLAS, CCCL, cudart and nvrtc change together. The host driver is not touched.

## Embedded code

Both binaries carry 94 cubins (93 `sm_120`, 1 `sm_120a`) and 93 PTX files (`sm_120`). `cuobjdump` prints the architecture as `sm_120` for both; native block-scaled E2M1 `OMMA` assembles only for `sm_120a`, and both binaries hold the same
10 functions with `OMMA.SF.16864.F32.E2M1.E2M1.UE4M3` (576 OMMA instructions in total, all in `prefill::fp4`). No architecture change, no lost native FP4 kernel.

## Function-level result (3752 functions in the control)

Functions are matched by demangled name including template arguments, plus the source file for anonymous-namespace symbols; the per-translation-unit hashes and the CUB inline-namespace version are normalised away
(`results/wildfire/cuda135/sass-compare.md` lists the full tables).

* 3752 of 3752 control functions exist in the 13.5 binary. 2 functions are new in 13.5: `cub::...::DeviceRadixSortInitKernel` instantiations (`<int,int>` and `<int,unsigned>`). Nothing is missing.
* Totals (context only): instructions 8,107,512 to 8,051,576 (-0.7 %), code 129.7 MB to 128.8 MB, LDL 23,442 to 21,100, STL 10,127 to 9,796, LDGSTS 3,970 to 4,040, UTMALDG 126 to 126, HMMA/IMMA/OMMA counts unchanged.
* Per function: 2074 differ in instruction count, 379 use more registers (largest +64), 414 use fewer, 55 gain stack or local memory where the control had none (mostly `mul_mat_q` instances: 16 to 48 bytes of stack; one `prefill::fp4::gemm_kernel_256<true,true>` 0 to 16 bytes with 254 to 255 registers), 7 change MMA/memory instruction mix.
  Functions at the 255-register cap: 250 (13.3) against 251 (13.5).

Spotlight kernels (instances matched / worst register change / spills):

| kernel | matched | registers (max, 13.3 to 13.5) | worst single instance | local or stack in 13.5 | other |
|---|---|---|---|---|---|
| `dm_peer_kernel` | 4 | 64 to 64 | no change | stack 344 to 640, none new | CAS atomics change scope: `ATOMG.E.CAS.STRONG.SYS` (77 to 80 per kernel) becomes `.GPU`; LDL -10 to -20 % |
| `dm_gu_kernel` | 26 | 255 to 255 | +31 (`<40,2,false>` 152 to 183) | no new spills | 17 up, 4 down |
| `dm_vram_kernel` | 35 | 80 to 80 | +10 | none | 14 up, 4 down |
| `dm_vram_tma_kernel` (TMA variant) | 35 | 92 to 123 | +41 (`<13,8>` 82 to 123) | stack 8 | 14 up, 19 down |
| `native_q6_k_staged_kernel` | 49 | 255 to 255 | +23 (`<4,5>` 128 to 151) | 1 new spill instance | 10 up, 26 down |
| `gdn_commit_layers_pipe_kernel` | 2 | 248 to 248 | +2 | none | |
| `hc_fused_kernel` | 16 | 248 to 246 | +18 (`<1,false>` 177 to 195) | none | 11 up, 2 down; HMMA 640 and UTMALDG 96 unchanged |
| `block_topk_reg_kernel` | 1 | 64 to 64 | no change | stack 104 | LDL 77 to 72, STL 52 to 49 |
| `kv_post_seg_kernel` | 8 | 60 to 60 | no change | stack 264 | 8 differ in instruction count only |
| `prefill::fp4` (33 functions) | 33 | 255 to 255 | +8 (`quantize_bf16_kernel<512>` 38 to 46) | `gemm_kernel_256<true,true>` 0 to 16 bytes stack | OMMA 576 and LDGSTS 560 unchanged |

Reading: 13.5 does not remove or downgrade any kernel, native FP4 included, and no spotlight kernel acquires local-memory spills. Register pressure moves in both directions; the hot decode MoE kernels that grow
(`dm_vram_tma_kernel` up to 123 registers, `dm_gu_kernel` up to 183) may lose occupancy, but register count alone does not say whether they get slower, and nothing here was timed. The one semantic change worth a look before a GPU window is the `dm_peer_kernel`
CAS memory scope (`.SYS` to `.GPU`): it is the peer-GPU path (peer GPU share is 0 % in FIRST LIGHT), so a single-GPU run should not exercise it, and the source needs to be read to confirm that narrowing the scope is intended by the compiler and safe.
A static comparison cannot rank 13.5 over 13.3. The runtime A/B below is the test.

## Runtime A/B (prepared, not run): `recipes/foxfire/wildfire/wf-06-cuda133-vs-135.yaml`

Generator `tools/wildfire/gen_wf06_spec.py` (conventions of `gen_specs.py`, as `wf-07`). A = 13.3 control (`FOXFIRE_ENGINE_BIN`), B = 13.5 (`FOXFIRE_ENGINE_BIN_135`).

* Same R0-Basalt pack (`6dd4272a`, `${FOXFIRE_PACK}`), same prompt ids (`results/firstlight/ids/greedy_short.txt`), expert profile and flags as FL-01 `greedy_run_1` (`--spec 2 --prefill 256 --greedy --kv fp16 --max-new 64`, verified equal by `tests/wildfire/test_wf06_spec.py`). The only difference between arms is the engine binary.
* ABBA order (`A1, B1, B2, A2`), each a fresh process through `fl_step.py` with a frozen hermetic environment, 300 s per step, plus a `--version` step per arm; the plan fits one maintenance window (about 21 minutes of step timeouts).
* After the run, `tools/wildfire/ab_compare.py RUN_DIR` checks that the generated ids of all four runs are identical (exit 1 and the first divergent position otherwise), and reports decode tok/s and time to first token per run, the ABBA arm means and their ratio. Identical ids are the correctness gate; throughput is never a pass criterion.
* The prompt is the FL-01 one: 55 tokens decode in about 213 ms, short enough that run-to-run noise is a few percent. A difference below that is not a finding; the ABBA means and the four individual values are both reported.
* Confound statement: the arms differ in nvcc, cuBLAS, CCCL, cudart and nvrtc together (table above). Report the result as a toolchain A/B. Attributing a delta to the compiler alone would need a separate build with 13.5 nvcc and 13.3 libraries, which this spec does not contain.

Prerequisites before the plan can be frozen (none done here, no authorization recorded):
1. Stage the 13.5 closure (`/nix/store/5c5m225dhrflyzigmwx4l4if8kmm7m33-basalt-qwen4-0.6.2` and its runtime closure, listed by `nix-store -qR`) with the existing closure tooling (`tools/deploy/foxfire_stage.py`) into its own root; do not change the production host's store configuration.
2. Provide `FOXFIRE_ENGINE_BIN_135`, `FOXFIRE_ENGINE_ROOT_135` and `FOXFIRE_CLOSURE_MANIFEST_135`; the manifest must show `bin` SHA-256 `86a4db34...`.
3. Freeze with `executor.freeze`, then obtain a scoped authorization keyed by the new plan hash. The control plan hashes (FIRST LIGHT `f2e486d8`) are untouched.

## Reproduce

`tools/wildfire/sass_compare.py audit SASS RES OUT.json.gz` (per engine, from `cuobjdump -sass` with `nvdisasm` on PATH and `-res-usage`), then `tools/wildfire/sass_compare.py compare CONTROL.gz CANDIDATE.gz --control-lelf ... --out-json ... --out-md ...`.
The audits used here are `results/wildfire/cuda135/sass-audit-cuda133-with-size.json.gz` (reproduces `results/firstlight/sm120/sass-audit.json.gz` field for field, plus code size) and `sass-audit-cuda135.json.gz`.
