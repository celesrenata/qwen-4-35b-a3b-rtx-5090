# COMBUSTION Campaign R: results (window `cr-w1-r1`, 2026-12-04)
All ten authorized plans ran in one window on esnixi (RTX 5090 `GPU-e01f787f`, driver 620.85.02, CUDA 13.3 control engine `fz9bdvys...-basalt-qwen4-0.6.2`). Raw evidence: `results/combustion/raw/cr-w1-r1/` (474 MB, gitignored; SHA-256 of every file in `results/combustion/cr-w1-r1.sha256`, verified against the host copy). Parsed tables: `results/combustion/cr-w1-r1-steps.json` (`tools/wildfire/combustion_r_parse.py`) and `results/combustion/nsys/*.json` (`tools/wildfire/nsys_breakdown.py`).

## 1. Window, restoration, authorizations
| Item | Value |
|---|---|
| T0 / deadline | 2026-12-04 15:06:47 / 15:36:47 PST (1,800 s) |
| Production stop | 3 s (stop issued 15:06:47, down 15:06:50) |
| Controller | 15:06:51 to 15:16:19 (568 s); 10 of 10 plans `evidence_complete`, no fatal, nothing deferred |
| Outage | **575 s** (record `outage-1796425607.txt`: `deadline: MET (production healthy 1225s before the deadline)`, result `verified`) |
| Restoration (window script) | healthy in 3 s, ExecStart identity `d1d79869788401f4` = T0 record, 1 GPU process belongs to `inkling2-rtx`, `/v1/models` answers |
| Restoration (independent, after the window) | service active, MainPID 768701; lease `/run/arcane-gpu/5090.lock` held by the main PID; `nvidia-smi --query-compute-apps` exit 0, one process (769214, `basalt-inkling2-ratfire-pool-0.5.7`, cgroup `system.slice/inkling2-rtx.service`); `/v1/models` lists `inkling-2-mini`; chat completion "What is 2+3?" answered `5`, `finish_reason: stop` |

Per-plan controller records (admission budget from the corrected controller; every plan was admitted with its full budget):

| # | Plan | Duration s | Card peak MiB | Host RSS peak MiB | Time left at admission s |
|---|---|---:|---:|---:|---:|
| 1 | cr-01-kv-nvfp4-smoke | 57.4 | 21,921 | 2,916 | 1,585.8 |
| 2 | cr-02-rollback-smoke | 39.7 | 21,799 | 2,916 | 1,528.4 |
| 3 | cr-03-baseline | 60.5 | 22,305 | 2,913 | 1,488.6 |
| 4 | cr-04-prefill-c256 | 60.6 | 22,305 | 2,794 | 1,428.0 |
| 5 | cr-04-prefill-c1024 | 51.2 | 22,259 | 3,196 | 1,367.4 |
| 6 | cr-05-nsys | 106.4 | 21,917 | | 1,316.1 |
| 7 | cr-04-prefill-c2048 | 51.2 | 22,259 | | 1,209.7 |
| 8 | cr-04-prefill-c4096 | 43.9 | 22,375 | | 1,158.4 |
| 9 | cr-04-prefill-c512 | 56.4 | 22,289 | | 1,114.5 |
| 10 | cr-06-prefill-c8192 | 37.6 | 22,261 | | 1,058.0 |

(Card peak in this table is the controller's 1 s poll; the steps' own 0.5 s samples below are slightly higher.) The 1,800 s ceiling, the 31,744 MiB and 48 GiB limits were never approached (max card 22,435 MiB, max RSS 3.2 GiB).

