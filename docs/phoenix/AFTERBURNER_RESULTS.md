# FOXFIRE AFTERBURNER results

Date of measurements: 2026-12-08. Hardware: one RTX 5090 on esnixi, power limit 400 W (restored to the original 575 W after every window). CONVERGENCE worktree and frozen artifacts were not touched. R0 and R0D were only read.

## Summary

- Reproduction (section 2, warm mean of 3 repetitions, engine rate): upstream Basalt at the published commit reaches 29,687 tok/s at 32K (95.2% of the published 31,173) and 30,459 at 16K (93.1% of 32,715). The cold 16K request reaches 32,131 (98.2%), but the published figure is a warm one, so that comparison is not like for like. 64K: 28,727 (99.8% of issue #1400's 28,785).
- Cause of the gap: mostly the pack. On the same FOXFIRE engine, R0 to a modern pack gives 1.54x at 32K (19,151 to 29,411 tok/s). On modern packs FOXFIRE is within 1 to 2% of upstream. Config C (Upstream + R0) could not run, so the engine's share on R0 is not measured directly; the 97% / 3% split rests on modern-pack engine differences and on equal non-dense kernel times in TA and TD.
- Critical path: 83% of the 615 ms per 32K request between the slow and fast configuration is dense GEMM time. R0 uses fp16 cuBLAS/cutlass. The modern pack uses `dense_i8` plus fp8 kernels (`hc_fp8`, head). The traces cannot split these, so the saving is a combined effect.
- Result: FOXFIRE with the community RadixArk-derived pack (R0M-KV, experts byte-identical to R0) reaches 99.6 to 100.2% of matched upstream prefill (INT8 KV) at 16K, 32K and 64K. Fidelity changes were measured (section 6) but no acceptance threshold was set beforehand, so the fidelity verdict is provisional. The speed part of Milestone 3 is met for INT8 KV. It is not met for NVFP4 KV (about 70% of upstream INT8).
- Next implementation step: see the section "Next implementation step".
- Limits: all prefill numbers are `basalt-bench` synthetic prompts at matched settings, not the concurrent-agent workload. No claim is made for that workload.

## 1. Pinned identities

### Upstream engine (UPSTREAM-REF)

| Item | Value |
|---|---|
| Repository | https://github.com/jesdga95/basalt |
| Pinned commit | `6795fe05ec4bf0ac13de9975bd982f57c719cc45` (2026-12-05, the commit that introduced the 32,715 and 31,173 tok/s table) |
| `origin/main` when fetched | `9510bba660ce8d43bca713ea77b2b203edc31d9b` |
| Tag `v0.7.0` | `3f98e342ebb7e30eeae0b89f7cdc56f34e9729fd` (first tag containing the pin); `v0.7.1` = `8a33eaeaa1d5d9f6dfc299891c2e422ca084fbb2` |
| CMake version at pin | 0.6.2 |
| Patches | none |
| Source narHash | `sha256-7sswMA9c4GEb/gpX9CE1tAnBoM8qUyq6jfn28kogN5Q=` |
| Build | CUDA 13.5 (nvcc 13.5.37), `120-real`, `-DBASALT_MODELS=qwen4exp`, Release; flake attr `basalt-upstream-ref` on branch `afterburner-upref` (off main 53023a1) |
| Store path | `/nix/store/r0sqhl7xdhhmy74r6wqcd78vqwr7cpay-basalt-qwen4-upstream-ref-0.6.2` |
| Derivation | `/nix/store/jrxp903xc562a68jbdx2af9v9vy1x7k5-basalt-qwen4-upstream-ref-0.6.2.drv` |
| `bin/basalt` sha256 | `a3d28d771bdcc4f8835d03b3db213a2589ec3da8e0c60d6c9d71df880b9a0cd6` |
| Closure narHash | `sha256-ZJSz2IPvSh8fKuW+fkax0+N9ayCtOWveQa1Av7Pjr4E=` |
| GC roots | `UPSTREAM-REF` on gremlin-4 and gremlin-3 (expire 2027-01-07); imported into esnixi, verified, not rooted |

### FOXFIRE engine

| Item | Value |
|---|---|
| Store path | `srg316fy…-basalt-qwen4-up07-r0d-cuda135-0.7.0` (CUDA 13.5) |
| Full store path | `/nix/store/srg316fy5xkj8ydvpnqjmya4hhjmi14y-basalt-qwen4-up07-r0d-cuda135-0.7.0` (drv `zq6361fp8rb5jgpi16pf6zk39qgy12pd`) |
| `bin/basalt` sha256 | `efc2e9a2461cf67a6178f825f1c892fdff8bdb7b665aa52c706eda27851bccd0` (261,244,224 B; recorded in `.agents/tasks/foxfire-cuda135/cpu-prep.md` and `results/phoenix/cuda135-comparison/host/cx-authorize.sh`). The binary run in the windows was identified by store path and the sha prefix `efc2e9a2` only; the full hash was not re-hashed in this task. |
| Source | UP07-R0D: upstream `jesdga95/basalt` `a8c99e072946458da9744423202cb2d3795cefa9` plus `patches/basalt/series.up07-r0d` (0004, 0020, 0021, 0022, 0023), version 0.7.0, CUDA 13.5.37. The bench JSON reports commit `unknown` because the build has no git metadata. |
| Note | Earlier PHOENIX docs list a different CUDA 13.5 binary hash for the same store path (`845175a0…`, `B6_ENGINE_REBUILD_RECORD.md`). `cpu-prep.md` records that the store path was rebuilt and the build is not bit-reproducible, so `efc2e9a2…` is the hash of the present build. |

### Packs (all files read-only on esnixi)

| Pack | Source and revision | Bytes | SHA-256 (full file) |
|---|---|---|---|
| U, upstream official | `jesdga/Qwen4-35B-A3B-Basalt` @ `3d1e574e197542d0609eb1a29729cdb6e8498602` | 34,384,266,513 | `09bc931b1a7b8e2544fcc2b9d8c567f72e778fd4b4cbad0d7c21f7a74e3d07c0` |
| K / R0M-KV, community modern | `kaushikvira/Qwen4-35B-A3B-nvfp4-basalt` @ `3d7ac37200e3fd38219cca163f1fd4c3261b807d` | 34,384,262,390 | `713ac2fbcf8e6a97d252fa55feba7a2c21fd347e4c315ddcbc547cddcd8f646c` |
| R0 (immutable) | local, `qwen4-radixark-nvfp4-text.basalt` | 44,442,523,556 | `6dd4272abd94d718be6436c9ebd5400fd3cc23f45afe9d4b64b940a0303f45aa` |
| R0D (immutable) | local, `...-dflash2.basalt` | 45,241,546,237 | `7782d445f57e83cc30bf918ac26b823394cfed8b81aae50e16941c35a0952141` |

K also ships `qwen4exp-40x256.prof` (sha256 `8fdf6b5f9abef3617e4fc77afd8b074a2aeb451b497605a1fe9a769e584bb8c8`) and `config.json` (`d62f66c57590e5ca49d2e70a6bd05e3c4cc9ee276cbe3b96f07e0f70f65af60c`).

The pack revision upstream used for the published 31,173 tok/s is not stated by upstream. Issue #1400 measured its 28.7K tok/s with a pack at revision `6c7102b3` (sha256 `bf3508be…2531fb`); only these abbreviated forms were recorded, and that file was not downloaded or compared with U. U above is the current HF main, so a pack revision difference is a possible, untested cause of the remaining gap to the published figures.

### Pack contents and expert identity

- Geometry is identical in R0, U and K: 40 layers (10 QSA + 30 GDN), hidden 2048, 256 experts, 8 routed + 1 shared, shape key `qwen4exp-40x256`.
- **K's routed experts are byte-identical to R0.** Section `experts` (18,119,557,120 B; NVFP4 codes, UE4M3 per-16 block scales, per-expert fp32 global scales) has the same sha256 in R0 and K, recomputed from the bytes (`36bf0e63e417`). `experts.layout` (`af5cefc911f8`) and `mtp/experts` (`8ab77a1808f1`) are equal as well. K's meta records "codes and scales unchanged" from the same 11 RadixArk source shards as R0. The RadixArk codes, block scales and global scales are therefore preserved exactly.
- **U is not RadixArk.** Its experts differ from R0 and K (same size and layout). Its meta says experts were re-derived from BF16 with GPTQ (damp 0.01, blocks of 128). Configurations using U (B, D) are not numerically the same model as R0 or K.
- Non-expert sections in U and K versus R0: `dense_i8` (270 tensors, int8 with fp32 row scale; U and K tensors are identical), `head_i8`, `hc_fp8` (E4M3FN with BF16 row scale, replaces R0's `hc8`), IQ4_NL PLE (R0 has Q8_0), updated tokenizer, MTP with `draft_vocab`, `dflash2`, vision mmproj. U and K `hc_fp8` differ only in 6 `mtp.*hyper_connection*` matrices. K's PLE IQ4_NL table is built differently from U's (different bytes).
- File size: 34.4 GB (U, K) versus 44.4 GB (R0), because the modern packs hold one copy of each tensor.

## 2. Reproduction against the published figures

Setup, all configurations: `basalt-bench` from UPSTREAM-REF as the driver for every engine, `data/bench/prefill.ids` (sha256 `90c2ed956c20d970fc6086c668f510c1e4e51a301fcb9e2c29e1159bd7108252`), prompts of 16,676 / 33,323 / 66,617 tokens, 4 random ids so the prompt cache cannot match (`reused_tokens` = 0 in every row, so no cached prefix is counted), `--seed 1`, `--kv int8`, `--max-context 262144`, `--max-running 1`, `--ple-io ram`, expert profile `qwen4exp-40x256` (sha `ac2ea854…` in both engines), all experts resident (10,240 slots, 16.9 GiB), free VRAM after load 9.4 to 10.2 GiB. Upstream's default `--prefill auto` resolved to a 16,384-token chunk (384-slot ring); the matrix pins `--prefill 16384`. Cold is repetition 1 (fresh process), warm is repetition 2. "Engine" tok/s is prompt tokens over engine prompt time. "Wall" is over end-to-end request time (in parentheses in the matrix tables).

The published figures are warm, second requests through the server. The bench driver measures the engine directly, so cold, warm, engine and wall rates are all reported.

D = Upstream engine + U, default auto chunk, 3 repetitions, engine tok/s (wall):

| Depth | Cold | Warm 2 | Warm 3 | Warm mean | Published | Warm mean / published |
|---|---|---|---|---|---|---|
| 16K | 32,131 (31,630) | 30,542 (30,190) | 30,375 (30,092) | 30,459 (30,141) | 32,715 | 93.1% |
| 32K | 29,620 (29,366) | 29,779 (29,536) | 29,594 (29,351) | 29,687 (29,444) | 31,173 | 95.2% |
| 64K | 28,826 (28,638) | 28,764 (28,578) | 28,690 (28,491) | 28,727 (28,535) | 28,785 (issue #1400, 65K) | 99.8% |

Published numbers were not matched exactly at 16K warm and 32K. Cold 16K reaches 98.2% of 32,715. The difference is unexplained. Candidates are the serve path versus the bench driver, the driver and power state of this machine, and the unknown pack revision. This was not investigated.

## 3. A to F matrix, INT8 KV (session 1)

Chunk 16,384, engine tok/s (wall tok/s).

| | Engine | Pack | 16K cold | 16K warm | 32K cold | 32K warm | 64K cold | 64K warm |
|---|---|---|---|---|---|---|---|---|
| A | FOXFIRE | R0 | 19,924 (19,744) | 19,323 (19,199) | 19,229 (19,138) | 19,151 (19,066) | 18,920 (18,846) | 18,808 (18,734) |
| B | FOXFIRE | U | 31,703 (31,294) | 30,320 (30,036) | 29,411 (29,204) | 29,411 (29,185) | 28,530 (28,350) | 28,408 (28,245) |
| C | Upstream | R0 | incompatible | | | | | |
| D | Upstream | U | 32,008 (31,550) | 30,598 (30,323) | 29,859 (29,620) | 29,833 (29,582) | 28,951 (28,750) | 28,864 (28,678) |
| E | FOXFIRE | K | 31,464 (31,052) | 29,832 (29,582) | 29,205 (28,998) | 29,231 (28,984) | 28,324 (28,148) | 28,264 (28,096) |
| F | Upstream | K | 31,824 (31,297) | 30,375 (30,094) | 29,620 (29,360) | 29,647 (29,374) | 28,789 (28,595) | 28,702 (28,516) |

- C is incompatible. The upstream engine refuses R0 at boot: `hc_fused_read: the 2048-wide read needs the pack's hc_fp8 section` (R0 has `hc8`). No compatibility work was done. The engine's contribution on R0 was therefore never measured directly.
- Engine effect on the same modern pack: B/D 98.6% and E/F 98.6% at 32K warm; 98.4% and 98.5% at 64K warm.
- Pack effect on the same engine: R0 to U 1.54x at 32K warm, 1.51x at 64K; R0 to K 1.53x.
- Time per prompt, 32K warm: A 1,740 ms, B 1,133 ms, D 1,117 ms. Of the 623 ms A to D gap, 607 ms (97%) is the pack and 16 ms (3%) is the engine. At 16K it is 98% / 2%, at 64K 97% / 3%.
- The earlier FOXFIRE figure of 14,642 tok/s (32K) used `basalt generate`, NVFP4 KV, chunk 8,192, R0 and max-context 32768. A here, on INT8 KV, `--ple-io ram` and chunk 16,384, gives 19.2K. The KV format, chunk and path account for the rest of that difference. They were not separated.

## 4. NVFP4 KV repeats (session 2, same setup with `--kv nvfp4`)

| | Engine | Pack | 16K cold | 16K warm | 32K cold | 32K warm | 64K cold | 64K warm |
|---|---|---|---|---|---|---|---|---|
| A | FOXFIRE | R0 | 15,658 (15,562) | 15,384 (15,312) | 15,492 (15,426) | 15,406 (15,341) | 15,300 (15,249) | 15,213 (15,165) |
| B | FOXFIRE | U | 21,573 (21,391) | 21,162 (21,033) | 21,051 (20,926) | 21,011 (20,885) | 20,740 (20,650) | 20,708 (20,621) |
| D | Upstream | U | 21,885 (21,683) | 21,517 (21,368) | 21,402 (21,273) | 21,388 (21,257) | 21,095 (20,991) | 21,041 (20,943) |
| E | FOXFIRE | K | 21,462 (21,271) | 21,109 (20,968) | 20,997 (20,881) | 20,958 (20,835) | 20,669 (20,585) | 20,618 (20,531) |
| F | Upstream | K | 21,770 (21,559) | 21,379 (21,236) | 21,320 (21,171) | 21,238 (21,114) | 20,975 (20,871) | 20,896 (20,804) |

C is still incompatible.

- NVFP4 / INT8 ratio at 32K warm: A 0.80, B 0.71, D 0.72, E 0.72, F 0.72.
- The NVFP4 cost on D, in time per prompt: +230 ms at 16K, +441 ms at 32K (1,117 to 1,558 ms), +858 ms at 64K (2,308 to 3,166 ms). That is 13.8, 13.2 and 12.9 µs per prompt token, so roughly linear in depth. It does not depend on the pack.
- Pack ordering holds: R0 to U is 1.36x at 32K warm. Engine effect on the same modern pack is 1 to 2% (B/D 98.2%, E/F 98.7%).
- Best NVFP4 cell (D, 32K warm, 21,388) is 68.6% of the published 31,173. Best INT8 cell is 95.7%.

## 5. Critical-path attribution

Method: Nsight Systems 2026.3.2.476 (`--trace=cuda,nvtx,osrt`, no sampling), `basalt-bench -p 32768 -r 2`, chunk 16,384, analysis on the warm second request (33,323 tokens). Busy time is the union of kernel intervals across all streams. Where kernels overlap, the interval is split equally between the active categories. Idle is request GPU wall (first to last kernel) minus busy time. In all three traces the union equals the raw duration sum to within 0.01 ms, so there is no overlap double counting. Host synchronization wait (471 / 617 / 854 ms) is CPU blocking time that overlaps GPU work. It is not added to the critical path. The engine has no NVTX ranges, so categories come from kernel-name regexes. Under nsys, engine rates were 5 to 7% below untraced (TA 18,120, TD 27,885, TDN 19,954 tok/s).

Traces: TA = FOXFIRE + R0 INT8 (slowest); TD = Upstream + U INT8 (fastest); TDN = Upstream + U NVFP4. One trace per configuration, one request analysed.

| Category (ms per 33K request) | TA | TD | TD to TA delta | Share of delta | TDN |
|---|---|---|---|---|---|
| Dense GEMMs | 828.0 | 314.4 | +513.6 | 83% | 311.9 |
| Routed experts | 338.5 | 293.5 | +45.0 | 7% | 299.8 |
| Scratch / dtype conversion | 68.6 | 10.1 | +58.5 | 10% | 12.1 |
| Dense projection dequantization (standalone) | 13.8 | 0 | +13.8 | 2% | 0 |
| Hyper-connections | 125.8 | 118.4 | +7.4 | 1% | 115.7 |
| PLE lookups | 12.2 | 9.5 | +2.7 | 0.4% | 8.7 |
| GDN | 105.5 | 102.9 | +2.6 | 0.4% | 105.2 |
| KV construction | 13.6 | 13.4 | +0.2 | 0% | 30.7 |
| QSA + indexer scoring | 306.8 | 306.7 | +0.1 | 0% | 761.3 |
| Other | 2.5 | 0.7 | +1.8 | 0.3% | n/a |
| Idle (host and launch gaps) | 11.3 | 41.7 | -30.4 | -5% | 40.7 |
| **GPU wall** | **1,826.7** | **1,211.3** | **+615.4** | 100% | **1,686.8** |

The trace gap (+615 ms) matches the untraced A to D gap (+623 ms) within 1%.

### Specific items from the directive

| Item | Finding |
|---|---|
| `dense_i8` fast path (combined with `hc_fp8` and head kernels) | Dense GEMM time is the bulk of the gap, but it is not attributable to `dense_i8` alone. TD runs `prefill::i8::gemm_kernel` (510 launches, 238.3 ms) plus `fp8_a8_tma_mma_kernel` (240 launches, 44.8 ms) and `thin_kernel` (20.0 ms). TA runs 3,408 launches of cuBLAS `nvjet_sm120_*` (365.1 ms), cutlass fp16 `s16816gemm_f16_128x256` (313.9 ms) and `thin_kernel` (142.3 ms), 821 ms in total, against 303 ms. Combined saving about 518 ms (the `fp8_a8` kernels are the `hc_fp8`/head path and are inside the TD figure). A `dense_i8`-only variant was not built. |
| `hc_fp8` | TD has 240 `fp8_a8` launches (44.8 ms). R0 has no `hc_fp8`, so its equivalent is inside the nvjet/cutlass totals and cannot be separated by kernel name. `hc_read` kernels differ by 7.4 ms. The engine also refuses to boot without the section. |
| `head_i8` | Not separable by name. The only head candidate is a 6-launch bf16 cutlass GEMM at 6.6 to 6.8 ms in both traces, so at most about 7 ms, not part of the gap. |
| IQ4_NL versus Q8_0 PLE | Not isolated. PLE lookups are 12.2 ms (R0, Q8_0) versus 9.5 ms (U), an upper bound of 2.7 ms. The format of U in the trace was not read. |
| Legacy dense dequantization | `dequant_kernel<14>` ran 750 times per request for 13.8 ms (0.76% of TA wall). Its cost is the fp16 GEMMs it feeds. |
| Pinned cuBLAS and slicing | TA runs 3.5x as many dense launches (3,414 vs 1,014). 1,596 are `nvjet` kernels with small tiles (64x104, 112x128, 64x40), which fits sliced or pinned-algorithm calls. Per-launch cost is the GEMM itself (TA idle 0.6%). Slicing and pinning cannot be separated from "fp16 instead of int8" with these traces. |
| Native FP4 prefill dispatch | Active in all traces (engine log: `prompt experts on the fused flat NVFP4 kernels (GPU-grouped)`). The fp4 `tma::kernel` times are the same (123.5 + 65.7 ms vs 122.1 + 61.6 ms). The +45 ms in routed experts is explained only in part: the up/mix stage (`gr_up_mix_kernel<ushort>` 115.2 ms in R0 vs `gr_up_mix_q_kernel` 86.2 ms) accounts for 29.0 ms and the fp4 `tma::kernel` difference for about 5.5 ms. About 10 ms is unaccounted for. The int8-activation up/mix kernel is a different kernel in the two traces; nothing in the traces ties it to `dense_i8`. |
| Expert loan and restore | None inside the timed request (all experts resident). The 1,808-slot (2.98 GiB) borrow happens at setup. |
| Scratch buffers | `narrow_bf16_kernel` runs 2,880 times (51 ms) in TA and not in TD (TD uses i8 `quantize_kernel`, 7 ms). |
| Launch gaps and host sync | Not the cause. TA launches 12,668 kernels against 6,155 and idles less (0.6% vs 3.4%). Memcpy in the window is 13 to 15 ms (about 274 MB H2D). |
| GDN, QSA, HC, PLE, KV construction (INT8) | Equal within 1 to 7 ms in TA and TD. None is a target. |
| INT8 vs NVFP4 KV (TD vs TDN) | +475 ms per request. +454 ms is attention: `q4_moe::prompt_attn_kernel<5>` takes 720 ms in 30 launches (about 24 ms each), where INT8 uses `split_d_kernel` + `union_attn_kernel` (198.7 + 73.1 ms, about 9 ms per launch pair). KV construction adds 17 ms (`fwht256_kernel` 14.3 ms plus `kv_append_q4_batch` 5.9 ms). |

Limits: dense GEMM categories cannot split `dense_i8`, `hc_fp8` and head by name. The R0 side of config C was not measured, so the engine share on R0 rests on the equality of non-dense kernels in TA and TD.

## 6. Modern RadixArk-derived pack (R0M-KV) and fidelity

No converter was run. The community pack K (R0M-KV) was used as the R0-MODERN candidate (experts byte-identical to R0, see section 1). No per-representation variants were built.

### Prefill at matched settings (a later window, `--prefill 16384`, `-r 2`, INT8 KV)

Matched upstream reference = Upstream engine + U (config D) in the same window. Engine tok/s, cold / warm.

| Config | 16K cold | 16K warm | 32K cold | 32K warm | 64K cold | 64K warm |
|---|---|---|---|---|---|---|
| D Upstream + U (reference) | 32,069 | 30,598 | 29,779 | 29,806 | 28,839 | 28,776 |
| F Upstream + R0M-KV | 31,946 | 30,375 | 29,620 | 29,594 | 28,751 | 28,640 |
| **E FOXFIRE + R0M-KV** | 32,131 | 30,486 | 29,647 | 29,700 | 28,789 | 28,751 |
| A FOXFIRE + R0 | 20,019 | 19,323 | 19,262 | 19,195 | 18,941 | 18,872 |

- **E as a percentage of D: 100.2 / 99.6 (16K cold/warm), 99.6 / 99.6 (32K), 99.8 / 99.9 (64K).** A as a percentage of D at 32K warm: 64.4%.
- Against the published figures: E reaches 95.3% of 31,173 (32K warm, 29,700) and 98.2% of 32,715 (16K cold, 32,131; the warm 16K rate is 93.2%).
- NVFP4 KV in the same window: D 32K warm 20,945, E 20,971 (100.1% of D). E NVFP4 is 70.6% of E INT8 at 32K.
- The E numbers in this window (29,700 warm 32K) differ from the session 1 E row (29,231) by 1.6%. That is run-to-run and window variation of the same configuration. Both are reported.

### Fidelity of R0M-KV against R0 (FOXFIRE engine, INT8 KV, same token ids)

Teacher-forced: 6 streams × 2,046 scored positions = 12,276 (3 prose from repo docs, 3 Python from repo tools). KLD is computed on the top-256 logprobs both runs report, renormalised on the shared set (mean covered mass about 0.98).

| Candidate vs R0 | mean NLL R0 to cand | dNLL | KLD (top-256) | top-1 disagree | max abs dNLL | greedy generations identical (of 14) |
|---|---|---|---|---|---|---|
| R0 again (determinism) | 1.6701 to 1.6701 | 0 | 0 | 0% | 0 | 14 |
| **R0M-KV** | 1.6701 to 1.6729 | +0.0028 | 0.0315 | 8.0% | 3.37 | 11 |
| U (GPTQ experts; context only) | 1.6701 to 1.6745 | +0.0044 | 0.0504 | 9.6% | 6.79 | 7 |

R0M-KV per-stream KLD: prose 0.044 / 0.043 / 0.034, code 0.024 / 0.017 / 0.027.

| Task check (greedy, thinking off) | R0 | R0M-KV | U |
|---|---|---|---|
| Retrieval, 3 passkeys at 8K and 16K | 6/6 | 6/6 | 6/6 |
| Tool calls (6 prompts, 3 tools) | 6/6 | 6/6 | 5/6 |
| Coding (6 functions executed against asserts) | 6/6 | 6/6 | 6/6 |

No acceptance threshold for fidelity was defined before these runs, and none is claimed here. The numbers are reported as provisional.

Reading: R0 is deterministic, so the differences are real. R0M-KV raises mean NLL by 0.0028 nats (0.17%) and changes the top-1 token at 8% of positions, mostly near ties. A tail exists (max single-position dNLL 3.37), and 3 of 14 greedy generations differ from R0 on longer runs. The task checks show no degradation, but the sample is small (6 streams, 14 task prompts). The result is an aggregate over `dense_i8`, `head_i8`, `hc_fp8`, IQ4_NL PLE and tokenizer changes, with no per-representation attribution.

Not done: the TENSORFIRE harness was not run. An earlier rationale (identical expert bytes mean nothing to attribute) was wrong. In the modern path int8 activations enter expert up/mix (`gr_up_mix_q_kernel`), so identical expert bytes do not give identical expert numerics. The harness is the right tool to separate that activation-representation error from dense and hc changes, and it remains to be run. Attributing the dense_i8, hc_fp8 and PLE contributions requires variants built with the converter. The fidelity sample uses repo text rather than the recovered corpus or the BREAKOUT/Stage 1 cells. The draft/MTP, vision and dflash2 sections of R0M-KV were not exercised.

## 7. Milestones

| Milestone | Status |
|---|---|
| 1. Reproduce upstream on our hardware | Reached at 93 to 98% of the published figures (D: 32K warm 29,833 vs 31,173; 16K cold 32,131 vs 32,715). Not matched exactly; cause not investigated. |
| 2. Identify why FOXFIRE is slower | Largely done. The R0 pack accounts for about 97% of the A to D gap by time per prompt, mainly through dense GEMM time (combined `dense_i8`, `hc_fp8` and head effect). The engine share on R0 is not measured (C incompatible); 1 to 3% is the engine difference on modern packs. |
| 3. At least 90% of matched upstream prefill with acceptable fidelity | Speed met on INT8 KV with R0M-KV: 99.6 to 100.2% of D at 16K, 32K and 64K. Fidelity is provisional: KLD 0.0315, 8.0% top-1 disagreement, max dNLL 3.37, 11 of 14 identical generations, small sample, no preset threshold. Not met on NVFP4 KV (about 70% of upstream INT8). |
| Ultimate: exceed upstream with NVFP4 KV on the concurrent-agent workload | Not reached. Not measured on that workload. |

## Next implementation step

1. Adopt a modern RadixArk-derived pack with experts byte-identical to R0 as the FOXFIRE prefill pack. R0M-KV already does this and reaches 99.6 to 100.2% of matched upstream on INT8 KV. No new converter work is needed to get the speed. If a pack with different dense representations is wanted, use the existing converter's splice and one-copy passes and add `dense_i8` first (the combined dense_i8 + fp8 saving is about 518 ms, 84% of the gap; the `dense_i8`-only share is unmeasured), then `hc_fp8` (the engine requires it to boot). Whether the int8-activation expert up/mix path comes with these is an assumption; the traces do not show it. Do not spend effort on PLE format, GDN, HC kernels or launch gaps.
2. Before adopting it as the default, set a fidelity threshold in advance, run the TENSORFIRE harness on the int8-activation expert path, and extend the gate: per-representation variants (`dense_i8` only, plus `hc_fp8`, and so on) to attribute the 0.0315 KLD, a larger corpus, and the BREAKOUT/Stage 1 cells. Keep R0 and R0D immutable as references.
3. After that, the only remaining kernel target of size is the NVFP4 KV prefill attention, `q4_moe::prompt_attn_kernel<5>` (+454 ms per 32K request, about 24 ms per launch against about 9 ms for INT8). The NVFP4 cost is roughly linear in depth (about 13 µs per prompt token). This is the item that matters for the concurrent-agent NVFP4 KV objective.

## Safety and restoration record

- Before each window: `/run/qwen4-window` held only an empty `lock`, no experimental basalt/foxfire process, no marker in `foxfire-convergence2/`.
- Windows: session 1 about 7 min (Inkling stopped 02:26, restored 02:32:32); session 2 4.5 min (02:43:29 to 02:47:57); session 3 two windows (03:00:49 to 03:05:03 and 03:16:14 to 03:19:55; the first window's fidelity attempt was discarded, its benchmark rows are used).
- Deadman timers (transient, running `restore.sh`) were armed for each window and stopped after restore. Power limit 575 W to 400 W and back to 575 W, verified with `nvidia-smi -q -d POWER`.
- Inkling (`inkling2-rtx`) restored each time: active, NRestarts 0, `/v1/models` lists `inkling-2-mini`. The ExecStart identity hash `d1d79869788401f4` from session 1 could not be reproduced later because its derivation was not recorded. Identity was checked by store paths and arguments. No persistent NixOS or driver changes.

## Evidence in this worktree

Under `results/afterburner/`: `session1/` and `session2/` (per-configuration `bench.json`, `results-flat.txt`, `power-before.txt`, `par_analysis.json` for the attribution), `modern-pack/` (bench JSON, fidelity comparison JSON, task results, prompts, scripts, timeline) and `trace-and-score-sha256.txt` (hashes of the Nsight traces and score files). The traces (`.nsys-rep`, `.sqlite`) and packs stay on esnixi in `/var/lib/foxfire/afterburner-s1`, `afterburner-s2` and `afterburner-s3`, and the packs in `/var/lib/foxfire/packs-candidates/`.
