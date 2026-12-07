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
| BAR | 18458 | 18458 |
| CALL | 21438 | 21438 |
| LDGDEPBAR | 1104 | 1104 |
| LDGSTS | 6714 | 6714 |
| LDL | 22992 | 22992 |
| LDSM | 21794 | 21794 |
| STL | 10249 | 10249 |
| UTMALDG | 937 | 937 |
| UTMAREDG | 0 | 0 |
| UTMASTG | 0 | 0 |
| functions | 4421 | 4421 |
| functions_with_native_e2m1_omma | 12 | 12 |
| functions_with_stack_or_local | 559 | 559 |
| mma_HMMA | 7900 | 7900 |
| mma_IMMA | 106306 | 106306 |
| mma_OMMA | 704 | 704 |
| mma_QMMA | 1392 | 1392 |
| ninstr | 9784728 | 9784728 |
| size | 156555648 | 156555648 |

## Function matching

Control functions 4421, candidate 4421, matched 4421, missing in candidate 0, added in candidate 0.

Flag counts over matched functions: none

## Spotlight kernels

| kernel | matched | missing | added | reg ctl max | reg cand max | max reg delta | cand local max | cand stack max | size ctl | size cand | flags |
|---|---|---|---|---|---|---|---|---|---|---|---|
| dm_peer_kernel | 4 | 0 | 0 | 64 | 64 | 0 | 0 | 720 | 19929344 | 19929344 | none |
| dm_gu_kernel | 26 | 0 | 0 | 255 | 255 | 0 | 0 | 384 | 1805312 | 1805312 | none |
| dm_vram_kernel | 35 | 0 | 0 | 80 | 80 | 0 | 0 | 40 | 2211712 | 2211712 | none |
| dm_vram_tma_kernel | 35 | 0 | 0 | 92 | 92 | 0 | 0 | 8 | 2668416 | 2668416 | none |
| native_q6_k_staged_kernel | 49 | 0 | 0 | 255 | 255 | 0 | 0 | 232 | 1091328 | 1091328 | none |
| gdn_commit_layers_pipe_kernel | 2 | 0 | 0 | 248 | 248 | 0 | 0 | 0 | 83456 | 83456 | none |
| hc_fused_kernel | 32 | 0 | 0 | 255 | 255 | 0 | 0 | 16 | 8122112 | 8122112 | none |
| block_topk_reg_kernel | 1 | 0 | 0 | 64 | 64 | 0 | 0 | 104 | 120960 | 120960 | none |
| kv_post_seg_kernel | 8 | 0 | 0 | 64 | 64 | 0 | 0 | 296 | 384768 | 384768 | none |
| prefill::fp4 | 37 | 0 | 0 | 255 | 255 | 0 | 0 | 16 | 910848 | 910848 | none |

## Matrix and async-copy detail for the spotlight kernels

| kernel | MMA families ctl | MMA families cand | TMA ctl/cand | LDGSTS ctl/cand |
|---|---|---|---|---|
| dm_peer_kernel | {} | {} | 0/0 | 2/2 |
| dm_gu_kernel | {} | {} | 0/0 | 0/0 |
| dm_vram_kernel | {} | {} | 0/0 | 0/0 |
| dm_vram_tma_kernel | {} | {} | 0/0 | 0/0 |
| native_q6_k_staged_kernel | {} | {} | 0/0 | 0/0 |
| gdn_commit_layers_pipe_kernel | {} | {} | 0/0 | 0/0 |
| hc_fused_kernel | {'IMMA': 288, 'HMMA': 1152} | {'IMMA': 288, 'HMMA': 1152} | 192/192 | 0/0 |
| block_topk_reg_kernel | {} | {} | 0/0 | 0/0 |
| kv_post_seg_kernel | {} | {} | 0/0 | 0/0 |
| prefill::fp4 | {'OMMA': 704} | {'OMMA': 704} | 3/3 | 628/628 |

## Missing and added functions

Missing in the 13.5 binary: 0

Added in the 13.5 binary: 0

## Regressions (any matched function)

* register increases: 0 (largest +0)
* new stack or local memory where the control had none: 0
* functions changed in code size: 0

* functions at the 255-register cap: control 276, candidate 276

Largest register increases (control -> candidate):


Functions with new stack or local memory (control had none), largest first:

