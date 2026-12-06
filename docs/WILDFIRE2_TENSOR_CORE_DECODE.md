# WILDFIRE II section 9: Tensor Core decode investigation
CPU only. No kernel is implemented or proposed for implementation here. Static SASS and source audits are preserved as findings; launched variants are correlated only as far as evidence exists, and today it exists for prefill (Campaign R) and not for decode.

## 1. Preserved static findings (cuobjdump/nvdisasm 13.5.37, UPGL 19c488ac, 105 cubins, 3,979 functions; `results/campaign-h-ch-w1-r1/analysis/sass.md`, `tables/sass_*.tsv`)
| Class | Opcode | Where |
|---|---|---|
| Integer dot, CUDA cores | `IDP.4A.S8.S8` | decode routed experts (`native_gu_multi`, `native_down_sub8`, `native_down_multi`, `native_gu`, `dm_gu`, `dm_peer`) and output-head kernels (`q6k_head`, `native_small_q80`, `native_mmvq_multi`). No decode expert kernel contains OMMA |
| Integer Tensor Core | `IMMA.16816/16832.S8.S8` | prefill `mul_mat_q` (640 functions, no IDP), `prefill::fused::*`, `prompt_i8`, part of `dense_tc_*` and `mkmid_a3b::k_mid` |
| Native FP4 Tensor Core | `OMMA.SF.16864.F32.E2M1.E2M1.UE4M3.4X` | only `prefill::fp4::gemm_kernel`, `gemm_kernel_256`, `batch_gemm_kernel` (10 functions, sm_120a cubin 76); 576 OMMA instructions in the binary |
| Half/BF16/TF32 Tensor Core | `HMMA` | `hc_fused`, `decode_mma` (attention decode), `gdn_chunk`, `wgemm_*` |
Opcode totals: IDP 220,885; IMMA 103,688; HMMA 5,492; OMMA 576. Static counts say what is available, not what ran or for how long. The same 10 OMMA functions are in the CUDA 13.3 audit and in 13.5 (`docs/CUDA135_UP_AND_PREFILL_QUALITY.md`).

## 2. Correlation with launched kernel variants
| Path | Launched variant | Evidence | Class |
|---|---|---|---|
| Prefill, chunk 256 (every Campaign H prefill) | `mul_mat_q<ggml_type 40>` (IMMA) with `copy16_kernel` gathers | Campaign R c256 nsys trace; predicate `T >= 1024` not met (`docs/WILDFIRE2_PREFILL_AUDIT.md`) | measured (R), source-derived for H |
| Prefill, chunk 1024 and up | `basalt::prefill::fp4::gemm_kernel` (OMMA), `quantize_kernel`, `plan_kernel`, `rebase_kernel`; MMQ only for a final chunk under 1,024 | Campaign R c1024 trace: 16,424 launches, 407 ms | measured (R) |
| Decode experts, 1 to 6 sessions | name-inferred `native_gu_multi_kernel<40,false,128>` and `native_down_sub8_kernel<40,false,32>` (IDP). The OMMA-capable grouped kernels are gated by `n_embd == 2304 && n_ff == 1152` (`iq_kernels.cu:3727`, `:3784`), not our 2048 x 512; the int8-MMA gate/up is compiled out (`g_gu_mma = 0`, `:3111`) | `docs/FOXFIRE_TENSORFIRE_EXPERT_AUDIT.md` section 2 | source-derived only. Campaign H traces were graph-level and hold no kernel rows, so **no launched decode variant was observed** |
| Output head, GDN, attention decode | IDP head, HMMA `gdn_chunk` and `decode_mma` by name | SASS, name mapping `dispatch_families.py` | static only |

Closing the decode rows needs the node-level traces of Plan B (`results/wildfire/wildfire2/plan-b-cells.json`: concurrency 1 and 2, speculation off and MTP2, lifecycle-safe profiler). The procedure is already in the repository: `tools/wildfire/dispatch_families.py enumerate` maps kernel names from the sqlite export to families and reports `integer_dot` against `tensor_core` by launch count (never by time), `compare` shows the 1-to-2-session change, and `tools/wildfire/nsys_breakdown.py` gives GPU time per family. Until Plan B runs, the table above does not change. Absence of a family in a trace is not evidence of absence unless the kernel set is complete (`dispatch_families.py` says `unmapped` names are listed).

