# SASS corroboration of kernel-family classification (offline)

Run: `campaign-h-ch-w1-r1`. Scope: static SASS only. No engine run, no GPU call, no change outside scratch `/tmp/sass-h` on gremlin-1 (the 2.2 GB raw dump was deleted afterwards).

## Method

- Binary: `/nix/store/zaykqkfp31vh6q4hk0mi6fgpqh9clfhq-basalt-qwen4-upstream-gridlock-0.6.2/bin/basalt`, sha256 `19c488ac6c256df2ba7d90928ef08af8b99bda0ca2493bc46aec4965f56d43ca` (read-only store path, same path on gremlin-1 and esnixi).
- Tools on gremlin-1: `cuobjdump` 13.5.37 and `nvdisasm` 13.5.37 (`cuobjdump -lelf`, `-xelf`, `-sass`).
- The binary embeds 105 cubins: 101 `sm_120` and 4 `sm_120a` (ELF 53, 54, 55, 76). 3,979 functions in total. Opcodes were counted per function with awk over `cuobjdump -sass` output, and names were demangled with `c++filt`.
- Tables: `tables/sass_family_opcodes.tsv` (by kernel template family) and `tables/sass_functions.tsv` (by instantiation). Counts are static instruction counts, not execution counts.

## What the SASS shows

| Instruction class | SASS opcode | Where it occurs |
|---|---|---|
| Integer dot, CUDA cores | `IDP.4A.S8.S8` (also `IDP.2A`, `IDP.4A.U8.U8`) | decode MoE gate/up and down: `native_gu_multi_kernel`, `native_down_sub8_kernel`, `native_down_multi_kernel`, `native_gu_kernel`, `dm_gu_kernel`, `dm_peer_kernel`, `pk_moe_kernel`; output head: `q6k_head_kernel<1..8>`, `native_small_q80_kernel`, `native_mmvq_multi_kernel` (Q6K/IQ4XS traits); screening kernels |
| Integer Tensor Core | `IMMA.16816.S8.S8`, `IMMA.16832.S8.S8` | `mul_mat_q` (640 functions, no IDP at all), `prefill::fused::*`, `prompt_i8_kernel`, `native_gu_mma_kernel`, `native_iq4_xs_mma_kernel`, part of `mkmid_a3b::k_mid` and `dense_tc_*` |
| Half/BF16/TF32 Tensor Core | `HMMA.16816.F32(.BF16)`, `HMMA.1688.F32.TF32` | `hc_fused_kernel` (all 32 instantiations), `decode_mma_kernel` (attention decode), `gdn_chunk_kernel`, `wgemm_*`, `q4_flash/q4_moe::prompt_attn_*`, `exl3_rows_kernel` |
| Block-scaled FP4 Tensor Core | `OMMA.SF.16864.F32.E2M1.E2M1.UE4M3.4X` | only `prefill::fp4::gemm_kernel`, `gemm_kernel_256`, `batch_gemm_kernel` (10 functions, all in sm_120a cubin 76) |
| Scalar only (no MMA, no IDP) | none | `gdn_commit_layers_dyn_kernel`, `gdn_ab_*`, `nvfp4p::*` conversion kernels |

Opcode totals over the binary: IDP 220,885; IMMA 103,688; HMMA 5,492; OMMA 576 (static counts).

## Comparison with the trace-derived classification

The traces contain no kernel rows other than `region_copy_kernel` (graph-granularity capture), so the trace-side classification is: prefill = MMQ per engine log; everything else unknown.

Agreements
1. Engine log "prefill MMQ" matches `mul_mat_q`, which is pure `IMMA.S8.S8` (integer Tensor Core, not dp4a). This is the one trace-side claim the SASS supports directly.
2. Trace finding "no dispatch evidence for decode" stands: the SASS cannot show which variant was launched either. The SASS narrows the candidates without choosing.
3. `head_screened=false` in all captured graphs is consistent with the screening kernels (`q6k_vscore`, `q80_screen_*`) being a separate optional path. The plain head path is IDP-only.

Questions the trace left open, now answered at binary level (static, so "available", not "executed")
1. Decode expert execution (`native_gu_multi`, `native_down_sub8`, `dm_*`) is integer-dot (`IDP.4A.S8.S8`), not Tensor Core. No decode-named expert kernel contains OMMA. Repo notes from earlier profiling list `native_gu_multi_kernel<40,...>` and `native_down_sub8_kernel<40,...>` as the decode expert kernels, which agrees.
2. Native FP4 Tensor Core (`OMMA ... E2M1`) exists only in the prefill path. Decode does not use it.
3. Output head: IDP-only (`q6k_head_kernel`, `native_small_q80_kernel`, `native_mmvq_multi_kernel`). The `mmvq` family is plain dp4a.
4. GDN: `gdn_chunk_kernel` uses HMMA (BF16/TF32), but the gdn gating/ab/commit kernels have no MMA. The mid-layer fused `mkmid_a3b::k_mid` mixes IDP and IMMA, so which instruction class a given GDN mid-layer call uses depends on the template instantiation (`k_mid<rows, ...>`).
5. Attention: `decode_mma_kernel` is HMMA (16816 F32); prelude work appears in `hc_fused_kernel` (HMMA) and `dense_tc_*` (IDP+IMMA). `hc_fused` and `k_mid` are the graph-path kernels the repo notes say are launched only inside CUDA graphs, which fits why graph-level tracing saw no kernel rows.

Disagreements
- None with trace data, since the trace holds no kernel-family data to contradict.
- One tension with the pre-existing wording: the engine log phrase "decode ... grouped kernels" does not say integer-dot. The SASS says integer-dot for the grouped kernels found in the binary. This is a clarification, not a conflict.

## Limits

- Static. The binary serves several models (DeepSeek, Gemma, ERNIE, GLM, HY, Inkling, Qwen4). SASS cannot tell which kernels Qwen4 launches at decode, or which template variant. The mapping above relies on kernel names that earlier campaign notes tie to the Qwen4 decode window, not on this campaign's traces.
- Instruction presence does not imply time share. Nothing here estimates how much of decode time is IDP vs MMA.
- `dm_*` kernels are present, but device-planned MoE was off in this campaign (every expert resident), so they were not exercised.
- The 4 sm_120a cubins were examined only for OMMA/QMMA; ELF 53, 54, 55 contain no function with those opcodes.
- A tool-version difference (13.5.37 here vs the 13.3 build toolchain in the repo's earlier audit) does not matter for reading an existing cubin, but the earlier audit's 10 OMMA functions reproduce exactly (10 here).

## Confidence

- High: opcode class per kernel family (read straight from SASS); OMMA confined to prefill FP4 GEMMs; `mul_mat_q` is IMMA-only; decode expert and head kernels are IDP-only.
- Medium: that those kernel families are the ones the Qwen4 decode path launches (name-based inference, no dispatch trace).
- Low: any statement about share of runtime by instruction class.
