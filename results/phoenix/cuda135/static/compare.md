# CUDA 13.3 control vs CUDA 13.5 static function comparison

Control: `` ()  
Candidate: `` ()  
Static only: `cuobjdump -lelf/-lptx/-sass/-res-usage`. No CUDA program was run. Functions are matched by demangled name including template arguments; aggregate totals are context only.

## Embedded cubins and PTX

| | cubins | cubin archs | PTX files | PTX archs | sm_120a OMMA functions |
|---|---|---|---|---|---|
| control | 116 | {'sm_120': 106, 'sm_120a': 10} | 106 | {'sm_120': 106} | 12 |
| candidate | 116 | {'sm_120': 106, 'sm_120a': 10} | 106 | {'sm_120': 106} | 12 |

`cuobjdump` labels the architecture `sm_120` for both; OMMA with E2M1 operands only assembles for sm_120a, so its presence is the evidence that the sm_120a native FP4 target was used.

## Totals (context, not a per-function comparison)

| metric | control | candidate |
|---|---|---|
| BAR | 18458 | 18485 |
| CALL | 21438 | 21431 |
| LDGDEPBAR | 1104 | 1104 |
| LDGSTS | 6714 | 7029 |
| LDL | 22992 | 20756 |
| LDSM | 21794 | 21794 |
| STL | 10249 | 10072 |
| UTMALDG | 937 | 937 |
| UTMAREDG | 0 | 0 |
| UTMASTG | 0 | 0 |
| functions | 4421 | 4423 |
| functions_with_native_e2m1_omma | 12 | 12 |
| functions_with_stack_or_local | 559 | 572 |
| mma_HMMA | 7900 | 7900 |
| mma_IMMA | 106306 | 106306 |
| mma_OMMA | 704 | 704 |
| mma_QMMA | 1392 | 1392 |
| ninstr | 9784728 | 9745312 |
| size | 156555648 | 155924992 |

## Function matching

Control functions 4421, candidate 4423, matched 4421, missing in candidate 0, added in candidate 2.

Flag counts over matched functions: async_copy_changed=13, local_mem_instr_changed=427, mma_instruction_mix_changed=18, new_spill=71, ninstr_changed=2441, reg_decrease=483, reg_increase=533, size_changed=2441, stack_or_local_changed=316

## Spotlight kernels

| kernel | matched | missing | added | reg ctl max | reg cand max | max reg delta | cand local max | cand stack max | size ctl | size cand | flags |
|---|---|---|---|---|---|---|---|---|---|---|---|
| dm_peer_kernel | 4 | 0 | 0 | 64 | 64 | 0 | 0 | 640 | 19929344 | 19786240 | {'stack_or_local_changed': 4, 'mma_instruction_mix_changed': 4, 'local_mem_instr_changed': 4, 'ninstr_changed': 4, 'size_changed': 4} |
| dm_gu_kernel | 26 | 0 | 0 | 255 | 255 | 31 | 0 | 528 | 1805312 | 1818112 | {'reg_increase': 17, 'local_mem_instr_changed': 23, 'ninstr_changed': 25, 'size_changed': 25, 'reg_decrease': 4, 'stack_or_local_changed': 5} |
| dm_vram_kernel | 35 | 0 | 0 | 80 | 80 | 10 | 0 | 40 | 2211712 | 2235904 | {'ninstr_changed': 22, 'size_changed': 22, 'reg_increase': 21, 'local_mem_instr_changed': 9} |
| dm_vram_tma_kernel | 35 | 0 | 0 | 92 | 123 | 41 | 0 | 8 | 2668416 | 2626944 | {'reg_increase': 14, 'ninstr_changed': 34, 'size_changed': 34, 'reg_decrease': 19, 'local_mem_instr_changed': 9} |
| native_q6_k_staged_kernel | 49 | 0 | 0 | 255 | 255 | 23 | 0 | 144 | 1091328 | 1083648 | {'reg_decrease': 26, 'reg_increase': 10, 'ninstr_changed': 35, 'size_changed': 35, 'new_spill': 1, 'stack_or_local_changed': 4, 'local_mem_instr_changed': 4} |
| gdn_commit_layers_pipe_kernel | 2 | 0 | 0 | 248 | 248 | 2 | 0 | 0 | 83456 | 83328 | {'reg_increase': 1, 'ninstr_changed': 1, 'size_changed': 1} |
| hc_fused_kernel | 32 | 0 | 0 | 255 | 255 | 29 | 0 | 16 | 8122112 | 8153984 | {'reg_increase': 20, 'ninstr_changed': 32, 'size_changed': 32, 'reg_decrease': 4, 'stack_or_local_changed': 4, 'local_mem_instr_changed': 4, 'new_spill': 1} |
| block_topk_reg_kernel | 1 | 0 | 0 | 64 | 64 | 0 | 0 | 104 | 120960 | 119040 | {'local_mem_instr_changed': 1, 'ninstr_changed': 1, 'size_changed': 1} |
| kv_post_seg_kernel | 8 | 0 | 0 | 64 | 64 | 0 | 0 | 296 | 384768 | 379648 | {'ninstr_changed': 8, 'size_changed': 8, 'reg_decrease': 4} |
| prefill::fp4 | 37 | 0 | 0 | 255 | 255 | 8 | 0 | 16 | 910848 | 909952 | {'reg_decrease': 3, 'ninstr_changed': 11, 'size_changed': 11, 'reg_increase': 3, 'new_spill': 1, 'stack_or_local_changed': 1, 'local_mem_instr_changed': 1} |

