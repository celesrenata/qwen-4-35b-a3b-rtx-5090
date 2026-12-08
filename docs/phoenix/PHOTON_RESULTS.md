# PHOTON results: NVFP4 KV prefill attention

Branch `photon` (from phoenix `ccfd516`). Engines: U7 = Basalt `a8c99e072946458da9744423202cb2d3795cefa9` + `series.up07-r0d`; PHOTON-0 = U7 + patch 0060. All builds are CUDA 13.5 `mkCandidate` (`120-real`).

## 0. Status

**The GPU-independent work is done. Every measurement is blocked on the CONVERGENCE GPU gate.** `/Users/celes/sources/celesrenata/qwen-4-35b-a3b-rtx-5090/.agents/tasks/foxfire-convergence2/exec/convergence-gpu-done.json` did not exist when this was written (CONVERGENCE window 2 of 5 was running on esnixi, holding `/run/foxfire-gpu.lock`). No GPU session was started. There is therefore **no microbenchmark number, no attribution table, no candidate correctness result and no engine-level prefill result in this document**. Sections 4 to 8 say what each will contain and how it is produced.

| Plan step | State |
|---|---|
| 1 upstream revisions | done (section 1) |
| 2 source comparison | done (section 2) |
| 3 PHOTON-0 build | done: patch 0060, `series.photon-v3`, built, 117/117 CPU tests pass, `sm_120a` SASS present (section 3) |
| 4 microbenchmark harness | done and built; CPU self-test passes; **not run on a GPU** (section 4) |
| 5 session scripts | done; `--dry-run` tested, shellcheck clean (section 5) |
| 6 session 1 (capture and attribution) | **blocked on the gate**; a controller (`session.sh S1`) is polling for it in the background |
| 7 decision gate | blocked on 6 |
| 8-10 PHOTON-A / B / C | not started: which one to build is decided by session 1's numbers (rules in section 6). Writing a candidate before that would be guessing |
| 11 candidate correctness (GPU) | blocked on 6 |
| 12 engine integration | blocked; gated on a candidate recovering >= 50% of the excess in the microbenchmark |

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

## 4. Microbenchmark (step 4)

