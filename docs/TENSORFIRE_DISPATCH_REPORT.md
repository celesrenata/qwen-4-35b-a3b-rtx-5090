# TENSORFIRE: why FIRST LIGHT prefill ran INT8 MMQ, and what the native FP4 path needs

Source: Basalt `53aa09a6` (`third_party/basalt`, read only), paths below are relative to it. Evidence is source reading plus the committed FIRST LIGHT SASS audit (`results/firstlight/sm120/sass-audit.json.gz`). No GPU was used.

## Result

1. **The native NVFP4 prompt-expert path exists, is linked, and is on by default.** `prefill::fp4` (`src/prefill/moe_fp4.cu`, E2M1 weights and E2M1 activations, `mma.sync.kind::mxf4nvf4.block_scale.scale_vec::4X.m16n8k64 ... e2m1.e2m1.f32.ue4m3`, line 56) is called from `src/models/qwen4exp/prefill/expert_fp4.cpp`. The audit shows 10 functions with `OMMA.SF.16864.F32.E2M1.E2M1.UE4M3.4X` in the 13.3 control binary.
2. **FIRST LIGHT never reached it because of the chunk size, not because of a missing registration.** The selector is a single predicate (`prefill/experts.hpp:100-101`): `fp4_l = use_mmq && lay.native && gu_type == NVFP4 && d_type == NVFP4 && fmt.tail != 0 && T >= FP4_MIN_TOKENS`, with `FP4_MIN_TOKENS = 1024` (`prefill/layout.hpp:62`) and `T` the number of tokens in the prompt chunk. Every FIRST LIGHT engine step passed `--prefill 256` (`tools/firstlight/gen_specs.py` COMMON; `flags.cpp:44-55` sets `prefill_chunk = 256`), and the prompts held at most a few hundred tokens, so `T <= 256 < 1024`. `Experts::compute` (`prefill/experts.cpp:45-46`) therefore falls through to `compute_mmq`.
3. **The log line is a label, not the decision.** `experts NVFP4/NVFP4, layers 0-39: ... prefill MMQ` (`load/qfn_run.cpp:301-307`) prints `MMQ` whenever `mmq::fits()` holds for the pack's three types. It says that MMQ is the capable fallback; it does not report which path a given chunk takes. The only per-chunk evidence is `prompt experts on the fused flat NVFP4 kernels (GPU-grouped)` (`prefill/expert_fp4.cpp:17`), which FIRST LIGHT never printed.
4. **With the engine defaults a long prompt already takes FP4.** Without `--prefill` the engine uses `auto` up to 65536 (`cli/options.cpp:38-42`), so any prompt of 1025 tokens or more has a first chunk of at least 1024 and runs on `prefill::fp4`. No code change is needed to measure this: `--prefill 1024` or larger on the control engine does it.
5. **`window_gemm_nvfp4.cu` is not part of this question.** See below.

## Predicate chain (expert representation NVFP4/NVFP4)

| Step | Where | What decides |
|------|-------|--------------|
| Expert representation | `load/qfn_run.cpp:296-307`, `include/basalt/kernels/cpu/expert_layout.hpp` (`fmt[l].gu_type/d_type/up_type/tail`) | pack layout v6 or later: NVFP4 blobs end in a 16-byte `{s_gate, s_up, s_down, 0}` scale tail (`native_expert.hpp:42`, `kExpertLayoutVersion = 7`). `tail != 0` for this pack is assumed from the layout version and the engine's start line; it is confirmed only by the runtime FP4 log line |
| MMQ eligibility | `prefill/layout.cpp:110-139` `mmq_plan()` | `mmq::built()` and `mmq::fits(gt, 2*FF)`, `fits(ut, FF)`, `fits(dt, N)`. NVFP4 fits, so `layer[l] = 1` and `use_mmq` is true (`experts.hpp:95`) |
| Prefill, FP4 selection | `prefill/experts.hpp:100-101` | `fp4_l` as above; **`T >= 1024` is the only runtime term** |
| FP4 flat fused variant | `prefill/experts.hpp:105-106`, `layout.cpp:189-191` | `fp4_l && stream_all && !fused_l && !ppc && fp4_fused_layout(T, src)`; needs `T >= max(stream_all_min(), 1024)`, with `kStreamAllMinDefault = 6144` (`prefill/prefill.hpp:91`) and a streaming source, so the host-sync-free path starts at 6144 tokens, the grouped path (`fp4_flush`) from 1024 |
| Scratch layout | `layout.cpp:173-218` `fp4_every_layer()`, `group_rows_cap()`, MoE buffer sizing | all 40 layers NVFP4 with a tail: chunks of 1024 or more keep only FP4 planes, and MMQ's int8 planes shrink to `FP4_MIN_TOKENS - 1` tokens. The threshold is a size input, so it must be fixed per process |
| Decode (T = 1 and MTP windows) | `kernels/dec_moe*.cu`, `native_moe.cu`, `decode/expert_dispatch.cpp:276` | decode never consults `fp4_l`. It runs grouped `dm_*` kernels that unpack E2M1 in registers and use `IDP.4A` against `block_q8_1` activations (`dec_moe_kernels.cuh:121`) |
| MTP verification | `decode/verify/*.cpp`, `decode/mtp/*.cpp` | the verify window (4 tokens in FIRST LIGHT) is a decode window on the same `dm_*` kernels; the prompt path is not involved |

