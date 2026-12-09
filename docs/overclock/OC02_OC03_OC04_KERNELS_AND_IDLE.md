# OC-02, OC-03, OC-04: GDN, activation quantization and GPU idle on the 0.7.2 base

All captures: R0M-KV, NVFP4 K/V, FP32 indexer, all 10,240 experts resident, one session, spec 0 unless noted, 3 x 256 greedy tokens of one coding prompt
(`tools/ascend/nsys_decode.py`), attribution by `tools/ascend/a02_attrib.py` (component rules by kernel name; exclusive = only that component on the GPU;
fair share = busy time split among overlapping components). Results under `results/overclock/`.

## Reprofile after acquiring 0.7.2 (the ASCEND figures were INTEGRATED's)
| per generated token (us) | INTEGRATED | 0.7.2 | main@14e0a6c2 |
|---|---|---|---|
| GPU busy (union) / span | 2,980 / 3,229 | 2,979 / 3,215 | 2,959 / 3,196 |
| GDN exclusive / fair share | 633 / 756 | 643 / 762 | 636 / 755 |
| HC exclusive / fair share | 321 / 648 | 322 / 645 | 318 / 638 |
| activation quantize fair share (kernel sum) | 201 (459) | 194 (443) | 189 (434) |
| head (INT8, exclusive) | 324 | 322 | 324 |
0.7.2's HC changes (#1721, #1723) and the fused GDN recurrence for wide windows do not move native single-session decode: every component is within 3 percent of INTEGRATED. The budgets of the directive stand as measured on 0.7.2: GDN about 640 us exclusive, activation quantization about 190 us fair share.

