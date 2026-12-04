# CUDA 13.3 control vs CUDA 13.5 static function comparison

Control: `2a4a5a79920ab250a1896b358d7673bc927714f86364044af5f1db070e2a8c7a` (/nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2)  
Candidate: `86a4db349a6b9a650c88dc98c7e1a240e949fc3688cb8b2ecd44eafdb9b74c75` (/nix/store/5c5m225dhrflyzigmwx4l4if8kmm7m33-basalt-qwen4-0.6.2)  
Static only: `cuobjdump -lelf/-lptx/-sass/-res-usage`. No CUDA program was run. Functions are matched by demangled name including template arguments; aggregate totals are context only.

## Embedded cubins and PTX

| | cubins | cubin archs | PTX files | PTX archs | sm_120a OMMA functions |
|---|---|---|---|---|---|
| control | 94 | {'sm_120': 93, 'sm_120a': 1} | 93 | {'sm_120': 93} | 10 |
| candidate | 94 | {'sm_120': 93, 'sm_120a': 1} | 93 | {'sm_120': 93} | 10 |

`cuobjdump` labels the architecture `sm_120` for both; OMMA with E2M1 operands only assembles for sm_120a, so its presence is the evidence that the sm_120a native FP4 target was used.

## Totals (context, not a per-function comparison)

| metric | control | candidate |
|---|---|---|
| BAR | 15251 | 15250 |
| CALL | 11997 | 12002 |
| LDGDEPBAR | 668 | 668 |
| LDGSTS | 3970 | 4040 |
| LDL | 23442 | 21100 |
| LDSM | 16564 | 16564 |
| STL | 10127 | 9796 |
| UTMALDG | 126 | 126 |
| UTMAREDG | 0 | 0 |
| UTMASTG | 0 | 0 |
| functions | 3752 | 3754 |
| functions_with_native_e2m1_omma | 10 | 10 |
| functions_with_stack_or_local | 501 | 516 |
| mma_HMMA | 3028 | 3028 |
| mma_IMMA | 101460 | 101460 |
| mma_OMMA | 576 | 576 |
| ninstr | 8107512 | 8051576 |
| size | 129720192 | 128825216 |

## Function matching

Control functions 3752, candidate 3754, matched 3752, missing in candidate 0, added in candidate 2.

Flag counts over matched functions: async_copy_changed=2, local_mem_instr_changed=377, mma_instruction_mix_changed=7, new_spill=55, ninstr_changed=2074, reg_decrease=414, reg_increase=379, size_changed=2074, stack_or_local_changed=275

## Spotlight kernels