## Matrix and async-copy detail for the spotlight kernels

| kernel | MMA families ctl | MMA families cand | TMA ctl/cand | LDGSTS ctl/cand |
|---|---|---|---|---|
| dm_peer_kernel | {} | {} | 0/0 | 2/2 |
| dm_gu_kernel | {} | {} | 0/0 | 0/0 |
| dm_vram_kernel | {} | {} | 0/0 | 0/0 |
| dm_vram_tma_kernel | {} | {} | 0/0 | 0/0 |
| native_q6_k_staged_kernel | {} | {} | 0/0 | 0/0 |
| gdn_commit_layers_pipe_kernel | {} | {} | 0/0 | 0/0 |
| hc_fused_kernel | {'IMMA': 288, 'HMMA': 1152} | {'HMMA': 1152, 'IMMA': 288} | 192/192 | 0/0 |
| block_topk_reg_kernel | {} | {} | 0/0 | 0/0 |
| kv_post_seg_kernel | {} | {} | 0/0 | 0/0 |
| prefill::fp4 | {'OMMA': 704} | {'OMMA': 704} | 3/3 | 628/628 |

## Missing and added functions

Missing in the 13.5 binary: 0

Added in the 13.5 binary: 2
* `void cub::_V_x_SM_1200::detail::radix_sort::DeviceRadixSortInitKernel<cub::_V_x_SM_1200::detail::radix_sort::policy_selector_from_types<unsigned int, int, unsigned int>, int, int>(int*, unsigned long, int*, unsigned long)`
* `void cub::_V_x_SM_1200::detail::radix_sort::DeviceRadixSortInitKernel<cub::_V_x_SM_1200::detail::radix_sort::policy_selector_from_types<unsigned int, int, unsigned int>, int, unsigned int>(int*, unsigned long, unsigned int*, unsigned long)`

## Regressions (any matched function)

* register increases: 533 (largest +100)
* new stack or local memory where the control had none: 71
* functions changed in code size: 2441

* functions at the 255-register cap: control 276, candidate 270

Largest register increases (control -> candidate):