## OC-02: GDN
**What the kernel is.** `mkmid_a3b::k_mid<1,1001,1001,1001,0>` (`src/models/qwen4exp/kernels/mid_chain.cu` built at the 2048-wide shape by `mid_chain_a3b.cu`): the whole middle of a GDN layer as one persistent kernel, 170 CTAs x 512 threads, 128 registers, one CTA per SM, 30 calls per token (one per GDN layer). Per call it reads the q8_1 rows of the layer input, runs the qkv and z projections (INT8 rows from `dense_i8` on R0M-KV: `attn_qkv` 8192 x 2048 and `attn_gate` 4096 x 2048), the alpha/beta gates (BF16 `ssm_alpha`/`ssm_beta`), the causal conv over the 3-token history with SiLU and the q/k L2 norms (`conv_silu_x`), the delta-rule recurrence on the FP32 state (TMA tiles, `stm` box S x S, S = 128, 32 value heads x 16 key heads), the gated RMS norm, and the output projection (`ssm_out` 2048 x 4096 INT8), handing tiles between CTA roles through flag words and counters, with the next layer's weights prefetched into L2.
**Audit of the 30 layers.** Every GDN layer takes the same kernel and geometry (one instantiation; the trace shows 30.0 launches per token, 27.0 to 30.6 us each on 0.7.2). The bytes it must read per call on R0M-KV: 33.6 MB of INT8 projections plus 2 MiB of FP32 state read and written (the alpha/beta rows are 0.26 MB), so about 1.0 GB per token over the 30 layers. At 30.1 us a call that is about 1.18 TB/s, 66 percent of the card's 1.79 TB/s. R0 (Q6_K projections, 27.8 MB) runs the same kernel at 27.4 us (1.09 TB/s). The kernel is memory bound and below the card's bandwidth; that gap (to about 1.55 TB/s, 23 us a call) is the only measured room, about 200 us per token.
**What the external implementations do, and Basalt already has.** llama.cpp #33868 (merged, head `ca063245`): fuses the conv state concat/store, SSM conv and SiLU into one kernel, and folds the q/k RMS norm and scale and the gate math (softplus, sigmoid) into the GDN kernel's prologue; +3.3 percent tg on an RTX PRO 6000. Basalt's mid chain already does all of these inside one persistent kernel and goes further (the projections and the output projection are in the same launch). SGLang #52095 (open, head `a744b5c2`): a register-resident CuTe DSL decode kernel for the recurrence alone (V rows resident in registers across a sub-warp, 128-bit vector state access, warp-shuffle reductions, no shared memory, tile_v by an occupancy rule), plus BF16/FP16 state pools. Basalt's recurrence is a small part of the mid kernel's bytes (2 MiB of state of about 36 MB a call); the state-pool precision change is excluded by the directive (FP32 state stays). Nothing in either source is a missing optimization for this kernel's measured bottleneck (projection weight reads).
**Launch geometry experiments (built and measured).** Three one-line variants of `mid_chain_a3b.cu` over 0.7.2: `MID_TUNED 1` (the full-grid tuned split), `MID_SPLIT -2` and `MID_SPLIT -3`.
| variant | k_mid us per token | GDN exclusive us | greedy text = 0.7.2's | native tok/s c1 text/code/json |
|---|---|---|---|---|
| 0.7.2 (`MID_SPLIT -4`) | 903 | 643 | | 258 / 263 / 267 |
| T1 | 890 | 614 | **no** | 259 / 261 / 264 |
| S2 | 898 | 643 | yes | 258 / 263 / 266 |
| S3 | 914 | 652 | **no** | 258 / 260 / 263 |
None is faster end to end (all within 1 percent), and T1 and S3 change the bits of the result (a different reduction order across CTAs), so they would need a new numerical qualification for no throughput. Closed negative.
**Upstream GDN fold (#2050 + #2098).** Heads resolved: #2050 `8375f979` (its own 31 commits over main `14e0a6c2`), #2098 `c1caa2a6` (cherry-picks onto #2050 without conflict). Built as `basalt-oc-stack2098` and `oc-foldx`. The fold only exists for speculative batch rounds (`--exp gdn_fold needs MTP or DFlash2 drafting`: a native server refuses it), so it cannot touch native GDN time. Validation on the GPU:
- shadow/check mode (`--exp gdn_fold=2`, DFlash2 and MTP, 1 to 6 sessions): `1546 windows, 15605 rows folded, 15941 stashed, 311 settled in 74 settles (solo 19, zero 55); check: 48270 window comparisons, 0 words differ; 27 boundary comparisons, 0 words differ` (DFlash2), likewise 0 for MTP;
- forced faults (`--exp gdn_fold_fault=1..5`, check mode): faults 1, 3, 4, 5 are caught as window differences in both drafters (15 to 17 M words), fault 2 (settle) is caught for DFlash2 (`the settled GDN state differ from the shadow's`); with MTP the run had one boundary comparison and it did not reach a settle with the fault, so fault 2 is unexercised for MTP in this run;
- greedy text with the fold on is identical to spec 0 for text, code, reasoning, JSON and tool calls, DFlash2 and MTP;
- persistent VRAM for the pending rows: 34.1 MiB for 6 slots (on), 190.8 MiB in check mode.
Throughput with the fold on (DFlash2 depth 8, against 0.7.2 + readiness): within -7 to +11 percent per cell, median about +1 percent; with MTP it is 3 to 31 percent slower in most cells. The corpus result is in OC05. The GB10 author's gains are not reproduced at this size on the RTX 5090.
PR #2035 (`8ecf8a88`, wide-window GDN reduction pipelining): built (`basalt-oc-pr2035`); it touches windows of more than 8 rows only. Native decode (1 row) and DFlash2 depth 8 solo windows (at most 9 rows) do not take it; six-session batch rounds do. Not measured separately: the reported gain (4.3 percent of a 16-row kernel) is below the run-to-run noise of the corpus.
**What would recover GDN time.** The projections dominate the kernel's bytes, so a faster GDN on R0M-KV is a bandwidth-efficiency rewrite of the persistent kernel's projection phase (more bytes in flight per SM, deeper TMA pipelining; the kernel runs one CTA per SM at 128 registers), not a recurrence change. That is a multi-day kernel project with its own bitwise parity suite (`mid_chain` has replay programs in the upstream tests); it was not started in this session. Fewer bytes (R0's Q6_K GDN projections, 17 percent fewer) is a weight-format change of the canonical pack and was not made.

## OC-03: activation quantization and HC
**Producer-consumer chain found.** On R0M-KV every HC read takes the FP8 path (`hc_fp8_mix.cu`). At one or two tokens (the stream route) it is `combine_stream_down` + `grouped_up_kernel`, and then `hc_fp8_mix_read` launches a separate `native_quantize_q8_1` on the mixed rows for the consumer (the mid chain, QSA, the MoE router): 81 launches per token (40 layers x 2 + the mixer). R0's `hc_fused_kernel` writes those q8_1 rows itself. The other 40 quantize launches per token belong to other paths.
**Candidate built: producer-side q8_1** (`patches/overclock/hcq8`, engine `oc-hcq8`, switch `BASALT_HC_UP_Q8=0|1`): `grouped_up_kernel` (stream route) counts the features each CTA writes per 32-value q8_1 block and the CTA that completes a block quantizes it for every token (the `hc_up_q8` scheme of `hc_fused.cu`, `q8_1_store_fm` arithmetic, 64 counter sets); the separate launch is skipped. FP8 HC weights unchanged, no duplicate weight representation, the prefill path (encoded route) untouched.
| | separate quantize (off) | producer-side (on) |
|---|---|---|
| greedy text, spec 0 and DFlash2, 5 workloads | | **bit-identical** to off |
| quantize launches per token | 81 (436 us kernel time) | 40 (43 us) |
| kernel time summed | 5,945 us | 5,715 us |
| GPU busy / span per token | 2,936 / 3,165 | 2,983 / 3,221 |
| HC exclusive / GDN exclusive | 317 / 628 | 444 / 690 |
| native tok/s c1, 5 workloads | | -0.8 to +2.5 percent |
The launch removal saved 229 us of kernel time and cost 47 us of critical path: the separate quantize kernel had overlapped with the next kernel's early-started CTAs (programmatic dependent launch), while the fused tail serializes behind the up product's completion counting. The 187 us "launch cost" of the ASCEND attribution was a fair-share figure, not critical path. Closed negative for native decode; kept switchable in the combined engine for the corpus measurement (OC05).

## OC-04: GPU idle
A node-level trace (`--cuda-graph-trace=node`, used for the ASCEND attribution) puts the 236 to 249 us of idle per token into one gap per token at the graph boundary, but node tracing itself slows graph launch. A graph-level capture (`--cuda-graph-trace=graph`, `tools/overclock/graph_gaps.py`) is the measurement:
| per token, one session native | INTEGRATED | 0.7.2 |
|---|---|---|
| decode graph on the GPU (median) | 2,862 us | 2,860 us |
| GPU idle between consecutive decode graphs (median / mean) | 173 / 201 us | 183 / 217 us |
| of which host time after the graph ended until `cudaGraphLaunch` began | 23 us | 29 us |
| of which `cudaGraphLaunch` call until the graph starts on the GPU | **178 us** | **187 us** |
| host API calls in the host part | stream sync 3.0, event record 2.4, event query 1.3 us | similar |
Host dispatch in the serving loop, synchronization, memory transfers and uncaptured kernels are small (under 30 us together; every decode kernel is in the one graph, `graph_kernels_fraction` 1.0). The idle is the launch latency of a single graph of 708 kernel nodes (543,747 kernel launches over 768 tokens), paid once per token because the host launches token n+1's graph only after reading token n. Stream dependencies inside the graph account for about 6 us a token.
**Fix supported by the evidence (not implemented here):** launch the next token's graph before the current one completes, with the sampled token handed over on the device (the graph's inputs already arrive through mapped/device buffers; `copy_i32_segs_from_mapped_kernel` and `copy_from_mapped_kernel` are in the trace), and discard the extra step when the request ends. That overlaps the 178 to 187 us launch with execution: about 6 percent of a native token (3,135 us at 319 tok/s untraced on 0.7.2), worth roughly 335 to 340 tok/s native, not 400. It touches the serve decode loop, the slot state on request end (an extra GDN and K/V step must not reach the conversation cache) and checkpoints, so it is an engine design change, not a patch to drop in. A smaller step in the same direction: split the decode graph in two and launch the second immediately after the first, which hides about half the launch latency without device-side token handoff.
The NW-03 initialization experiment, PI-DF2's batched graphs and the MTP relay were not revisited.