| kernel | matched | missing | added | reg ctl max | reg cand max | max reg delta | cand local max | cand stack max | size ctl | size cand | flags |
|---|---|---|---|---|---|---|---|---|---|---|---|
| dm_peer_kernel | 4 | 0 | 0 | 64 | 64 | 0 | 0 | 640 | 19843072 | 19700992 | {'stack_or_local_changed': 4, 'mma_instruction_mix_changed': 4, 'local_mem_instr_changed': 4, 'ninstr_changed': 4, 'size_changed': 4} |
| dm_gu_kernel | 26 | 0 | 0 | 255 | 255 | 31 | 0 | 528 | 1805312 | 1818112 | {'reg_increase': 17, 'local_mem_instr_changed': 23, 'ninstr_changed': 25, 'size_changed': 25, 'reg_decrease': 4, 'stack_or_local_changed': 5} |
| dm_vram_kernel | 35 | 0 | 0 | 80 | 80 | 10 | 0 | 40 | 2190720 | 2214400 | {'ninstr_changed': 26, 'size_changed': 26, 'reg_increase': 14, 'local_mem_instr_changed': 9, 'reg_decrease': 4} |
| dm_vram_tma_kernel | 35 | 0 | 0 | 92 | 123 | 41 | 0 | 8 | 2646912 | 2605696 | {'reg_increase': 14, 'ninstr_changed': 34, 'size_changed': 34, 'reg_decrease': 19, 'local_mem_instr_changed': 9} |
| native_q6_k_staged_kernel | 49 | 0 | 0 | 255 | 255 | 23 | 0 | 144 | 1091328 | 1083648 | {'reg_decrease': 26, 'reg_increase': 10, 'ninstr_changed': 35, 'size_changed': 35, 'new_spill': 1, 'stack_or_local_changed': 4, 'local_mem_instr_changed': 4} |
| gdn_commit_layers_pipe_kernel | 2 | 0 | 0 | 248 | 248 | 2 | 0 | 0 | 83456 | 83328 | {'reg_increase': 1, 'ninstr_changed': 1, 'size_changed': 1} |
| hc_fused_kernel | 16 | 0 | 0 | 248 | 246 | 18 | 0 | 0 | 2548480 | 2548096 | {'reg_increase': 11, 'ninstr_changed': 14, 'size_changed': 14, 'reg_decrease': 2} |
| block_topk_reg_kernel | 1 | 0 | 0 | 64 | 64 | 0 | 0 | 104 | 120960 | 119040 | {'local_mem_instr_changed': 1, 'ninstr_changed': 1, 'size_changed': 1} |
| kv_post_seg_kernel | 8 | 0 | 0 | 60 | 60 | 0 | 0 | 264 | 274944 | 270848 | {'ninstr_changed': 8, 'size_changed': 8} |
| prefill::fp4 | 33 | 0 | 0 | 255 | 255 | 8 | 0 | 16 | 829312 | 829440 | {'reg_decrease': 2, 'ninstr_changed': 6, 'size_changed': 6, 'reg_increase': 2, 'new_spill': 1, 'stack_or_local_changed': 1, 'local_mem_instr_changed': 1} |

## Matrix and async-copy detail for the spotlight kernels

| kernel | MMA families ctl | MMA families cand | TMA ctl/cand | LDGSTS ctl/cand |
|---|---|---|---|---|
| dm_peer_kernel | {} | {} | 0/0 | 2/2 |
| dm_gu_kernel | {} | {} | 0/0 | 0/0 |
| dm_vram_kernel | {} | {} | 0/0 | 0/0 |
| dm_vram_tma_kernel | {} | {} | 0/0 | 0/0 |
| native_q6_k_staged_kernel | {} | {} | 0/0 | 0/0 |
| gdn_commit_layers_pipe_kernel | {} | {} | 0/0 | 0/0 |
| hc_fused_kernel | {'HMMA': 640} | {'HMMA': 640} | 96/96 | 0/0 |
| block_topk_reg_kernel | {} | {} | 0/0 | 0/0 |
| kv_post_seg_kernel | {} | {} | 0/0 | 0/0 |
| prefill::fp4 | {'OMMA': 576} | {'OMMA': 576} | 0/0 | 560/560 |

## Missing and added functions

Missing in the 13.5 binary: 0

Added in the 13.5 binary: 2
* `void cub::_V_x_SM_1200::detail::radix_sort::DeviceRadixSortInitKernel<cub::_V_x_SM_1200::detail::radix_sort::policy_selector_from_types<unsigned int, int, unsigned int>, int, int>(int*, unsigned long, int*, unsigned long)`
* `void cub::_V_x_SM_1200::detail::radix_sort::DeviceRadixSortInitKernel<cub::_V_x_SM_1200::detail::radix_sort::policy_selector_from_types<unsigned int, int, unsigned int>, int, unsigned int>(int*, unsigned long, unsigned int*, unsigned long)`

## Regressions (any matched function)

* register increases: 379 (largest +64)
* new stack or local memory where the control had none: 55
* functions changed in code size: 2074

* functions at the 255-register cap: control 250, candidate 251

Largest register increases (control -> candidate):