## 3. Does the cost evidence justify a kernel rewrite? No, not yet
- Expert weight traffic is 177 to 343 GB/s, about 10 to 19 % of nominal peak bandwidth (`docs/CAMPAIGN_H_RESULTS.md` section 5.5, low to medium confidence). The expert kernels are not bandwidth bound. That leaves latency, occupancy or integer-dot compute as the limit, none of which the traces separate.
- Share of time: routed experts are 16.9 % of the verify window's cumulative kernel time (router and shared expert bring the group to about 26 %; Campaign R 8K MTP2, 1 session, one profiled window). Upper bound of a kernel that took experts to zero cost: 16.9 %; of one that halves them: 8.5 % of the verify window and less of a round (the verify window is about 83 % of a round). Amdahl, not a measurement for 2 to 6 sessions.
- Rows per expert at decode are 1 to 4 (`tokens_per_expert_max_mean` 1.0 to 4.0, `occupancy_mean` 1.1 to 1.5 in `expert_stats_by_geometry.csv`), so a Tensor Core tile fed by tokens would be mostly empty. The audited hardware path (`mma ... m16n8k64`, N = 8 tokens) could still hold up to 8 rows.
- Host synchronization (81 to 92 % of the serving span, 99.8 % of it overlapping GPU execution, critical-path extension 2 to 4 %) and graph overhead (about 0.3 %) are not candidates. No contradictory evidence exists, so no work on either is prepared.

## 4. Source audit result and design decision
Source audit (`docs/FOXFIRE_TENSORFIRE_EXPERT_AUDIT.md`, `docs/TENSORFIRE_DISPATCH_REPORT.md`): the pack is NVFP4/NVFP4 with a scale tail; no native-FP4 decode kernel exists for 2048 x 512; a block-scaled FP4 `mma.sync.kind::mxf4nvf4` kernel family exists for prefill and, specialised for another geometry, in the grouped decode path; the format needs no change. A specialization is therefore **feasible by source**, and the design below is prepared as a gated option. It is not a recommendation to build.

### Design sketch (SM120, NVFP4 experts, hidden 2048, expert width 512, top-8, 256 experts, 1 to 6 sessions x 1 to 4 rows)
| Item | Choice | Reason |
|---|---|---|
| Shapes | gate/up: M = 1024 (gate 512 + up 512 rows), K = 2048; down: M = 2048, K = 512 (`fp4_microbench_spec.json` shapes) | the two GEMMs per expert |
| MMA | `mma.sync.aligned.kind::mxf4nvf4.block_scale.scale_vec::4X.m16n8k64 ... e2m1.e2m1.f32.ue4m3` (the instruction the prefill kernel uses) with weights as the 16-row A operand and the grouped tokens as the 8-column B operand | N = 8 covers the observed 1 to 4 rows per expert; weights stay packed E2M1 and are read once per group |
| Activations | quantise the group's tokens to E2M1 with UE4M3 block scales (`prefill::fp4::quantize_kernel` precedent) | the format the instruction needs. **This changes numerics**: current decode uses `block_q8_1` activations, so the kernel is a numerical change, not only a speed change, and needs the token-agreement and task-quality gates of Plan E/D before use |
| Grid | one CTA per (expert group, 128 weight rows), `grid.y = cap_groups` as in `native_expert_grouped`, K loop with double-buffered `cp.async` weight tiles | match the existing grouped contract (`iq_kernels.hpp:136`), so the router plan and graph capture are unchanged |
| K tiling | 2048 = 32 x k64 (gate/up), 512 = 8 x k64 (down); scale vectors every 16 elements | k64 per MMA |
| Fusion | gate and up in one pass, SiLU-mul in registers, down as a second launch in the same graph | avoids the intermediate round trip |
| Scope | decode and MTP verify windows of up to 16 rows only; the prefill FP4 kernel is untouched | one change at a time |

### Go / no-go gates (all must hold before any implementation is authorized)
1. Plan B node-level traces show the decode expert kernels are `integer_dot` for 2048 x 512 and give their GPU time share at 1 and 2 sessions. If experts are under 20 % of the round, the best case is under 10 %: no-go.
2. Nsight Compute on `native_gu_multi_kernel` and `native_down_sub8_kernel` shows the limiter (issue slots on IDP, latency, occupancy) rather than DRAM bandwidth. A memory-bound kernel gains nothing from FP4 Tensor Cores.
3. The existing microbenchmark `wf-07` (`tools/wildfire/microbench/fp4_microbench.cu`, harness built on gremlin-1, not run) shows the FP4 MMA tile at M = 1 to 8 at least 1.5 times faster than the dp4a kernel at the same shapes, with the activation quantisation cost included.
4. Numerical qualification of the E2M1 activation path (task pass rate and token agreement against `block_q8_1`).
Until all four hold, the finding is: **no rewrite justified**. Gate 3's harness already exists; gates 1 and 2 need GPU windows under their own authorization.
