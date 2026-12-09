# PHOTON results: NVFP4 KV prefill attention

Branch `photon` (from phoenix `ccfd516`). Engines: U7 = Basalt `a8c99e072946458da9744423202cb2d3795cefa9` + `series.up07-r0d`; PHOTON-0 = U7 + patch 0060. All builds are CUDA 13.5 `mkCandidate` (`120-real`).


## 0. Status and answer

**PHOTON-0 (upstream's merged v3 NVFP4 prompt kernel, `prompt_attn_warp_kernel<KV3_NVFP4,GATE>`) removes the whole NVFP4 prefill attention penalty on R0M-KV. PHOTON-A, B and C were not built because nothing is left for them to recover.**

- Engine level, same session, R0M-KV, experts resident (10,240 slots), `--prefill 16384` (real chunks are 11,264 tokens), warm repetition, engine tok/s. "INT8" is the U7 engine with `--kv int8`:

| Prompt | U7 NVFP4 (v2 kernel) | U7 INT8 | PHOTON-0 NVFP4 | PHOTON-0 / INT8 | U7 NVFP4 / INT8 |
|---|---|---|---|---|---|
| 16K | 23,421 | 34,526 | **35,633** | 103.2% | 67.8% |
| 32K | 23,368 | 34,142 | **36,142** | 105.9% | 68.4% |
| 64K | 23,107 | 33,192 | **35,720** | 107.6% | 69.6% |
| 128K | 22,619 | 32,013 | **34,563** | 108.0% | 70.7% |

  Raw: `results/photon/raw/S2/{v2,v3}-{nvfp4,int8}.json` (rep 1 within 1.5% of rep 2). The 90% and 95% objectives are met at every depth. The absolute targets (26,730 / 28,215 tok/s, derived from AFTERBURNER's 29,700) are also exceeded, but this session's absolute rates are higher than AFTERBURNER's (INT8 32K here 34,142 vs 29,700 there; different session conditions, not separated). The same-session ratio is the valid comparison. The PHOTON-0 INT8 build (`v3-int8`) matches U7 INT8 within 0.5%, so the patch does not touch INT8.
- Nsight Systems, 32K, per request (the trace holds two requests; halved): U7 NVFP4 `prompt_attn_kernel<5>` 654.2 ms in 30 launches (21.8 ms each); PHOTON-0 `prompt_attn_warp_kernel<2,true>` 162.8 ms in 30 launches (5.43 ms each); U7 INT8 `split_d_kernel` + `union_attn_kernel` 291.0 ms (same session; AFTERBURNER measured 271.8). Excess by kernel time 654.2 - 291.0 = 363.2 ms; PHOTON-0 recovers 491.4 ms = **135%** (it is 128 ms faster than the INT8 kernels). The 50% milestone (181.6 ms) is passed by a wide margin. The dispatch is confirmed from the trace: PHOTON-0 launches only `prompt_attn_warp_kernel<2,true>` (KIND 2 = NVFP4, GATE); `prompt_attn_kernel<5>` is gone. The separate `fwht256_kernel` (15.0 ms per request) and `gate_attn_kernel` (9.3 ms) of U7 are fused (0.7 ms of FWHT remains for the KV append).
- Microbenchmark on real captured R0M-KV data (section 4.1): 22.7 ms v2, 5.12 ms v3, 5.93 to 6.05 ms INT8 split-D/union per 11,264-query chunk.
- Memory: no additional allocation. The engine arena is identical for U7 and PHOTON-0 (5,835 MiB NVFP4, 6,459 MiB INT8), free VRAM after load 9,368 / 9,360 MiB, 10,240 expert slots in all four runs (no displacement).
- Not done: the six-agent concurrent check (section 8), snapshot-restore and speculative-rollback runs, 64K retrieval, a teacher-forced quality comparison. Reasons are in sections 7 and 8.

Sessions on esnixi (each under the exclusive `flock /run/foxfire-gpu.lock`; every one ended with `inkling2-rtx` active, ExecStart identity `d1d79869788401f4`, `/v1/models` OK and power limit 575 W unchanged): S1 and an early S3/S4 attempt stopped at command errors in my own command files (no GPU work lost, restore verified each time); S2 engine A/B, S3 parity and INT8 trace, S4 numerics and synthetic sweep, S5 capture, captured microbenchmark, nsys and ncu. Logs: `results/photon/raw/S*/session-S*.log`.


## 1. Upstream revisions (step 1)

Clone: `.agents/tasks/foxfire-ascension/gridlock-hawkeye/src/basalt`, fetched fresh. `origin/main` = `f88eaabe067a9c7dd5ce01b774a41c36ec91318f`.
(The planner saw `b22da876`; main moved.) Repo: github.com/jesdga95/basalt. PR data from `gh pr view` (API) and `git fetch origin pull/N/head`.

| Item | State | Head / merge (full SHA) | Prompt attention? |
|---|---|---|---|
| #1494 (closed, superseded by #1759) | CLOSED | head `5d2eff8b936f4ceb9051a7509d0b22416dcccdc9`; commits `99089a752caa9320b6a8fc74719126ae15d724c8` (v3 prompt kernel), `c87dab2064aac4488c5564b09a536f74a8163c44` (rotate q/out + gate in epilogue) | Yes. Origin of the v3 NVFP4 prompt kernel. |
| #1759 | MERGED 2026-12-08T05:05:48Z | head `e974d7def12ad049f14a5ef7eabc3505da2b9e16`, merge `4fe122069c4c697466c538af892dd300a8d5ba68`. Commits `cb5577e26bee35ebcf71bca882fd6b57fe675390` (batch windows), `a568c0a80bb65ecaa701517cefbba07ba22f6476` (v3 warp kernel), `594581363ed2484e9a3df4194fc1925a494b58d9` (fwht256_regs), `3aa1e97a7b1f9e119e1cee80cdaf0f67962d79b7` (rotate+gate epilogue), `e974d7def...` docs | Yes. On main as `c75c73c0aabff9fa79b190cbe0c1872b67a381a5` and `663864712f0d83df83a899a9534db078c36bcfc5` (both ancestors of origin/main; both NOT ancestors of a8c99e07 or 6795fe05). |
| #1765 | OPEN (not merged) | API head `aca9a3f9a299d3def8edac0a5be2aac5fc759788`; fetched `pull/1765/head` = `b4a2520509a04171d90fb5d1b3a238b6d7f10025` (rebased since). Its own 4 commits: `892d9d2c3e9eeb46cf6e2efe2cf34ed61b1c6520` (uint4 register-pipeline gather), `285fdf2ea413b8e724b58e28474e26ce2bb23e86` (S.s transposed), `a8328058f154e5b9625e3a631958f2542d02e92b` (q4_0 joins), `b4a2520509a04171d90fb5d1b3a238b6d7f10025` (static_asserts). Stacked on #1740 (nvfp4-direct, unrotated NVFP4 KV), #1739, #1735. | Yes, but it optimizes the **v2-style `prompt_attn_kernel<5,GATE>`** of the nvfp4-direct stack. Only file touched: `qsa_prompt_attn_body.inc` (+77/-41). origin/main replaced `<5>` with the v3 warp kernel (grep: no `KV_MODE == 5` on main), so #1765 does not apply to main. It is a competing, parallel design (author jesdga95) to #1759 (author poakes28). |
| #1554 | OPEN | head `487cf0675dc5257ebf1783cd2565cb310afd4fa3` (local patch 0031 is `3b15fe1e26df324855b42d4302468be8c2bb3566`+tests; API head earlier `e6fc146804bb546174a8ff097daca7d091e25bf9`/`12188917f1fd661dd59e5cf9653580fc773e1998`) | **No.** Files: `qsa_dec_attn*`, `qsa_seg*`, `fwht256.cuh`, `kv_batch`, `batch_sessions`, `record_qsa`, mtp `forward.cpp`: all decode/batch-window. `git diff --name-only <merge-base> pr/1554` lists no file with `prompt` in its name; the body mentions the prompt path only as unchanged and cites no prompt-attention number. Not applicable to the PHOTON gap. |

### Numerical evidence quoted by the authors (author-reported, not ours)
- #1494 body (RTX PRO 4500, 200 W, CUDA 13.2): `qsa_prompt_attn_parity 200000 2048`, per 2,048-query chunk: NVFP4 v3 1,852 us vs int8 1,975 us. `basalt-bench` pp16384 `--kv nvfp4`: 2,244/2,266 ms before, 1,580/1,586 ms after; int8 1,600 -> 1,594 ms ("equals int8's"). Parity: PASS at 1,500/8K/32K/200K; NVFP4 v3 vs FP64 at 200K: 2.4e-3 abs on output scale 4.45. Quality: NVFP4 KLD 0.08375 -> 0.08356 (paired -0.0002 +/- 0.0004). REG <= 254, STACK 0.
- #1759 body (RTX 5090 Laptop 24 GB): 34K prefill 16,626 (nvfp4) vs 14,383 (int8 + kv-resident) tok/s. Not comparable to ours (int8 arm was streamed-expert there).
- #1765 body (GB10): nvfp4-direct 15.94 -> 14.12 ms/chunk (-11.4%) at ctx 32768/2048 queries; int8 control 3.62 ms. Its stated cause of the NVFP4 gap on the v2-style kernel: gather and smem bank conflicts, "neither mma nor bandwidth". "int8 warp kernel's 3.4 ms remains the structural floor". Value-identical to the old kernel (fp32 scores bit for bit).
- All of the above are single-kernel or bench numbers on other hardware. None uses the split-D/union path as the INT8 reference; our INT8 reference (`split_d` + `union_attn`, 271.8 ms) is a different and faster algorithm than upstream's int8 warp kernel.

### Consequences for PHOTON
1. Smallest candidate = PHOTON-0: v3 (c75c73c0 + 66386471) onto the U7 tree. Upstream reports v3 NVFP4 ~ int8 warp kernel speed. Our INT8 reference is split-D/union, which beats the int8 warp kernel in our traces, so PHOTON-0 may recover only part of the gap. Unmeasured.
2. #1765 is applicable only as an idea for the v2 kernel (gather pipeline, transposed S.s). Not a candidate on top of v3.
3. #1554 is decode-only; excluded.
4. Decode-attention optimizations (aa43bf1e "fp4 KV decode reads through half2 pairs", #1554) were not assumed to affect prompt attention.



## 2. Source comparison (step 2)

Revisions: **U7** = `a8c99e072946458da9744423202cb2d3795cefa9` (also the UPSTREAM-REF `6795fe05ec4bf0ac13de9975bd982f57c719cc45` has the same `KV_MODE==5`); **MAIN** = `f88eaabe067a9c7dd5ce01b774a41c36ec91318f`. Paths under `src/models/qwen4exp/` of the upstream clone. Line numbers are from `git show <rev>:<path>`.

### Meaning of `prompt_attn_kernel<5>` and dispatch (U7)
- `template <int KV_MODE> __global__ prompt_attn_kernel` is `kernels/qsa_prompt_attn_body.inc:66`. `KV_MODE`: 3 = K8V4 hybrid, 4 = Q4_0 (scale per 32), **5 = NVFP4** (scale per 16, E4M3), 7 = K8V5 (`:44-50`, `:121/150/187`). Comments `:36-41`. INT8 and FP16 are `prompt_attn_warp_kernel<F16,GATE>` (`:528`), not this template.
- `Smem<5>` (`:44-63`): int8 K and V tiles `[CH][HD+16]`, float scales `ks/vs[CH][HD/16]`, `s[16][CH+1]`, CH = 32 cells per chunk. Grid `(n_q, n_head_kv)`, 128 threads, one CTA = **one query x one KV head (8 q heads, padded to a 16-row MMA)** (`:66-82`, `launch<>` `:918-950`).
- Selection of `<5>` (`:964`): `qsa_prompt_attn_batch`, `pools.k_q4 != nullptr`, then `pools.kv_fp4 ? launch<5> : launch<4>`.
- Engine path (`prefill/qsa.cpp`, U7): `:93-95` for `kv_rot` K and V are `fwht256_inplace_cuda`-rotated before `kv_append_q4(..., st.kv_fp4)`; `:116` q rotated; `:263` `rows_i8` needs `!st.kv_rot && !st.kv_hybrid`; `:267-272` the `gated` union and gated-warp branches also need `!st.kv_rot && !st.kv_hybrid`; so for NVFP4 neither runs. `:274` falls to `qsa_prompt_attn_batch` (`launch<5>`), then `:281` `fwht256_inplace_cuda(m.attn)` and `gate_attn` as separate kernels.
- Why INT8 gets split-D/union and NVFP4 does not: (1) `qsa.cpp:263,268` `!kv_rot` (NVFP4 sets `kv_rot`); (2) even if reached, `kernels/qsa_prompt_union.cu:938` `if (pools.k_q80 || pools.k_q4 || pools.v_q4 || pools.v_q51) return false;` and `qsa_prompt_attn_gated` (`body.inc:~985`) `if (pools.k_q80 || pools.k_q4 || pools.v_q4) return false;`. The union/split-D loaders handle only int8 + fp16 scale per 64 (`:291-292` `k_scale/v_scale`, `:365-375` `codes - bias` * fp16 scale) or fp16 pools. The reason is capability, not a measured decision.

### Comparison table

| Aspect | `prompt_attn_kernel<5>` (U7) | `split_d_kernel` / `union_attn_kernel` (U7, `qsa_prompt_union.cu`) | `prompt_attn_warp_kernel<KV3_NVFP4,GATE>` (MAIN) |
|---|---|---|---|
| Work unit | 1 query x 1 KV head per CTA, 128 thr (`body.inc:66`) | union: 8 queries x 8 heads per KV head per CTA, 256 thr, `__launch_bounds__(256,1)` (`:244`); split-D: `n_q x 1 x n_kv_head`, 256 thr, `(256,2)` (`:566`); `UQ=8`, `ULIMIT=1280` blocks (`:27-32`) | warp-owned 16-row MMA tiles, `(THREADS,2)` (`:574`), `PASSES = 4` for NVFP4 (`:427`) |
| Selected-block reuse | none: each query re-reads its own `cap` ids (`ids += qi*cap`, `:75`); no cross-query dedup | union: one gather of a block per 8 queries (union kernel `:131`), masked per query; split-D for tiles whose union > ULIMIT | per query list as U7 (no union) |
| K/V loader | scalar: per 18-byte `block_q4_0` `__ldg` of `d` and 16 `qs` bytes, LUT `kE2M1x2[q&15]` to int8 (`:121-148`), writes to smem; synchronous, `__syncthreads` per 32-cell chunk | `cp.async.cg` 16 B (`:88`), `ldmatrix`(`:99-107`), `cp_commit` then `cp_wait0` (`wait_group 0`) before use, for int8 and fp16 | raw 144 B NVFP4 rows by `cp.async` (`issue_nvfp4_raw`, `:762,767`), `NVFP4_TILE_BYTES` = 2,304 raw + 512 scale |
| Bytes/cell/head | 144 (128 nibble + 16 E4M3) read, **256 B int8 + 16x4 B float scales written to smem** per K and V | 256 int8 + 8 B (4 fp16 scales) | 144 read, decoded in registers |
| Scale handling | E4M3 per 16 via `kv4_e4m3_value`, *0.5, kept as float, applied to scores/PV in FP32 (`:131-146`, `:378-` `S.vs*vup`) | fp16 per 64 (`s.c.scales[row*4+d/64]`), applied by `__hmul2` at dequant (`:365-380`) | E4M3 decoded to FP16 scales (`decode_nvfp4_scales`, `:812,970`); K scale folded into the B fragment ("code x scale is exact in FP16"); V scale applied in the p.v loop (`:1010-1021`) |
| Dequant | E2M1 x2 -> exact int8 in [-12,12] via LUT (byte loop, 32 stores of 1 B) | n/a (int8 only) | `cvt.rn.f16x2.e2m1x2` (sm_120a), fp4_cvt.cuh |
| MMA | `mma16816` with q hi+lo FP16 split (two MMAs per k-slice, `:36-38` of body at `:354+`) | `mma.m16n8k16 f32.f16.f16` single (`:111-112,418,484`) | FP16 `mma.m16n8k16`, two accumulator chains |
| Rotation (FWHT-256) | outside: `fwht256_inplace_cuda` on q (qsa.cpp:116), K/V (`:93-95`), attn (`:281`) = separate kernel launches, `fwht256_kernel` 14.3 ms in TDN | none (INT8 not rotated) | in kernel: `fwht256_regs` for q (staging) and output (epilogue), `ROT = KIND==KV3_NVFP4 && GATE` (`:599`) |
| Output gate | separate `gate_attn` kernel | fused to INT8 plane rows (`rows_i8`) | fused (`GATE`) |
| Indexer scoring/selection | `native_qsa_indexer*` (before attention, `qsa.cpp:~120-255`) | same (shared, equal across formats; ~35 ms of the 306.7 ms TD figure) | same |

Not yet measured (these are hypotheses to test in the microbenchmark, per directive section 6): the share of the 24 ms/launch spent in the byte-wise gather, the `__syncthreads` per 32-cell chunk, the repeated reads across queries, and the separate fwht256/gate launches. No bandwidth claim is made here.


Two corrections to the plan's assumptions, found while building the harness:
- `qsa_real_shapes()` is Flash-Next's geometry (24 heads). Qwen4-35B-A3B is 16 query heads over 2 KV heads (`shape.hpp` `kA3b`: heads 16, head_dim 256), so the union kernel's `n_head == 8 * n_head_kv` check holds. The bench sets `active_shape_index_ref() = kA3bShape` and `n_head = 16`.
- The selection holds **cell** ids (`idx_block` = 4 cells, `page_size` = 4, width `min(n_kv, 2048 + 3)` = 2,051), not block ids.


## 3. PHOTON-0 build (step 3)

PHOTON-0 = three upstream commits applied in order to U7: `3915e4ddb889bc8acb9bae5eee657f3b6585017a` (FWHT-256 butterflies as a device function; needed by the next two, it is the clone's copy of #1759's `594581363`), `c75c73c0aabff9fa79b190cbe0c1872b67a381a5`, `663864712f0d83df83a899a9534db078c36bcfc5`. All three cherry-pick onto `a8c99e07` without conflict. Net patch: `patches/basalt/0060-qwen4exp-nvfp4-prompt-attn-v3-c75c73c0-66386471.patch` (10 files, +617/-193), series `patches/basalt/series.photon-v3` (series.up07-r0d + 0060). It applies with `patch -p1` after the r0d series.

| Attr | Store path | Host | Build s |
|---|---|---|---|
| `basalt-photon-v3` | `/nix/store/hpm5gfgrsxnja2b5m620g2s0knmkyykb-basalt-qwen4-photon-v3-0.7.0` | gremlin-2 | 1,052.6 |
| `basalt-photon-v3-cpu-tests` | `/nix/store/bgr3ffim37ii36w6mfmnm8l4mhck5bvz-basalt-qwen4-photon-v3-cpu-tests-0.7.0` | gremlin-3 | 1,331.8 |

- `bin/basalt` sha256 `a07e25762e9a752dbb1fd331ceceb391fbc6d38596d490faf3974feffccdc323`.
- CPU tests: `100% tests passed out of 117` (build log, `ctestExclude = platform_cpu_test|model_layering|pdl_order` as for the other candidates). The GPU parity program `qsa_prompt_attn_parity` (extended by c75c73c0/66386471) is built in the bench outputs but **not run**.
- `cuobjdump -res-usage` (CUDA 13.5): `prompt_attn_warp_kernel<KIND=2 (NVFP4),GATE=0/1>` REG 246 / 248, STACK 0, LOCAL 0, in an `sm_120a` cubin (ELF 59 of the 11 `sm_120a` cubins; the other 105 are `sm_120`). Raw: `results/photon/raw/build/v3-res-usage.txt`.
- GC roots (`gcroots.sh`, 30 days): `photon-v3` on gremlin-2 and gremlin-3.

Kernel resource usage, same CUDA 13.5 build flags (static registers; dynamic shared memory is not in this column):

| Kernel | Where | REG | STACK | threads, blocks/SM bound |
|---|---|---|---|---|
| `prompt_attn_kernel<5>` (v2 NVFP4) | U7 | 69 | 16 | 128 thr, 1 query x 1 KV head per CTA (`launch_bounds(128)`) |
| `prompt_attn_warp_kernel<NVFP4>` (v3) | PHOTON-0 | 246-248 | 0 | `launch_bounds(THREADS,2)` |
| `split_d_kernel` (INT8) | U7 and PHOTON-0 | 128 | 0-16 | 256 thr, `(256,2)` |
| `union_attn_kernel` (INT8) | U7 and PHOTON-0 | 234-252 | 0 | 256 thr, `(256,1)` |


## 4. Microbenchmark and attribution

`photon_attn_bench` (`tools/photon/photon_attn_bench.cpp`, shipped as engine patch 0061 so it links the engine's kernels unmodified; `tools/photon/make_bench_patch.sh` regenerates the patch). One program built twice: `series.photon-bench-v2` (U7 v2 kernel) and `series.photon-bench-v3` (PHOTON-0); both include the capture hook (patch 0062, `BASALT_PHOTON_DUMP`, env-gated, off by default). Geometry: 16 heads, 2 KV heads, head_dim 256, page 4, 2,051-cell selections. Arms on identical stored values: `nvfp4_batch` (`qsa_prompt_attn_batch`), `nvfp4_gated` (v3 only), `int8_union` (`qsa_prompt_attn_union`, the INT8 split-D/union path, on the same NVFP4 values re-quantized to int8 + fp16 scale per 64).

Bench builds (outputs also carry `bin/basalt`): v2 `/nix/store/a0940zf3654dj9fkxin7x61vc8kw3ai9-basalt-qwen4-photon-bench-v2-0.7.0`, v3 `/nix/store/qc2rpws30f2dxldfgpyp7awh296wqyfl-basalt-qwen4-photon-bench-v3-0.7.0` (GC roots on two gremlins each; closures imported on esnixi, store paths only). The S2 engine A/B used the previous v3 build (`2l05xqmr...`), which differs from the current one only by the capture hook's log line.

### 4.1 Captured R0M-KV data (S5)

Real q, selected ids, page table and NVFP4 K/V pool bytes of QSA layers 3 and 9 at chunk 2 (p0 = 11,264, T = 11,264, history 11,264, ctx 22,528), from a 32K R0M-KV prefill (`kv_source=captured-r0mkv`). ms per launch, 10 repetitions:

| Layer | v2 `launch<5>` | v3 batch | v3 gated | INT8 split-D/union (same values) |
|---|---|---|---|---|
| 3 | 22.71 | 5.12 | 5.28 (timing only, q not unrotated) | 5.93 to 6.05 |
| 9 | 22.77 | 5.14 | 5.37 (timing only) | 5.96 to 6.03 |

Excess (v2 - INT8) = 16.7 to 16.8 ms; v3 recovers 17.6 ms = 105%. nsys of the same program (3 reps, layer 3): v2 22.89 ms; v3 5.30 (non-gated) and 5.45 (gated); INT8 4.33 (split-D) + 1.44 (union) = 5.77 ms.

Selection statistics from the captured ids (per 8-query tile): 16,408 cell reads, 1,424 (layer 3) / 1,465 (layer 9) unique 4-cell blocks, reuse ratio 2.88 / 2.80; the union exceeds `ULIMIT` 1,280 in 1,115 of 1,408 tiles (layer 3) and 1,213 (layer 9). So most tiles of the INT8 path run split-D, not the union walk.

### 4.2 Synthetic sweep over history (S5, nq 11,264, ms per launch)

Synthetic random KV and selection (`kv_source=synthetic-random`), shown for the history dependence only:

| ctx | v2 NVFP4 | v3 NVFP4 | v3 gated | INT8 (v2 build) | INT8 (v3 build) |
|---|---|---|---|---|---|
| 11,264 | 20.94 | 4.73 | 4.98 | 4.73 | 4.81 |
| 22,528 | 23.58 | 5.21 | 5.54 | 5.55 | 5.98 |
| 33,792 | 23.38 | 5.16 | 5.55 | 5.68 | 5.50 |
| 67,584 | 23.45 | 5.48 | 5.57 | 5.80 | 5.78 |
| 135,168 | 23.48 | 5.50 | 5.60 | 6.09 | 5.74 |

(An earlier sweep at nq 16,384, S4: v2 31.2 to 33.9 ms, v3 6.9 to 7.8 ms, INT8 7.1 to 8.5 ms.) The v2 kernel's per-launch time is flat in history because every query reads 2,051 cells.

### 4.3 Nsight Compute counters (S5, layer 3 capture; root session, no permission change)

| Counter | v2 `prompt_attn_kernel<5>` | v3 `prompt_attn_warp_kernel<2,0>` | INT8 `split_d_kernel` | INT8 `union_attn_kernel` |
|---|---|---|---|---|
| kernel time, ms | 25.06 | 5.50 | 4.35 | 1.60 |
| registers / thread | 69 | 246 | 128 | 237 |
| dynamic smem / CTA, KB | 41.0 | 31.2 | 49.7 | 50.0 |
| CTAs/SM (reg limit, smem limit) | 7, 2 | 2, 3 | 2, 2 | 1, 1 |
| warps active, % of peak | 16.6 | 16.6 | 33.1 | 16.6 |
| instructions executed | 11.69 G | 3.07 G | 3.44 G | 0.52 G |
| shared-load bank conflicts | 2.609 G | 0.163 G | 0.005 G | 0 |
| shared-store bank conflicts | 0.263 G | 0.005 G | 0.075 G | 0.00004 G |
| L2 bytes (`lts__t_bytes`, ncu units) | 18.33 | 17.33 | 19.92 | 1.55 |
| SM throughput, % | 63.8 | 70.8 | 72.5 | 50.8 |
| memory throughput, % | 68.2 | 47.5 | 74.8 | 35.5 |

Raw: `results/photon/raw/S5/ncu-capL3-{v2,v3}.ncu-repz` and `.raw.csv`. The `lts__t_bytes` unit was not preserved in the export; the values are comparable with each other.

### 4.4 Attribution to the directive's list

| Item | Measured | Reading |
|---|---|---|
| Compressed KV load traffic | L2 bytes 18.3 vs 17.3 (v2 vs v3), DRAM not the difference | traffic is equal, so the gap is not bandwidth |
| Nibble unpack and scale | v2 executes 3.8x the instructions (11.69 G vs 3.07 G); v2's gather is byte-wise with a LUT, v3 decodes in registers with `cvt.rn.f16x2.e2m1x2` | consistent with the unpack/gather instruction stream being the main cost; **not isolated from score and PV instructions** (no stage-removed kernel was built) |
| Hadamard | v2: separate `fwht256_kernel` 15.0 ms + `gate_attn_kernel` 9.3 ms per request (nsys); v3: fused, 0.7 ms | about 24 ms of the 491 ms recovered |
| Shared-memory bank conflicts | shared-load conflicts 2.61 G vs 0.16 G (16x), stores 0.26 G vs 0.005 G | large, and the main shared-memory cost |
| Register pressure, occupancy | v2 69 regs, shared-memory limited to 2 CTAs/SM; v3 246 regs, register limited to 2 CTAs/SM; both 4 warps per CTA, 16.6% warps active | occupancy is the same; not a cause |
| Repeated selected-block reads | 2.88x block reuse within an 8-query tile; 79% of tiles exceed the union cap and run split-D anyway | the union walk is not what makes INT8 fast here; v3 keeps per-query lists and still matches INT8 |
| Score accumulation, softmax, value reduction | not separable with the counters taken | v3 uses two accumulator chains per n-tile (source `body.inc:864`) |
| Sparse-block gather and scheduling | v2 grid 22,528 CTAs of 128 threads, one query each, `__syncthreads` per 32-cell chunk | v3 stages 16-cell tiles by `cp.async` with the row lookup an iteration ahead |

No bandwidth claim rests on theoretical traffic. Warp-stall-reason counters were requested in the section list but did not appear in the exported raw page under the names queried; they are not reported.


## 5. GPU session scripts (step 5)

`tools/photon/session.sh` (controller) and `session_remote.sh` (esnixi): block until the gate file exists (poll 5 min), then hold `flock /run/foxfire-gpu.lock` for the whole session, arm a `systemd-run` deadman (`photon-deadman`, cap <= 2,700 s), refuse to start commands with < 1,024 MiB free VRAM, stop `inkling2-rtx`, run the command file, restore (`reset-failed` then `start`, also on EXIT/INT/TERM), and verify active, ExecStart identity `d1d79869788401f4`, `/v1/models` and the power limit (575 W is never changed). A second session waits until >= 10 min after the last. `session.sh --dry-run` touches nothing remote; `tests/photon/test_session_scripts.py` (2 tests) checks the plan text. `submit.sh` / `fetch.sh` run a session as a detached transient unit that queues on the lock (survives a Mac reboot).


## 6. Decision (plan step 7)

Rule: if PHOTON-0 alone recovers at least 50% of the excess, it is the candidate and A/B/C are dropped. Measured recovery: 105% (captured microbenchmark), 135% (engine kernel time, same-session INT8 trace). **PHOTON-A (union/split-D over NVFP4), PHOTON-B (tuning v3) and PHOTON-C (INT8 staging) were not built.** A: v3 already matches the union/split-D kernels without it. B: the remaining gap to tune is negative (v3 is faster than INT8). C: it would add a staging pass and an INT8 representation error (3.5e-3 to 6.1e-3 absolute here, 23 to 25 times v3's own arithmetic error) for no gain.

Owner delta checks (`upstream-delta-1208.md`):
1. **Merged v3 vs patch 0060:** `4fe122069c4c697466c538af892dd300a8d5ba68` (the #1759 merge) and patch 0060's tree have identical `qsa_prompt_attn_body.inc`, `qsa_prompt_attn.cu`, `qsa_prompt_attn.hpp`, `fp4_cvt.cuh` and `fwht256.cuh` (`diff` 0 lines); `qsa.cpp` differs by 3 comment lines. So patch 0060 *is* the merged v3 code and no engine at the merge commit was needed. The measurements above are therefore the merged path's measurements.
2. **#1765:** the clone's `origin/main` is now `9642e125593a1a1985e3fa6ff9dff4351d313c3f`. Commits `de9f3bd35a26886e7c52ce8703aad631d1fffcf2` (uint4 register-pipeline gather), `5d675e5a68bc870eae0d558acc036b97cfc6d8ad` (transposed S.s), `95f2e232f15ea491f64c8d59544c62898c1753eb` (q4_0 joins), `aca9a3f9a299d3def8edac0a5be2aac5fc759788` (static_asserts, head) change only `prompt_attn_kernel<KV_MODE,GATE>` in `qsa_prompt_attn_body.inc` (0 lines touching `prompt_attn_warp_kernel`, `Smem3` or `KV3_NVFP4`), and the PR says all `prompt_attn_warp_kernel` instantiations are byte-identical across its range. The dispatch we measured is `prompt_attn_warp_kernel<2,true>` (the v3 warp kernel, rotated NVFP4); #1765's template is the NVFP4-direct (unrotated) v2-style kernel that our engine does not launch. **Not applicable to the rotated v3 kernel; not applied; nothing to stack.** Its numbers (bank conflicts 473M to 281M, 16.0 to 14.1 ms) are for that other kernel. For scale, v2 `<5>` here has 2.9 G conflicts and 22.7 ms, an older kernel.
3. **v3 already contains** (source, `qsa_prompt_attn_body.inc` at the PHOTON-0 tree): `cp.async` staging into a private double-buffered stage (lines 393, 461-476); native SM120a E2M1 conversion `e2m1x8_f16x2` / `cvt.rn.f16x2.e2m1x2` (531-553, `fp4_cvt.cuh`); the K scale folded into the FP16 MMA operand (528: code x scale exact in FP16); two independent accumulator chains per n-tile (864); sparse-row lookup pipelined an iteration ahead (`row_of`, 673, 1040); fused Hadamard and gating (`fwht256_regs`, 598-613, 1133-1143).


## 7. Correctness

Compared with the existing NVFP4 kernel (v2 `launch<5>`) and an FP64 reference on identical stored KV and queries.

| Check | Result | Source |
|---|---|---|
| Upstream GPU parity program `qsa_prompt_attn_parity` (PHOTON-0 build; random inputs at the real geometry) | `FAILURES: 0` at ctx 32,768 and 200,000. NVFP4 ctx 32,768: vs FP64 new 2.38e-3 (output scale 5.18, 4.6e-4 of scale); new vs decode kernel 3.5e-3 (5.2e-4 of scale); batch independent: yes; gated entry bitwise equals the unfused rotate + kernel + rotate + `gate_attn` sequence (the program checks it). ctx 200,000: 2.21e-3 (scale 4.34). int8, fp16, q4_0 controls PASS | `S3/parity-v3-*.out` |
| Same program on the U7 build (controls) | int8/fp16/q4_0 PASS, 0 failures (no NVFP4 arm at U7) | `S3/parity-v2-32768.out` |
| Captured R0M-KV chunk (layers 3, 9), sampled queries and heads vs FP64 of the stored NVFP4 values | v2 6.2e-7 / 9.9e-7; **v3 1.5e-4 / 2.4e-4** (output scale 1.89 / 2.59); INT8 path 3.5e-3 / 6.1e-3 | `S5/mb-capL*-v*.out` |
| Captured chunk, whole output, v2 vs v3 | max abs diff 8.5e-4 (layer 3, 3.4e-4 of scale) and 1.0e-3 (layer 9, 2.6e-4 of scale); no element above 1e-3 of scale. Not bitwise (v3 uses FP16 MMA, v2 FP32 arithmetic) | `S5/capL*-v{2,3}.nvfp4_batch.f32`, `analyze.py compare` |
| Representation vs arithmetic error | NVFP4 -> INT8 re-quantization (representation) vs FP64 of the NVFP4 values: 3.5e-3 / 6.1e-3 absolute on the sampled queries; over the whole output the INT8 and NVFP4 results differ by up to 0.57% / 0.96% of the output scale (v3 outputs vs INT8 outputs). v3's arithmetic error is 23 to 25 times smaller. PHOTON-C was not built, so this is a diagnostic, not a candidate result | same files |
| Selected blocks | the ids are the indexer's output, upstream of the attention kernel; both engines run the same indexer/selection code (patch 0060 touches neither). The microbenchmarks feed the same captured ids to both kernels | source: `git diff` file list of 0060 |
| Causal mask, partial RoPE, Hadamard convention, pooled indexing | the captured table maps physical pages; the parity program's page tables are shuffled permutations; the Hadamard convention (`fwht256_regs`, scale 1/16, same butterfly order) is bitwise the unfused sequence per the gated parity check. RoPE and mask are upstream of the kernel or encoded in the ids and `steps` and are exercised by every engine run | parity program, engine runs |
| Chunk boundaries | engine chunks are 11,264 / 11,264 / 10,795 tokens; the capture is chunk 2 with 11,264 history cells; the parity program checks batch-independence at nine sub-batch offsets, "yes" | S5, S3 |
| Engine greedy, 32K repeated-id prompt, 64 tokens, default speculation with `--drafter mtp`, `--prefill 16384` | each engine is deterministic (two runs bitwise equal outputs). U7 NVFP4 and PHOTON-0 NVFP4 produce the same first 17 tokens, then diverge; U7 INT8 diverges from NVFP4 at token 10. The prompt is a cycle of one 16.7K-id fixture, so ties are likely; this is a rounding-level difference, not a quality measure. PHOTON-0 run: 38 of 49 draft tokens accepted | `S4/gen-*.out` |
| Residual dumps (`--dump-residual`, `--dump-mixed`) | all zero in these runs (prompt rows are skipped in generate mode; `--no-prompt-skip` was not used); no information | `S4/res-*.f32` |

Not verified, with reasons:
- **Snapshot restore and speculative rollback at engine level**: not run as separate tests. Patch 0060 changes only the prompt-attention kernels, `qsa.cpp`'s prompt dispatch and a CMake library, not the decode, snapshot or rollback code (file list in section 3). The MTP run above exercised rollback (drafts rejected) on both engines without error.
- **64K and 128K retrieval prompts (S1-09, HAWKEYE)** and a teacher-forced or KLD comparison between U7 and PHOTON-0 NVFP4: not run. Upstream states the v3 kernel gave KLD 0.08375 to 0.08356 (paired difference -0.0002 +/- 0.0004) on its own quality suite; that is the author's measurement. S1-09 and HAWKEYE defects are not touched by this change and are not hidden by it: this work did not look at them.


## 8. Engine-level prefill, allocations, concurrency

Prefill matrix: section 0 (S2). Cold (repetition 1) and warm are within 1.5% for every cell. PHOTON-0 32K prompt time 922 ms warm vs 1,426 ms (U7 NVFP4, saving 504 ms) vs 976 ms (U7 INT8). `generate`-mode refill of the 32K prompt (single request, different path from `basalt-bench`): U7 NVFP4 14.3K, PHOTON-0 NVFP4 18.2K, U7 INT8 19.6K tok/s (S4); there PHOTON-0 reaches 93% of INT8, and the bench path ratio in section 0 is the one the directive's objectives refer to.

Allocations (engine logs, S2): fixed arena 5,835 MiB (NVFP4) vs 6,459 MiB (INT8), identical for U7 and PHOTON-0, so **PHOTON-0 adds no transient workspace**. KV at the 262,144-cell ceiling beyond the 4,096 backed cells: 1.75 GiB NVFP4 vs 2.90 GiB INT8 (0.60x), i.e. about 7.0 KiB vs 11.6 KiB marginal per cell for the 10 QSA layers; experts 10,240 resident in all runs. Per-cell per-KV-head row (format arithmetic): NVFP4 144 B vs INT8 264 B. The 128K prefill fits with all experts resident.

Not done: the representative six-agent long-context concurrent check. PHOTON-0 is U7 plus the prompt kernel only; it does not carry #1759's resident-NVFP4 batch windows (which this task excluded), so on this engine NVFP4 slots take turns and a six-agent run would measure queueing, not the PHOTON change. The check belongs on the combined engine (v3 prompt kernel plus the batching candidate chosen by CONVERGENCE/GRIDLOCK). Memory for it is already known from the allocation lines above.


## 9. Next step

1. Adopt PHOTON-0 (patch 0060, which equals #1759's merged prompt kernel) in the next modernization engine with R0M-KV and NVFP4 KV; do not build A/B/C.
2. In the CONVERGENCE bridge comparison, run the combined engine (v3 prompt kernel + batching) through the six-agent long-context check and the S1-09 / HAWKEYE retrieval and fidelity cells, which are the gaps left in section 7.
3. Optional measurement: a stage-removed v3 variant if anyone wants the remaining 5.1 ms split by stage; it is not needed for the goal.
4. Gate-keeping: the capture hook (0062) and bench (0061) are test tooling; `basalt-photon-v3` is the candidate engine (store path in section 3).


## 10. Files

`patches/basalt/0060`, `0061`, `0062`; `series.photon-v3`, `series.photon-bench-v2`, `series.photon-bench-v3`; `flake.nix` (attrs `basalt-photon-v3`, `-cpu-tests`, `basalt-photon-bench-v2`, `-v3`); `tools/photon/*` (bench, session and submit scripts, `analyze.py`, `manifest.sh`, `sessions/S1..S5`); `tests/photon/*`; raw evidence `results/photon/raw/` (gitignored) with `results/photon/sha256.txt`.