Authorizations (recorded by the agent on the owner's explicit instruction, note carrying manifest `d66f34d6`, archive `ebc4368f`, controller `d37f3add`) and their single-use consumptions, all in `docs/QUANTIZATION_EXECUTION_LEDGER.md` (the host ledger, which extends the committed one byte for byte):

| Plan | Authorization | Recorded (UTC) | Consumed (UTC) |
|---|---|---|---|
| cr-01-kv-nvfp4-smoke | `a3b2c5abfac648459fa7d7a835a95ff4` | 23:02:16 | 23:07:17 |
| cr-02-rollback-smoke | `7fd31824b4bd4101b88369c2b563608f` | 23:02:16 | 23:08:17 |
| cr-03-baseline | `44e31649ee5f44aea8466a8d069cde57` | 23:02:16 | 23:08:57 |
| cr-04-prefill-c256 | `01721873d6aa41ffba9d434f096a73fa` | 23:02:16 | 23:09:58 |
| cr-04-prefill-c1024 | `4cb8590ba7a94a5fab53c34d50a037ee` | 23:02:16 | 23:10:58 |
| cr-05-nsys | `0b77853b5ea04f76a82de508810f5578` | 23:02:16 | 23:11:51 |
| cr-04-prefill-c2048 | `b164dd8e258143ef87b51ccdf275ab2f` | 23:02:16 | 23:13:36 |
| cr-04-prefill-c4096 | `1d015d87def941ba9b111f3b55a8f55a` | 23:02:16 | 23:14:27 |
| cr-04-prefill-c512 | `65992c92a65645c2961a3a0cd8166653` | 23:02:16 | 23:15:11 |
| cr-06-prefill-c8192 | `eed9ca9cf93f425bbea6315e95cb0d8b` | 23:02:16 | 23:16:07 |

## 2. KV cache: FP16 versus NVFP4 (cr-01, cr-03, cr-04)
Engine allocation lines (`basalt load: kv cuda0 <bytes> <positions>` and `kv draft`), bytes:

| Context | `--kv` | Main KV | Draft (MTP) KV | MTP layer VRAM (incl. draft KV) |
|---:|---|---:|---:|---:|
| 8,192 | fp16 | 254,044,416 | | 279 MiB |
| 16,384 | fp16 | 434,514,176 | 35,671,456 | 298 MiB |
| 16,384 | nvfp4 | 193,342,464 | 11,554,272 | 275 MiB |
| 32,768 | fp16 | 795,453,696 | | 336 MiB |

* **FP16 main KV is exactly linear in three measurements:** 22,030 B per position (8K to 16K and 16K to 32K give the same slope to the byte) plus a fixed 73,574,656 B (70.2 MiB). The fixed part does not depend on context and is most likely the GDN recurrent and convolution state; the logs do not name it.
* **NVFP4 has one capacity point.** 193,342,464 B at 16,384 is 44.5% of FP16. If the fixed 70.2 MiB is unchanged by `--kv nvfp4` (not measured), the context-dependent part is 7,310 B per position, 33.2% of FP16's 22,030 B. That is consistent with 4-bit codes plus block scales, but it is a derived value from one point, not a fitted model.
* **Draft KV:** 2,177 B per position (FP16) and 705 B (NVFP4) at 16,384, assuming no fixed part (one point each). The MTP layer's VRAM figure moves by 23 MiB between the formats, matching the draft KV difference (24.1 MB).
* **Indexer allocation:** not reported separately by any log line. Whether the indexer's keys sit inside the `kv cuda0` figure is unmeasured.
* **Whole-card peak (0.5 s samples):** kv smoke 16K fp16 22,031 MiB, nvfp4 21,787 MiB: 244 MiB lower, against 253 MiB predicted by the KV lines (main 230 + draft 23). The 9 MiB residual is inside the sampling resolution and is not explained further.
* **Per-process:** the window had no other compute process; the card held 1,125 to 1,160 MiB before each engine started (desktop graphics contexts: Hyprland, quickshell, Xwayland), so the engine's own peak is the card figure minus about 1.13 GiB (for example 21,310 MiB at 32K fp16).
* **Expert residency:** all 10,240 expert slots (40 layers x 256) are resident in VRAM, 16.88 GiB, in every run; the automatic sizing (27.0 GiB free at fp16 16K, 27.25 GiB at nvfp4) was capped by the profile, not by memory. During prefill the prompt path borrows cache slots for its workspace (section 4) and streams the displaced experts by DMA; no expert was read from RAM or the SSD in decode.
* **Context-dependent whole-card growth (fp16, c256 sweep):** 21,729 / 21,921 / 22,305 MiB at 8K / 16K / 32K = 24,575 B per position, which matches main + draft KV (24,207 B) within 1.5%. So at these lengths nothing else grows measurably with context.
* **Output:** fp16 and nvfp4 KV give different greedy tokens from token 4 of 64 (same prompt). Both 64-token outputs are coherent continuations; quality is not evaluated here.
* **Prefill speed:** the first engine run of the window (`kv_fp16_16K`, 1,034 tok/s) is a first-use outlier: the same flags in `pf_16K_c256` later ran at 3,419 tok/s. Against that, nvfp4 KV prefill (3,174 tok/s) is 7% slower than fp16 at 16K c256; decode is equal (244.7 vs 243.7 tok/s, 64 tokens).

### Derived context pool (single card, current engine, all experts resident)
Fixed whole-card use at zero context, extrapolated from the fp16 fit: 21,537 MiB; free with the 1,024 MiB reserve kept: 10,046 MiB.

| KV format | Bytes per position (main + draft) | Basis | Positions in 10,046 MiB |
|---|---:|---|---:|
| fp16 | 24,207 (24,575 whole card) | 3 points, exact fit | about 430,000 |
| nvfp4 | about 8,015 | 1 point, fixed part assumed equal to fp16 | about 1,310,000 |

Unmeasured, and needed before this becomes a capacity claim: the NVFP4 fixed part (a second context length), the indexer cache, the prefill workspace at a chunk above 8,192, the serve-mode multi-sequence overheads (verify buffers and MTP state per sequence), and any allocation above 32K. Inkling's recorded shared pool is 1,081,296 positions; this estimate is the same order but not a like-for-like figure.

## 3. Forced rejection and rollback (cr-02)
`--spec-corrupt 3`, `--kv nvfp4`, 16K prompt, 64 new tokens, greedy, against `kv_nvfp4_16K` (same flags without corruption):

| | Rounds | Drafts accepted | Tokens per round | Accepted per round 0 / 1 / 2 / 3 | Decode tok/s |
|---|---:|---|---:|---|---:|
| no corruption | 34 | 30 of 41 (0.732) | 1.88 | 7 / 24 / 3 / 0 | 244.7 |
| forced (`--spec-corrupt 3`) | 42 | 23 of 46 (0.500) | 1.55 | 20 / 21 / 1 / 0 | 209.8 |

* **Rollback correctness:** the 64 generated token IDs are identical to the uncorrupted run (all 64). Thirteen extra zero-acceptance rounds (roughly every third round forced) were rolled back without changing a token.
* **Cost of rejection:** 8 extra rounds, 14% lower decode rate.
* **EOS:** no run reached an end-of-sequence token; every step ended at `--max-new`. EOS handling under speculation was not exercised by Campaign R.

## 4. Prefill: chunk size, MMQ versus native FP4 (cr-04, cr-06, cr-03)
Expert path per chunk follows the engine predicate `T >= 1024` (`prefill/experts.hpp:100`); a final partial chunk below 1,024 runs MMQ. Native FP4 dispatch evidence: the c1024 Nsight trace runs `basalt::prefill::fp4::gemm_kernel` (16,424 launches, 407 ms) with `prefill::fp4::quantize_kernel`, `plan_kernel` and `rebase_kernel`, where the c256 trace runs `mul_mat_q<ggml_type 40>` (NVFP4 MMQ). The grouped FP4 path prints no log line; the fused flat variant (chunks of 6,144 or more with a streaming source) printed `prompt experts on the fused flat NVFP4 kernels (GPU-grouped)` only in the c8192 run. Chunks 2048 and 4096 are FP4 by the predicate, not by a trace.

| Prompt | Chunk | Expert path | Tokens | Full chunks + final | Engine prefill ms | tok/s | tok/s excl. ~0.5 s first use | TTFT ms | Borrowed slots (GiB) | Card peak MiB | Output vs c256 |
|---|---:|---|---:|---|---:|---:|---:|---:|---|---:|---|
| 8K | 256 | MMQ | 7662 | 29 + 238 | 2495 | 3071 | 3841 | 5053 | 188 (0.31) | 21729 | reference |
| 8K | 512 | MMQ | 7662 | 14 + 494 | 1895 | 4044 | 5494 | 4496 | 234 (0.39) | 21713 | differs from token 20 |
| 8K | 1024 | FP4 grouped (traced at 16K) | 7662 | 7 + 494 (MMQ) | 1196 | 6404 | 11001 | 3930 | 329 (0.54) | 21699 | differs from token 20 |
| 8K | 2048 | FP4 grouped (predicate) | 7662 | 3 + 1518 | 1029 | 7448 | 14489 | 3711 | 477 (0.79) | 21683 | differs from token 17 |
| 16K | 256 | MMQ | 15798 | 61 + 182 | 4620 | 3419 | 3834 | 7080 | 189 (0.31) | 21921 | reference |
| 16K | 512 | MMQ | 15798 | 30 + 438 | 3404 | 4641 | 5440 | 5880 | 234 (0.39) | 21907 | identical |
| 16K | 1024 | FP4 grouped (traced) | 15798 | 15 + 438 (MMQ) | 1896 | 8334 | 11320 | 4399 | 329 (0.54) | 21891 | differs from token 4 |
| 16K | 2048 | FP4 grouped (predicate) | 15798 | 7 + 1462 | 1589 | 9941 | 14506 | 4170 | 477 (0.79) | 21999 | differs from token 17 |
| 16K | 4096 | FP4 grouped (predicate) | 15798 | 3 + 3510 | 1459 | 10825 | 16467 | 4222 | 666 (1.10) | 21877 | differs from token 4 |
| 32K | 256 | MMQ | 32249 | 125 + 249 | 8868 | 3636 | 3854 | 11299 | 191 (0.31) | 22305 | reference |
| 32K | 512 | MMQ | 32249 | 62 + 505 | 6402 | 5037 | 5464 | 8846 | 234 (0.39) | 22419 | identical |
| 32K | 1024 | FP4 grouped (predicate) | 32249 | 31 + 505 (MMQ) | 3297 | 9782 | 11531 | 5840 | 329 (0.54) | 22369 | identical |
| 32K | 2048 | FP4 grouped (predicate) | 32249 | 15 + 1529 | 3130 | 10304 | 12264 | 5713 | 477 (0.79) | 22387 | identical |
| 32K | 4096 | FP4 grouped (predicate) | 32249 | 7 + 3577 | 2446 | 13187 | 16576 | 5128 | 666 (1.10) | 22389 | identical |
| 32K | 8192 | FP4 fused flat (logged) | 32249 | 3 + 7673 | 2234 | 14434 | 18596 | 5376 | 1287 (2.12) | 22261 | identical |

Reading the table:
* **First use versus steady state.** Each step is a fresh engine process. Inside every traced prefill window the first ~470 ms contain 13 `cuLibraryLoadData` calls totalling 416 to 417 ms (lazy module loading) and 520 ms of large idle gaps. A linear fit of engine time against prompt length gives a 512 to 550 ms intercept at chunks 256, 512, 1024 and 4096 (110 ms at 2048, one outlier). The "excl." column subtracts a flat 500 ms; it is an estimate of steady-state prefill, not a measurement. TTFT minus engine prefill is a further 2.5 to 3.1 s (prompt upload, borrowed-slot refill, graph capture and the first verify window).
* **MMQ versus native FP4 at equal prompt length.** At 16K, MMQ c512 takes 3,404 ms and FP4 c1024 1,896 ms (1.8x); at 32K, 6,402 versus 3,297 ms (1.9x). Chunk size changes more than the expert path (per-chunk dense-weight dequantisation and launch counts also drop), so the kernel-only comparison is the trace: experts cost 2,354 ms of kernel time with MMQ at c256 (including 927 ms of `copy16_kernel` group gathers) against 434 ms of FP4 plus 55 ms of MMQ for the final 438-token chunk at c1024, about 4.8x less.
* **Workspace.** The prefill workspace grows with the chunk (borrowed cache slots 0.31 GiB at c256 to 2.12 GiB at c8192) but the card peak does not: the workspace is taken from the expert cache, whose displaced experts are streamed by DMA during prefill and refilled afterwards (82 ms at c8192, 12 ms at c256). Card peak varies by 0.7% across the sweep at a given length.
* **Decode after prefill** does not depend on the chunk (178 to 214 tok/s over 32 tokens, short-run noise); decode is measured in section 5.
* **Output.** Greedy output is identical across all chunks at 32K and differs at 8K and 16K from token 4, 17 or 20. Chunk 512 (MMQ like 256) also differs at 8K, so part of the divergence is chunk-boundary arithmetic, not the FP4 path alone. No quality judgement is made here.
* **Recommendation.** Not promoted on this evidence. A larger chunk (4096 or 8192) is the candidate: 2.6 to 4x faster prefill and 2.1 to 6 s lower TTFT at 32K, no card-peak growth, but up to 2.1 GiB of expert cache lent during prefill (which matters under concurrent decode) and greedy output changes at 8K and 16K that need a quality check (Campaign Q) before any default changes. The engine default without `--prefill` is `auto` up to 65,536, which would already take FP4; FIRST LIGHT's and these plans' `--prefill 256` was the limiting choice.

## 5. Decode and speculation, unprofiled (cr-03)
| Step | Context | New | Rounds | Acceptance | Tokens per round | Accepted per round 0/1/2/3 | MTP ms/round | Decode tok/s |
|---|---:|---:|---:|---:|---:|---|---:|---:|
| base_8K_a | 7,662 | 256 | 140 | 117/148 (0.791) | 1.84 | 32/102/3/3 | 0.592 | 283.8 |
| base_8K_b | 7,662 | 256 | 140 | 117/148 (0.791) | 1.84 | 32/102/3/3 | 0.584 | 284.9 |
| base_32K | 32,249 | 128 | 73 | 56/73 (0.767) | 1.77 | 19/52/2/0 | 0.635 | 258.0 |

The two 8K runs produced the same 256 tokens. Short runs report lower rates (32 new tokens: 178 to 214 tok/s; 64 new: 244 to 245) because the first rounds carry start-up cost; 256-token figures are the steady-state reference.

## 6. Nsight Systems breakdown (cr-05)
Traces: 16K prefill at c256 and c1024 (`--max-new 1`), and 8K decode with spec 2 (64 new). Attribution rules and the inferred rows are documented in `tools/wildfire/nsys_breakdown.py`. "Cumulative" sums kernel durations (overlapping streams count twice); "elapsed" splits each instant of the GPU timeline across the activities running then, so it adds up to the busy time.

### Prefill, 16K
| Category | c256 cumulative ms | c256 elapsed ms (% busy) | c1024 cumulative ms | c1024 elapsed ms (% busy) |
|---|---:|---:|---:|---:|
| Expert execution, MMQ (INT8 activations) | 2,354 | 2,261 (56.9%) | 55 | 51 (3.8%) |
| Expert execution, native NVFP4 | | | 434 | 335 (24.7%) |
| Expert streaming, host to device DMA | 613 | 415 (10.4%) | 305 | 162 (11.9%) |
| Dense weight dequant per chunk (Q6_K to FP16) | 226 | 205 (5.2%) | 59 | 49 (3.6%) |
| Hyper-connections | 241 | 193 (4.9%) | 150 | 118 (8.6%) |
| GDN projections (inferred) | 212 | 188 (4.7%) | 170 | 146 (10.7%) |
| Device-to-host copies | 191 | 146 (3.7%) | 188 | 129 (9.5%) |
| Sparse attention | 140 | 140 (3.5%) | 124 | 124 (9.1%) |
| Router and shared expert (inferred) | 99 | 92 (2.3%) | 57 | 53 (3.9%) |
| GDN recurrence | 90 | 88 (2.2%) | 72 | 72 (5.3%) |
| Attention projections (inferred) | 67 | 60 (1.5%) | 53 | 42 (3.1%) |
| Expert routing and combine | 44 | 35 (0.9%) | 29 | 18 (1.4%) |
| Indexer scoring | 19 | 19 (0.5%) | 19 | 18 (1.3%) |
| Top-K selection | 12 | 11 (0.3%) | 11 | 11 (0.8%) |
| PLE transfers, lookup and projections | 11 | 10 (0.3%) | 9 | 6 (0.5%) |
| Output head | 0 | 0 | 0 | 0 |
| Norms, residual, memsets, other | 152 | 104 (2.6%) | 30 | 19 (1.4%) |
| **Busy / idle / window** | | 3,976 / 1,336 / 5,312 | | 1,360 / 623 / 1,983 |

* **Overlap:** cumulative kernel plus copy time is 1.13x the busy time at c256 and 1.30x at c1024 (DMA overlapped with compute).
* **GPU idle:** 25% of the c256 window and 31% of c1024. Of that, 520 ms is the first-use module loading at the start; the rest is spread over gaps above 100 µs (692 ms in 428 gaps at c256, 597 ms in 77 gaps at c1024).
* **CPU synchronization:** `cudaStreamSynchronize` 2,666 calls / 349 ms (c256) and 688 calls / 769 ms (c1024) of host blocking.
* **Unexplained:** 4.82 GiB of device-to-host copies per 16K prefill at both chunk sizes, one copy per chunk per layer (2,480 at c256 = 62 x 40; 640 at c1024 = 16 x 40), about 7.8 KB per token per layer. It costs 3.7 to 9.5% of prefill busy time. Its purpose is not identified from the logs.
* **Output head and PLE** are negligible in prefill (one head call; PLE rows are 0.4 MiB of copies).

### Decode, 8K, spec 2 (verify window up to 4 tokens)
Decode window 344.7 ms (35 rounds), busy 200.7 ms, idle 144.0 ms; 134 ms of that idle is in 60 gaps above 100 µs, mostly in the first rounds (gaps of 43, 21, 20 and 19 ms). Steady state: round period median 6,216 µs (p10 5,974, p90 9,681; mean 8,192 including start-up). At 1.86 tokens per round the median round is 299 tok/s, consistent with the unprofiled 256-token rate (284 tok/s, 6.44 ms per round on average).

| Category (decode window) | Cumulative ms | Elapsed ms | % of busy |
|---|---:|---:|---:|
| Hyper-connections | 59.7 | 59.7 | 29.8% |
| Expert execution (decode grouped, DP4A on q8_1 activations) | 37.1 | 29.6 | 14.7% |
| GDN projections (inferred) | 25.1 | 25.0 | 12.5% |
| MTP drafting (draft graph) | 20.0 | 14.2 | 7.1% |
| GDN recurrence | 12.6 | 12.5 | 6.2% |
| Router and shared expert (inferred) | 20.4 | 11.7 | 5.8% |
| Output head (Q8_0, 248,320 rows) | 11.0 | 11.0 | 5.5% |
| Attention projections (inferred) | 13.6 | 10.9 | 5.4% |
| State commit and rollback | 11.4 | 6.6 | 3.3% |
| Sparse attention | 12.3 | 4.8 | 2.4% |
| Expert routing and combine | 6.5 | 4.2 | 2.1% |
| Attention prep (RoPE, KV append) | 3.1 | 3.1 | 1.6% |
| Top-K selection | 2.7 | 1.0 | 0.5% |
| Indexer scoring | 0.9 | 0.8 | 0.4% |
| PLE transfers, lookup and projections | 1.1 | 1.0 | 0.5% |
| Norms, residual, sampling, copies, other | 5.4 | 4.6 | 2.3% |

CPU synchronization in decode: `cudaStreamSynchronize` 264 calls, 185 ms of host blocking (the host waits for each round's accepted tokens).

### Representative speculative round (median period, 6,221 µs)
| Interval (from the verify window's first kernel) | µs | What runs |
|---|---:|---|
| 0 to 5,173 | 5,173 | verify window graph, 1,316 kernels on two streams (busy 5,034). Per layer: hyper-connection (hc8 norm/down/up), GDN in-projection (`dense_tc_tile`), GDN conv and gates, recurrence step, out-projection (`dense_tc_one`), router GEMV, shared expert on the side stream, routed experts (`native_gu_multi`, `native_down_multi`), combine; attention layers add RoPE, indexer block scores, block top-K, `attn_chunk_v2`/`attn_merge_v2`; PLE windows on their layers; the window ends with the output head (324 µs) and greedy sampling (4 µs) |
| | | of the window's cumulative kernel time: hyper-connections 28.2%, routed experts 16.9%, GDN projections 12.1%, router and shared expert 9.5%, attention projections 6.1%, GDN recurrence 5.7%, sparse attention 5.7%, output head 5.5% |
| 5,173 to 5,325 | 152 | GPU idle (host reads the accepted count and launches the next graphs) |
| 5,325 to 5,645 | 319 | state commit graph (`gdn_commit_layers_dyn_kernel` 341 µs of it), overlapped with |
| 5,357 to 5,907 | 550 | MTP draft graph, 63 kernels |
| 5,907 to 6,221 | 314 | GPU idle before the next verify window (its graph launch API call precedes its first kernel by 481 µs) |

So per round about 83% is the verify window, 9% MTP drafting (with the commit hidden under it) and 7.5% GPU idle at the round boundary.

### Profiled versus unprofiled
| Measurement | Unprofiled | Under nsys | Difference |
|---|---:|---:|---:|
| 16K prefill c256, engine ms | 4,620 | 5,313 | +15% |
| 16K prefill c1024, engine ms | 1,896 | 1,983 | +4.6% |
| 8K decode round | 6.44 ms mean over 140 rounds (256 tokens) | 6.22 ms median, 8.19 ms mean over 35 rounds (64 tokens) | median within 4% |

The c256 prefill pays more profiler overhead because it launches 789,302 kernels in the window against 93,819 at c1024.

## 7. Comparison with Inkling (directional only)
| Metric | Inkling production (recorded) | FOXFIRE Qwen4, Campaign R | Comparable? |
|---|---:|---:|---|
| Single-stream coding decode | 412 tok/s | 284 tok/s (8K prompt, 256 tokens, greedy, spec 2, generate mode) | no: different model, serving mode, prompts and lengths |
| Six-stream aggregate | 629 tok/s | not measured (generate mode only) | no |
| Mixed aggregate | 494 tok/s | not measured | no |
| Cold prefill | 12,123 tok/s at about 39K | 14,434 tok/s at 32K, chunk 8192, fresh process (about 18,600 excluding first use) | no: different length, process state and model |
| Shared context pool | 1,081,296 positions | about 430,000 fp16 / about 1,310,000 nvfp4 (derived, section 2) | no: derived, single sequence, unmeasured components |

FOXFIRE's promotion criterion remains validated agent tasks per GPU-hour; nothing here measures it.

## 8. Measured optimization ranking
Ranked by measured share of time on the paths that matter (decode for agent turns, prefill for long-context first tokens), with the evidence and what changes it:

1. **Prefill chunk size (configuration, no engine change).** 1.8 to 4x prefill and 2 to 6 s TTFT at 16K to 32K by moving from `--prefill 256` to 1024 to 8192 (section 4). Needs a quality check because greedy output changes at 8K and 16K, and a concurrency check because of up to 2.1 GiB of lent expert cache.
2. **Decode hyper-connections: 28 to 30% of decode busy time**, about 1.66 ms of each 5.2 ms verify window (`hc8_down`, `hc8_up`, `hc8_norm`: 243 launches per window, 81 of each). Largest single decode target; Nsight Compute first.
3. **Decode routed experts plus router and shared expert: about 26% of the verify window** (`native_gu_multi`, `native_down_multi`, `native_mmvq_multi`, `bf16_f32_mmvf_multi`).
4. **GDN projections and recurrence: about 18% of the verify window** (`dense_tc_tile`, `dense_tc_one`, `gdn_ab_multi`, `gdn_step_norm_multi`).
5. **Round-boundary idle and commit: about 7.5% idle plus a 341 µs commit kernel per round.** Overlapping the next verify launch with the draft, or shortening `gdn_commit_layers_dyn`, recovers part of 0.47 ms per 6.2 ms round.
6. **Output head: 324 µs per verify window (5.5%)**, one Q8_0 GEMV over 248,320 rows.
7. **Prefill at c1024 and above:** FP4 expert GEMMs 25%, expert streaming 12%, GDN projections 11%, sparse attention 9%, the unexplained device-to-host copies 9.5%, and 31% GPU idle (first-use loading plus host synchronization). The MMQ `copy16_kernel` gather (26% of c256 kernel time) disappears once chunks are at least 1,024.
8. **Speculation acceptance:** 1.84 tokens per 4-token window at 8K. Forced rejection costs 14% (section 3). The value of speculation itself needs the no-speculation control (Campaign O).

## 9. Campaign O preparation (CPU side; not authorized for GPU)
Recalibrated step timing model from R's measurements (fresh process per step, chunk 256 MMQ as the slowest prefill):

| Term | Campaign R assumption | Measured in R | Proposed for O |
|---|---|---|---|
| Load, first use and exit per step (outside prefill and decode) | 25 s expected, 90 s worst | 4.6 to 5.5 s in all 21 plain steps; the window's first step was slow inside prefill (cold, 15.3 s for 16K), not at load | expected 8 s, worst 45 s |
| Prefill rate | 2,000 tok/s expected, 500 worst | 3,071 to 3,636 (c256) up to 14,434 (c8192) | expected prompt / 3,000, worst prompt / 1,000 |
| Decode rate | 200 expected, 20 worst | 258 to 285 (spec 2), 210 forced rejection | expected new / 200, worst new / 50 |
| nsys step | worst case of the plain step | 14.5 to 36.5 s (export included) against 6.4 to 9.5 s unprofiled | 3x the plain step + 30 s export |
| Plan freeze | 60 s budget | 27 s measured earlier; plan durations 37 to 106 s including it | 60 s budget kept |

With these terms the R steps' worst cases would have been about half of their timeouts (for example 78 s instead of 160 s for a 32K sweep step), with at least 3x headroom over every measured step; the tightest is the window's first, cold step (20.4 s against 62 s).

Priority for Campaign O, reordered from the directive's list only where R's measurements justify it:
1. CUDA 13.3 versus 13.5 ABBA (unchanged).
2. MTP speculation controls, including a no-speculation baseline (unchanged; R shows 1.84 tokens per round and a 14% cost of forced rejection, but no control).
3. **Targeted Nsight Compute, moved ahead of the FP4 benchmark.** Kernels, from the measured ranking: `hc8_down_kernel`, `hc8_up_kernel`, `native_gu_multi_kernel`, `native_down_multi_kernel`, `dense_tc_tile_kernel`, `native_small_q80_kernel` (head), `gdn_commit_layers_dyn_kernel` for decode; `basalt::prefill::fp4::gemm_kernel`, `prompt_attn_warp_kernel` and `mul_mat_q` with `copy16_kernel` for prefill.
4. Real end-to-end FP4 expert benchmark. Moved down because R shows native FP4 already dispatches at chunks of 1,024 and more, and expert GEMMs are 25% of prefill there while decode experts (DP4A path) are 17% of the verify window. The benchmark is still required, and still not implemented: it is new CUDA work against the Basalt libraries (status: `docs/COMBUSTION_STATUS.md` blocker 2), as is the prefill routing-occupancy instrumentation (blocker 3).