* `void basalt::kernels::(anonymous namespace)::native_down_sub8_kernel<12, true>(unsigned long long const*, int const*, int const*, int const*, block_q8` reg 64 -> 128, local [0, 0], stack [8, 0]
* `void basalt::kernels::(anonymous namespace)::native_down_sub8_kernel<12, false>(unsigned long long const*, int const*, int const*, int const*, block_q` reg 64 -> 127, local [0, 0], stack [8, 0]
* `void basalt::kernels::(anonymous namespace)::native_down_sub8_kernel<29, false>(unsigned long long const*, int const*, int const*, int const*, block_q` reg 64 -> 120, local [0, 0], stack [24, 0]
* `void basalt::kernels::(anonymous namespace)::native_down_sub8_kernel<29, true>(unsigned long long const*, int const*, int const*, int const*, block_q8` reg 64 -> 120, local [0, 0], stack [24, 0]
* `void basalt::kernels::(anonymous namespace)::dm_vram_tma_kernel<13, 8>(basalt::kernels::DmPlan const*, block_q8_1 const*, basalt::kernels::NativeExper` reg 82 -> 123, local [0, 0], stack [8, 8]
* `void basalt::kernels::(anonymous namespace)::dm_vram_tma_kernel<12, 8>(basalt::kernels::DmPlan const*, block_q8_1 const*, basalt::kernels::NativeExper` reg 85 -> 123, local [0, 0], stack [8, 8]
* `void basalt::kernels::(anonymous namespace)::dm_vram_tma_kernel<8, 8>(basalt::kernels::DmPlan const*, block_q8_1 const*, basalt::kernels::NativeExpert` reg 80 -> 118, local [0, 0], stack [8, 8]
* `basalt::kernels::(anonymous namespace)::q5k_proxy_final_kernel(basalt::kernels::(anonymous namespace)::Q5KBlock const*, basalt::kernels::(anonymous na` reg 40 -> 74, local [0, 0], stack [0, 0]
* `void basalt::kernels::(anonymous namespace)::dm_vram_tma_kernel<14, 8>(basalt::kernels::DmPlan const*, block_q8_1 const*, basalt::kernels::NativeExper` reg 82 -> 114, local [0, 0], stack [8, 8]
* `void basalt::kernels::(anonymous namespace)::rec_split_kernel<4, 8>(basalt::kernels::DecRecArgs, int) @gdn_window.cu` reg 102 -> 134, local [0, 0], stack [48, 48]
* `void basalt::kernels::(anonymous namespace)::dm_gu_kernel<40, 2, false>(basalt::kernels::DmPlan const*, block_q8_1 const*, basalt::kernels::NativeExpe` reg 152 -> 183, local [0, 0], stack [16, 16]
* `void basalt::kernels::(anonymous namespace)::dm_vram_tma_kernel<12, 7>(basalt::kernels::DmPlan const*, block_q8_1 const*, basalt::kernels::NativeExper` reg 85 -> 116, local [0, 0], stack [8, 8]
* `void basalt::kernels::(anonymous namespace)::dm_vram_tma_kernel<29, 42>(basalt::kernels::DmPlan const*, block_q8_1 const*, basalt::kernels::NativeExpe` reg 81 -> 112, local [0, 0], stack [8, 8]
* `void basalt::kernels::(anonymous namespace)::dm_gu_kernel<23, 1, false>(basalt::kernels::DmPlan const*, block_q8_1 const*, basalt::kernels::NativeExpe` reg 128 -> 157, local [0, 0], stack [16, 8]
* `void basalt::kernels::(anonymous namespace)::dm_vram_tma_kernel<23, 8>(basalt::kernels::DmPlan const*, block_q8_1 const*, basalt::kernels::NativeExper` reg 79 -> 108, local [0, 0], stack [8, 8]

Functions with new stack or local memory (control had none), largest first:

* `void mul_mat_q<(ggml_type)23, 128, true, true>(char const*, int const*, int const*, int const*, float*, float*, uint3, int, int, int, int, int, uint3,` stack [0, 48], local [0, 0], reg [254, 255]
* `void mul_mat_q<(ggml_type)14, 64, true, true>(char const*, int const*, int const*, int const*, float*, float*, uint3, int, int, int, int, int, uint3, ` stack [0, 40], local [0, 0], reg [255, 255]
* `void mul_mat_q<(ggml_type)6, 128, false, true>(char const*, int const*, int const*, int const*, float*, float*, uint3, int, int, int, int, int, uint3,` stack [0, 40], local [0, 0], reg [255, 255]
* `void mul_mat_q<(ggml_type)14, 64, false, true>(char const*, int const*, int const*, int const*, float*, float*, uint3, int, int, int, int, int, uint3,` stack [0, 32], local [0, 0], reg [255, 255]
* `void mul_mat_q<(ggml_type)17, 80, false, false>(char const*, int const*, int const*, int const*, float*, float*, uint3, int, int, int, int, int, uint3` stack [0, 32], local [0, 0], reg [255, 255]
* `void mul_mat_q<(ggml_type)20, 128, false, true>(char const*, int const*, int const*, int const*, float*, float*, uint3, int, int, int, int, int, uint3` stack [0, 32], local [0, 0], reg [255, 255]
* `void mul_mat_q<(ggml_type)42, 96, false, true>(char const*, int const*, int const*, int const*, float*, float*, uint3, int, int, int, int, int, uint3,` stack [0, 32], local [0, 0], reg [255, 255]
* `void mul_mat_q<(ggml_type)8, 96, false, false>(char const*, int const*, int const*, int const*, float*, float*, uint3, int, int, int, int, int, uint3,` stack [0, 32], local [0, 0], reg [255, 255]
* `void basalt::kernels::(anonymous namespace)::native_gu2_kernel<18, 18, 160>(unsigned long long const*, int const*, int const*, int const*, block_q8_1 ` stack [0, 24], local [0, 0], reg [80, 80]
* `void mul_mat_q<(ggml_type)11, 64, false, true>(char const*, int const*, int const*, int const*, float*, float*, uint3, int, int, int, int, int, uint3,` stack [0, 24], local [0, 0], reg [255, 255]
* `void mul_mat_q<(ggml_type)20, 112, false, false>(char const*, int const*, int const*, int const*, float*, float*, uint3, int, int, int, int, int, uint` stack [0, 24], local [0, 0], reg [255, 255]
* `void mul_mat_q<(ggml_type)23, 128, true, false>(char const*, int const*, int const*, int const*, float*, float*, uint3, int, int, int, int, int, uint3` stack [0, 24], local [0, 0], reg [254, 255]
* `void mul_mat_q<(ggml_type)23, 96, false, false>(char const*, int const*, int const*, int const*, float*, float*, uint3, int, int, int, int, int, uint3` stack [0, 24], local [0, 0], reg [254, 255]
* `void mul_mat_q<(ggml_type)39, 96, false, true>(char const*, int const*, int const*, int const*, float*, float*, uint3, int, int, int, int, int, uint3,` stack [0, 24], local [0, 0], reg [255, 255]
* `void mul_mat_q<(ggml_type)42, 96, false, false>(char const*, int const*, int const*, int const*, float*, float*, uint3, int, int, int, int, int, uint3` stack [0, 24], local [0, 0], reg [255, 255]
* `void mul_mat_q<(ggml_type)6, 112, false, false>(char const*, int const*, int const*, int const*, float*, float*, uint3, int, int, int, int, int, uint3` stack [0, 24], local [0, 0], reg [255, 255]
* `void mul_mat_q<(ggml_type)6, 96, false, true>(char const*, int const*, int const*, int const*, float*, float*, uint3, int, int, int, int, int, uint3, ` stack [0, 24], local [0, 0], reg [254, 255]
* `void basalt::prefill::fp4::(anonymous namespace)::gemm_kernel_256<true, true>(basalt::prefill::fp4::(anonymous namespace)::GemmArgs) @moe_fp4.cu` stack [0, 16], local [0, 0], reg [254, 255]
* `void mkmid::k_mid<8, 0, 0, 0, false>(mkmid::MP)` stack [0, 16], local [0, 0], reg [128, 128]
* `void mkmid::k_mid<8, 0, 0, 0, true>(mkmid::MP)` stack [0, 16], local [0, 0], reg [128, 128]
* ... 35 more in sass-compare.json