* `void basalt::kernels::(anonymous namespace)::q80p_rows_kernel<64, 8>(unsigned char const*, basalt::kernels::(anonymous namespace)::Q81Block const*, fl` reg 70 -> 170, local [0, 0], stack [0, 0]
* `void basalt::kernels::(anonymous namespace)::q80p_rows_kernel<64, 7>(unsigned char const*, basalt::kernels::(anonymous namespace)::Q81Block const*, fl` reg 64 -> 163, local [0, 0], stack [0, 0]
* `void basalt::kernels::(anonymous namespace)::q80p_rows_kernel<64, 6>(unsigned char const*, basalt::kernels::(anonymous namespace)::Q81Block const*, fl` reg 66 -> 156, local [0, 0], stack [0, 0]
* `void basalt::kernels::(anonymous namespace)::q80p_rows_kernel<80, 5>(unsigned char const*, basalt::kernels::(anonymous namespace)::Q81Block const*, fl` reg 82 -> 168, local [0, 0], stack [0, 0]
* `void basalt::kernels::(anonymous namespace)::q80p_rows_kernel<80, 7>(unsigned char const*, basalt::kernels::(anonymous namespace)::Q81Block const*, fl` reg 86 -> 172, local [0, 0], stack [0, 0]
* `void basalt::kernels::(anonymous namespace)::q80p_rows_kernel<80, 6>(unsigned char const*, basalt::kernels::(anonymous namespace)::Q81Block const*, fl` reg 86 -> 170, local [0, 0], stack [0, 0]
* `void basalt::kernels::(anonymous namespace)::q80p_rows_kernel<80, 8>(unsigned char const*, basalt::kernels::(anonymous namespace)::Q81Block const*, fl` reg 87 -> 170, local [0, 0], stack [0, 0]
* `void basalt::kernels::(anonymous namespace)::q80p_rows_kernel<80, 4>(unsigned char const*, basalt::kernels::(anonymous namespace)::Q81Block const*, fl` reg 80 -> 162, local [0, 0], stack [8, 0]
* `void basalt::kernels::(anonymous namespace)::q80p_rows_kernel<64, 5>(unsigned char const*, basalt::kernels::(anonymous namespace)::Q81Block const*, fl` reg 72 -> 140, local [0, 0], stack [0, 0]
* `void basalt::kernels::(anonymous namespace)::q80p_rows_kernel<64, 4>(unsigned char const*, basalt::kernels::(anonymous namespace)::Q81Block const*, fl` reg 62 -> 128, local [0, 0], stack [0, 0]
* `void basalt::kernels::(anonymous namespace)::native_down_sub8_kernel<12, true, 0>(unsigned long long const*, int const*, int const*, int const*, block` reg 64 -> 128, local [0, 0], stack [8, 0]
* `void basalt::kernels::(anonymous namespace)::native_down_sub8_kernel<12, false, 0>(unsigned long long const*, int const*, int const*, int const*, bloc` reg 64 -> 127, local [0, 0], stack [8, 0]
* `void basalt::kernels::(anonymous namespace)::native_down_sub8_kernel<13, false, 0>(unsigned long long const*, int const*, int const*, int const*, bloc` reg 64 -> 127, local [0, 0], stack [8, 0]
* `void basalt::kernels::(anonymous namespace)::native_down_sub8_kernel<13, true, 0>(unsigned long long const*, int const*, int const*, int const*, block` reg 64 -> 127, local [0, 0], stack [8, 0]
* `void basalt::kernels::(anonymous namespace)::native_down_sub8_kernel<29, false, 0>(unsigned long long const*, int const*, int const*, int const*, bloc` reg 64 -> 120, local [0, 0], stack [24, 0]

Functions with new stack or local memory (control had none), largest first:

* `void basalt::prefill::i8::(anonymous namespace)::gemm_kernel<basalt::prefill::i8::(anonymous namespace)::Cfg<128, 256, 2, 4, 2> >(basalt::prefill::i8:` stack [0, 72], local [0, 0], reg [168, 168]
* `void mul_mat_q<(ggml_type)23, 128, true, true>(char const*, int const*, int const*, int const*, float*, float*, uint3, int, int, int, int, int, uint3,` stack [0, 48], local [0, 0], reg [254, 255]
* `void mul_mat_q<(ggml_type)14, 64, true, true>(char const*, int const*, int const*, int const*, float*, float*, uint3, int, int, int, int, int, uint3, ` stack [0, 40], local [0, 0], reg [255, 255]
* `void mul_mat_q<(ggml_type)6, 128, false, true>(char const*, int const*, int const*, int const*, float*, float*, uint3, int, int, int, int, int, uint3,` stack [0, 40], local [0, 0], reg [255, 255]
* `void mul_mat_q<(ggml_type)14, 64, false, true>(char const*, int const*, int const*, int const*, float*, float*, uint3, int, int, int, int, int, uint3,` stack [0, 32], local [0, 0], reg [255, 255]
* `void mul_mat_q<(ggml_type)17, 80, false, false>(char const*, int const*, int const*, int const*, float*, float*, uint3, int, int, int, int, int, uint3` stack [0, 32], local [0, 0], reg [255, 255]
* `void mul_mat_q<(ggml_type)20, 128, false, true>(char const*, int const*, int const*, int const*, float*, float*, uint3, int, int, int, int, int, uint3` stack [0, 32], local [0, 0], reg [255, 255]
* `void mul_mat_q<(ggml_type)42, 96, false, true>(char const*, int const*, int const*, int const*, float*, float*, uint3, int, int, int, int, int, uint3,` stack [0, 32], local [0, 0], reg [255, 255]
* `void mul_mat_q<(ggml_type)8, 96, false, false>(char const*, int const*, int const*, int const*, float*, float*, uint3, int, int, int, int, int, uint3,` stack [0, 32], local [0, 0], reg [255, 255]
* `void basalt::kernels::(anonymous namespace)::native_gu2_kernel<18, 18, 160>(unsigned long long const*, int const*, int const*, int const*, block_q8_1 ` stack [0, 24], local [0, 0], reg [80, 80]
* `void basalt::kernels::q8mma::(anonymous namespace)::q8_sliced_kernel<basalt::kernels::q8mma::(anonymous namespace)::Sliced<48, 8, 2, true>, true>(__nv` stack [0, 24], local [0, 0], reg [104, 80]
* `void mkmid::k_mid<8, 0, 0, 0, false>(mkmid::MP)` stack [0, 24], local [0, 0], reg [128, 128]
* `void mul_mat_q<(ggml_type)11, 64, false, true>(char const*, int const*, int const*, int const*, float*, float*, uint3, int, int, int, int, int, uint3,` stack [0, 24], local [0, 0], reg [255, 255]
* `void mul_mat_q<(ggml_type)20, 112, false, false>(char const*, int const*, int const*, int const*, float*, float*, uint3, int, int, int, int, int, uint` stack [0, 24], local [0, 0], reg [255, 255]
* `void mul_mat_q<(ggml_type)23, 128, true, false>(char const*, int const*, int const*, int const*, float*, float*, uint3, int, int, int, int, int, uint3` stack [0, 24], local [0, 0], reg [254, 255]
* `void mul_mat_q<(ggml_type)23, 96, false, false>(char const*, int const*, int const*, int const*, float*, float*, uint3, int, int, int, int, int, uint3` stack [0, 24], local [0, 0], reg [254, 255]
* `void mul_mat_q<(ggml_type)39, 96, false, true>(char const*, int const*, int const*, int const*, float*, float*, uint3, int, int, int, int, int, uint3,` stack [0, 24], local [0, 0], reg [255, 255]
* `void mul_mat_q<(ggml_type)42, 96, false, false>(char const*, int const*, int const*, int const*, float*, float*, uint3, int, int, int, int, int, uint3` stack [0, 24], local [0, 0], reg [255, 255]
* `void mul_mat_q<(ggml_type)6, 112, false, false>(char const*, int const*, int const*, int const*, float*, float*, uint3, int, int, int, int, int, uint3` stack [0, 24], local [0, 0], reg [255, 255]
* `void mul_mat_q<(ggml_type)6, 96, false, true>(char const*, int const*, int const*, int const*, float*, float*, uint3, int, int, int, int, int, uint3, ` stack [0, 24], local [0, 0], reg [254, 255]
* ... 51 more in sass-compare.json