## Activations and scales each path needs

| Path | Activations | Block scales | Global scale |
|------|-------------|--------------|--------------|
| MMQ prompt (`expert_mmq.cpp:19`) | `block_q8_1`: INT8 with an FP32 scale per 32 values, produced by `mmq::quantize` per expert row | none for activations; the weights' UE4M3 block scales are applied in the kernel | tail scales `s_gate, s_up, s_down` (`grp_scales`, `flush`) |
| Decode `dm_*` | `block_q8_1` from `q8_1_store` | same | same |
| `prefill::fp4` (`expert_fp4.cpp`, `moe_fp4.hpp:50`) | E2M1 codes per token, quantised once per token by `fp4::quantize_tokens` into `a4x`; H is re-quantised into E2M1 planes between gate/up and down (`fp4_h_bytes`) | UE4M3, one per 16 values (`scale_vec::4X`) | one FP32 per token (`gsx`) plus the weight tail scales |

So INT8 activation by E2M1 weight and E2M1 by E2M1 are not interchangeable at the data level: the FP4 path requantises the activations (and the SwiGLU output H) to NVFP4.

## Numerical cost of NVFP4 activations

`tools/wildfire/fp4_act_error.py` (tests: `tests/wildfire/test_fp4_act_error.py`, result: `results/wildfire/fp4_act_error.json`). Weights are NVFP4 and decoded exactly; only the activation format varies. Mean relative L2 error of `Y = W A^T` against exact activations over M = 1, 2, 4, 8, 16, 32, 64, 128, seed 20260101:

| Case | INT8 per row | q8_1 (INT8 per 32, the engine's) | NVFP4 per row |
|------|-------------|----------------------------------|---------------|
| gate-up (1024 x 2048), Gaussian | 0.0083 | 0.0054 | 0.0953 |
| gate-up, outlier channels | 0.0558 | 0.0114 | 0.0812 |
| gate-up, heavy tail (t, 3 dof) | 0.0344 | 0.0084 | 0.0873 |
| down (2048 x 512), Gaussian | 0.0073 | 0.0053 | 0.0954 |
| down, outlier channels | 0.0411 | 0.0112 | 0.0816 |
| down, heavy tail | 0.0184 | 0.0081 | 0.0907 |
| real layer 1 expert 0 gate-up, outlier acts | 0.0578 | 0.0113 | 0.0822 |
| real layer 1 expert 0 down, outlier acts | 0.0393 | 0.0109 | 0.0845 |

Switching the activations from the engine's `q8_1` to NVFP4 raises the per-GEMM relative error from about 0.5 to 1.1 percent to about 8 to 10 percent, roughly 8 to 15 times. This is the quantisation error of a 4-bit activation and is a property of the format, so it is independent of the kernel. The real-weight rows use real NVFP4 expert weights with synthetic activations; error on real hidden states is not measured. The effect on model output (logits, perplexity) cannot be derived from this table, and it applies twice per expert (X and H). It is the main risk of the candidate and the reason it is opt-in.

## `window_gemm_nvfp4.cu`

| Option | Verdict | Evidence |
|--------|---------|----------|
| Dead code | no | called through `kernels::wgemm` from `src/dense/stage.cpp:665` and the gemma4/inkling2 models; built into `window_gemm` (`CMakeLists.txt:2319-2323`); `window_gemm_parity` tests it |
| Incomplete | no | full kernel family (`nvfp4(nt)` instances, SwiGLU pair) |
| Excluded by compile config | no | compiled for `${BASALT_CUDA_ARCH_A}` with the other two files |
| Removed by the linker | for the Qwen4 binary, consequence not cause | `model_qwen4exp` (CMakeLists.txt:209) and `model_qwen4exp_prefill` (line 2287) do not link `window_gemm`; no qwen4exp symbol references it, so none of its objects enter `bin/basalt` |
| Unsupported for this architecture | for its design | it is a dense-model decode-window GEMM (weights as planes, one matrix per call); Qwen4's decode experts are grouped, routed, device-planned |
| Missing registration | yes, for qwen4exp | no qwen4exp file includes `window_gemm.cuh` |
| Superseded | yes, for qwen4exp | decode uses `dm_*` dp4a kernels, prompts use `prefill::fp4` |
| Native block-scaled FP4 | **no** | it expands E2M1 to BF16 (`e2m1x8_bf16x2_scaled`, `window_gemm.cuh:297-300`) and runs `mma.sync.aligned.m16n8k16.row.col.f32.bf16.bf16.f32` (line 83) |

## What is mathematically compatible, and the candidate

* Prompt chunks below 1024 tokens could run `prefill::fp4` if the threshold moves. The kernels need no format change: the pack is NVFP4/NVFP4 with a tail, which is the predicate's only format condition. The threshold is a performance heuristic (`layout.hpp:61`: small chunks leave expert tiles nearly empty), not a correctness limit.
* Decode and MTP verification windows are not candidates for `prefill::fp4`: M is 1 to 8 per expert. A native-FP4 decode kernel does not exist in the engine. W1 stays a microbenchmark question (`tools/wildfire/fp4_microbench_spec.json`).
* **Candidate (opt-in, default off):** `patches/basalt/0003-qwen4exp-opt-in-native-fp4-prefill.patch`, series `patches/basalt/series.fp4`, flake output `basalt-fp4-candidate`. `fp4_policy.hpp` holds the pure function `fp4_min_tokens(const char*)`: unset, empty, non-numeric or out of `[16, 2^20]` returns 1024; otherwise the value. `FP4_MIN_TOKENS` becomes an `inline const` initialised from `BASALT_QWEN4_FP4_PREFILL_MIN_TOKENS` once per process, so every use (predicate, `fp4_every_layer`, buffer sizing) sees one value. With the variable unset, the generated code of the engine is the control's (checked by `tools/wildfire/sass_diff.py`). Host test `qwen4exp_fp4_policy_test` (CPU, no GPU) covers the function.
* Not claimed: that lowering the threshold is faster, or that tile occupancy is adequate at 16 to 512 tokens. `recipes/foxfire/wildfire/wf-07-fp4-dispatch-candidate.yaml` measures prefill at 512, 1024, 2048 and 4096 tokens under both policies. The 1024 and larger rows also answer the question for the control engine with a larger `--prefill`.

## Candidate build and SASS check

Built on `gremlin-1` (x86_64-linux, nvcc only, no GPU): `.#basalt-fp4-candidate`, drv `/nix/store/kdpp3mxbgdygji75mqfcdpa4vs785rxk-basalt-qwen4-fp4-candidate-0.6.2.drv`, output `/nix/store/iaj996pabhasjgv6am6zbkph8f0kjm8n-basalt-qwen4-fp4-candidate-0.6.2`, `bin/basalt` SHA-256 `40f4991c4ef67e4f7240690ed8c5d1564a311fcf5e040f30cd97ea80ac9f4a0e` (the control is `2a4a5a79...`). The binary contains the string `BASALT_QWEN4_FP4_PREFILL_MIN_TOKENS`. `cuobjdump` 13.3.73 `-sass -res-usage` on it, parsed by `tools/deploy/sass_audit.py` (`results/wildfire/sass-audit-fp4-candidate.json.gz`), compared with the committed control audit by `tools/wildfire/sass_diff.py` (`results/wildfire/sass-diff-fp4-candidate.json`): 3752 functions on both sides, 0 missing, 0 added, 0 changed in instruction classes, MMA mix, registers, stack, local or shared memory, and 10 functions with `OMMA.SF.16864.F32.E2M1.E2M1.UE4M3.4X` (`prefill::fp4::gemm_kernel`, `gemm_kernel_256`, `batch_gemm_kernel`). The change is host-only, so the device code is the control's. `nix eval .#basalt.drvPath` is unchanged (`/nix/store/r1kzd12bhvlvcdzlv27dlqgv954851g1-basalt-qwen4-0.6.2.drv`). The host test `qwen4exp_fp4_policy_test` was compiled and run standalone with g++ (9 checks passed); the flake build does not run ctest.

## Open items

* GPU kernel microbenchmark (dp4a/q8_1 vs BF16 mma vs block-scaled E2M1 mma, M = 1 to 128, gate-up 1024x2048 and down 2048x512): harness `tools/wildfire/microbench/fp4_microbench.cu`, flake output `.#fp4-microbench`, compiled with nvcc 13.3.73 for sm_120a on `gremlin-1` without a GPU. `cuobjdump -sass` (`results/wildfire/fp4-microbench-sass.txt`) shows `IDP.4A.S8.S8` in the dp4a kernel, `HMMA.16816.F32.BF16` in the BF16 kernel and `OMMA.SF.16864.F32.E2M1.E2M1.UE4M3.4X` in the block-scaled kernel, with no stack or local memory in any of them. It has not run: timings and the per-kernel error check (`rel_err_vs_own_format_fp64`) need a GPU window under its own authorization, and the fragment layouts are unverified on hardware. It measures instruction class and activation format, not the engine's own kernels. It is not a step of `wf-07` (adding one changes the frozen plan hash); the owner stages `.#fp4-microbench` and runs it in a later window.
* `fmt.tail != 0` for the R0-Basalt pack is not verified by a runtime log in the committed evidence.