`photon_attn_bench` (`tools/photon/photon_attn_bench.cpp`, shipped as engine patch 0061 so it links the engine's kernels unmodified, `tools/photon/make_bench_patch.sh` regenerates the patch). One program, built twice: `series.photon-bench-v2` (U7 v2 kernel) and `series.photon-bench-v3` (PHOTON-0). Both include patch 0062, the capture hook.

- Geometry: 16 heads, 2 KV heads, head_dim 256, page 4, 2,051-cell selections, chunk 16,384 queries, ctx = history + chunk.
- Arms on identical values: `nvfp4_batch` (the engine's `qsa_prompt_attn_batch`, which is `launch<5>` on v2 and the v3 kernel on PHOTON-0), `nvfp4_gated` (v3 only), `int8_union` (`qsa_prompt_attn_union`, the INT8 split-D/union path, on the same NVFP4 values re-quantized to int8 + fp16 scale per 64).
- Each arm prints ms per launch, max abs error against an FP64 reference of the stored NVFP4 values on a sample of queries and heads, an FNV hash of the output, and `--dump-out` raw output for `tools/photon/analyze.py compare`. Selection statistics (cell reads and unique 4-cell blocks per 8-query tile, reuse ratio, union size, tiles over `ULIMIT` 1280) are printed as `PHOTON-STATS` from the ids themselves.
- Inputs: `--capture FILE` loads a real chunk written by the engine (patch 0062, `BASALT_PHOTON_DUMP`, env-gated, off by default): q as the kernel receives it, selected ids, page table and the K/V NVFP4 pool bytes of one QSA layer and chunk of an R0M-KV run. Without it the program uses synthetic random KV with a synthetic selection, and prints `kv_source=synthetic-random sel_source=synthetic`. Captured runs print `kv_source=captured-r0mkv`.
- CPU self-test: `photon_attn_bench --selftest` passes on gremlin-4 and gremlin-2 (NVFP4 worst error 0.1744 of the group max; int8 re-quantization 0.00394 of the max; no GPU needed).
- Bench engine builds (outputs also carry `bin/basalt` with the hook): v2 `/nix/store/a0940zf3654dj9fkxin7x61vc8kw3ai9-basalt-qwen4-photon-bench-v2-0.7.0` (gremlin-4), v3 `/nix/store/2l05xqmrcmasl545nbkf84k5rny2fjqs-basalt-qwen4-photon-bench-v3-0.7.0` (gremlin-2). `photon_attn_bench` sha256: v2 `44bc055b4a9aa9ed896cd91b02d891ccf5dfadb04a559d768b9b9f155436805c`, v3 `0c77e16d2d21345f7c407fbf6b3df43fdb3a5abc49d856b28ff4839e44c9244d`. GC roots on two gremlins each; the closures are imported on esnixi (store paths only; `/root/photon/bin-v2`, `/root/photon/bin-v3` are symlinks).
- Not built into the harness: stage-removed kernel variants (A/B with the unpack, the Hadamard or the scale handling removed). Attribution in session 1 comes from Nsight Compute counters (bank conflicts, occupancy, stall reasons, DRAM and L2 bytes), the selection statistics and the AFTERBURNER TDN trace's separate `fwht256_kernel` time. If the counters leave a stage unattributed, a variant is the next patch.

### Attribution tables (to be filled by session 1)

BLOCKED on the gate. `tools/photon/sessions/S1-capture-attribution.cmds` produces: captured and synthetic microbenchmarks for v2, v3 and INT8; nsys kernel tables for v2 and v3; ncu sections and counters for the attention kernels; a v2 vs v3 and INT8 vs NVFP4 numerical comparison. Known figures from AFTERBURNER (engine-level, `results/afterburner/session2`, TD vs TDN): `prompt_attn_kernel<5>` 720 ms over 30 launches (24 ms per launch) vs `split_d` 198.7 + `union_attn` 73.1 = 271.8 ms; QSA + indexer 306.7 vs 761.3 ms; KV construction 13.4 vs 30.7 ms; `fwht256_kernel` 14.3 ms in TDN. Excess by kernel time: 448.2 ms; 50% bar: 224.1 ms.

## 5. GPU session scripts (step 5)

`tools/photon/session.sh` (controller) and `session_remote.sh` (esnixi): block until the gate file exists (poll 5 min), then hold `flock /run/foxfire-gpu.lock` for the whole session, arm a `systemd-run` deadman (`photon-deadman`, cap <= 2,700 s), refuse to start commands with < 1,024 MiB free VRAM, stop `inkling2-rtx`, run the command file, restore (`reset-failed` then `start`, also on EXIT/INT/TERM), and verify active, ExecStart identity `d1d79869788401f4`, `/v1/models` and the power limit (575 W is never changed). A second session waits until >= 10 min after the last. `session.sh --dry-run` touches nothing remote; `tests/photon/test_session_scripts.py` (2 tests) checks the plan text. A background controller for session 1 is polling the gate (`results/photon/raw/S1-controller.log`).

## 6. Decision rules (step 7), unchanged from the plan

- Excess = nvfp4 attention ms - INT8 split_d + union ms in the microbenchmark, at the captured chunk and at several history lengths. If PHOTON-0 alone recovers >= 50%, it is the candidate and goes to engine integration.
- Otherwise: dominant cost in repeated block reads or per-query scheduling selects PHOTON-A (union/split-D over NVFP4 pools); dominant cost in decode/scale ALU inside the MMA loop selects PHOTON-B (tune v3); neither, with staging cheaper than the gap, selects PHOTON-C.
- What the source says before measurement (hypotheses, not results): the INT8 path wins on structure (8-query tiles share one walk of the block union; U7 NVFP4 has one query per CTA with a byte-wise gather), and upstream reports v3 NVFP4 equal to the **int8 warp kernel** (1,852 vs 1,975 us at 200K/2048, RTX PRO 4500), which is not our INT8 reference. Our INT8 reference is the union/split-D path. So v3 may close only part of the gap. Unmeasured.

## 7. Correctness (step 11)

Not run. Plan per directive section 8, against the existing v2 `launch<5>` kernel and an FP64 reference on identical stored KV and queries: selected blocks (upstream of the kernel, must be identical), scores, softmax normalization, value accumulation, causal mask, partial RoPE, Hadamard convention (v2 rotates outside; v3 inside, `fwht256_regs` with scale 1/16), chunk boundaries, pooled indexing (physical page from the captured table), snapshot restore and speculative rollback at engine level. The v3 kernel is known upstream to take int8/fp16's error class (2.4e-3 abs at 200K, output scale 4.45) and to be batch-independent bitwise; that is the author's claim and is not ours until the parity program runs. Representation-changing candidates (PHOTON-C) will report representation and arithmetic error separately. S1-09 and HAWKEYE retrieval prompts are not touched by this change and will be run, not assumed.

## 8. Engine-level prefill and allocations (step 12)

Not reached. Allocations from format arithmetic only (not measured): NVFP4 K or V row = 144 B per cell per KV head (128 B nibbles + 16 E4M3 scales); INT8 = 256 B + 8 B scales = 264 B. NVFP4 is 54.5% of INT8 per cell. Transient workspace of PHOTON-0 beyond U7: none known (the v3 kernel stages in shared memory and drops the separate `fwht256_kernel` and `gate_attn` launches); to be measured. The 16K/32K/64K/128K matrix and the six-agent check wait for a candidate that clears the 50% bar.

## 9. Next step

1. When `convergence-gpu-done.json` appears, session 1 starts by itself (`session.sh S1`, controller log in `results/photon/raw/S1-controller.log`). Collect `results/photon/raw/S1`, run `tools/photon/analyze.py bench|compare|nsys`, fill section 4, then `tools/photon/manifest.sh`.
2. Apply the section 6 rules and record `decision-1`.
3. If PHOTON-0 clears 50%: build the integration engine (`basalt-photon-v3` is already that engine plus nothing else; the capture hook is not in it), then session 3 (16K/32K/64K/128K, `--kv nvfp4` vs `--kv int8`, experts resident) and session 4 (six agents). Otherwise implement the one design the attribution selects.

## 10. Files

`patches/basalt/0060`, `0061`, `0062`; `series.photon-v3`, `series.photon-bench-v2`, `series.photon-bench-v3`; `flake.nix` (attrs `basalt-photon-v3`, `-cpu-tests`, `basalt-photon-bench-v2`, `-v3`); `tools/photon/*`; `tests/photon/*`; raw build evidence `results/photon/raw/` (gitignored) with `results/photon/sha256.txt`.
