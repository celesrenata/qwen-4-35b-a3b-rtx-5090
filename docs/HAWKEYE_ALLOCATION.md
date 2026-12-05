# HAWKEYE: where the KV and session bytes go (UPSTREAM bd262913)
FEAT-007 of OVERDRIVE phase 2. CPU only: nothing here was run on a GPU. Every formula is read from `work/upstream/basalt` at bd262913 (paths below are relative to `src/models/qwen4exp/` unless they start with `include/`); the only measured numbers are the `kv cuda0` and `kv draft cuda0` byte counts of Campaign O (`results/overdrive/raw/co-w1-r1/o-05-kv-alloc-and-dispatch`, `docs/OVERDRIVE_CAMPAIGN_O_RESULTS.md` section 6). `tools/wildfire/alloc_breakdown.py` recomputes all of them from the component formulas; `tests/wildfire/test_alloc_breakdown.py` fails on a one-byte difference, and on a stale block of this file.

Evidence classes used: **source-derived** (the formulas and every row marked so), **measured** (only the 14 byte counts in section 4), **engine-log claim** (the 279 MiB MTP head), **unmeasured** (everything not in those lines).

## 1. What `kv cuda0` is
`basalt load: kv cuda0 <bytes> <tokens> <bytes>` is printed by `LoadProgress::kv` (`include/basalt/core/load_progress.hpp:150`) from `load/sessions.cpp:389` with `solo_kv_bytes = session_bytes(g, max_context, K, 0, hi0)` (`load/sessions.cpp:203`; `decode/session.cpp:50`). In generate mode (the Campaign O runs) the state is not elastic, so the figure is the whole solo session, and **it contains the indexer keys**: each of the 10 QSA states carries `pooled_rows * idx_dim * 4` bytes (`decode/layer.cpp:510`). It is not only the attention KV. It also holds the GDN recurrent state of all 30 GDN layers (plus one more layer's worth inside the GDN scratch), the QSA, MoE and block scratch buffers, the RoPE tables and the PLE history. `kv draft cuda0` (`decode/mtp/load.cpp:231`) is the MTP draft layer's state: `qsa_state_bytes(g, max_cells, false, ring = -1)`.

Not in either line: the DFlash2 rings and lanes (`decode/dflash2.cpp`, `docs/DFLASH2_INTEGRATION.md`; DFlash2 and the MTP are never loaded together), the expert cache, the weights, the verify windows, the prefill workspace. In `--serve` with `--batch N` the session is elastic (`qsa_set_kv_elastic(kv_floor)`, `load/sessions.cpp:184-186`; the base is `core::kElasticKvBase` = 32,768 cells): pools, pooled keys and RoPE tables sit in VMM arenas that map as cells are used, so `kv cuda0` then reports only what is mapped; `qsa_state_components` (patch 0006) prints those three terms as `elastic_*`.

Geometry (Qwen4-35B-A3B): shape `kA3b` (`include/basalt/models/qwen4exp/shape.hpp:28`) over the `ModelGeometry` defaults (`include/.../decode/layout.hpp:27-60`): 40 layers, every 4th full attention (10 QSA layers), 30 GDN layers, 2 KV heads of 256, `idx_dim` 128, `idx_block` 4, page size 4 (`include/.../kernels/qsa.hpp:112`), 256 experts of width 512. `K = n_expert_used` is read from the model (`load/model.cpp:36`); I took 8. The measured bytes do not tell 8 from 10: the two MoE buffers differ by 32 B and the 256-byte alignment of the session hides it (`test_k_is_not_determined_by_the_measured_bytes`). Nothing in the equations depends on it beyond that.

## 2. The session, by component
<!-- BEGIN GENERATED: hawkeye-components -->
| component | 8,192 | 16,384 | 32,768 | 65,536 |
|---|---:|---:|---:|---:|
| gdn_scratch | 2,360,928 | 2,360,928 | 2,360,928 | 2,360,928 |
| gdn_state | 65,863,680 | 65,863,680 | 65,863,680 | 65,863,680 |
| qsa_first_state | 7,876,064 | 15,748,576 | 31,493,600 | 62,983,648 |
| qsa_other_states | 52,010,208 | 103,988,448 | 207,944,928 | 415,857,888 |
| qsa_buffers | 4,896,896 | 4,929,664 | 4,995,200 | 5,126,272 |
| moe_buffers | 33,648 | 33,648 | 33,648 | 33,648 |
| block_buffers | 118,384 | 118,384 | 118,384 | 118,384 |
| ple_hist | 294,912 | 294,912 | 294,912 | 294,912 |
| session_pad | 4,224 | 4,224 | 4,224 | 4,224 |
| **session_bytes (`kv cuda0`)** | **133,458,944** | **193,342,464** | **313,109,504** | **552,643,584** |
<!-- END GENERATED: hawkeye-components -->
`session_pad` is `align_up(n, 256) + 4096` (`session.cpp:68`). Source of each term:

| term | file:line (bd262913) |
|---|---|
| attention K/V pools | `decode/layer.cpp:478-491` `kv_pool_bytes`, `+ 4 * 16` at `:505`; NVFP4 = `kv_q4_bytes_per_cell` = 2 heads x 144 B x 2 (K and V) = 576 B per layer and position (`include/.../kernels/kv_q4.hpp:35`), `+ 64` at `:488`; FP16 = `pages * 2 * 4 * 256 * 2 * 2` = 2,048 B |
| page table | `layer.cpp:506`, `kv_plan` `:459` (`pages = ceil(max_cells / 4)`): 4 B per page = 1 B per position and layer |
| indexer tail, dead row | `layer.cpp:508-509`: 3 x 512 B and 512 B per layer |
| pooled indexer keys | `layer.cpp:510`, `kv_plan` `:461` `pooled_rows = max_cells / 4 + 2`: 512 B per block of 4 cells, i.e. 128 B per position and layer, plus two spare rows |
| RoPE cos+sin tables | `layer.cpp:512`: `max_cells * 32 * 4 * 2` = 256 B per position, **first QSA state only** (`session.cpp:63`) |
| step counts, pos_dev, block_pos | `layer.cpp:511,513,514`; `kernels/qsa.hpp:165` (4 x int32) |
| QSA scratch buffers | `layer.cpp:1040-1052` `qsa_buffers_bytes`; `cell_scores = max_cells * 4` at `:1050` (the one per-position term); the rest is the 2,051-cell gather scratch |
| GDN scratch + state | `layer.cpp:143` `gdn_buffers_bytes` (carries one layer's `state` and `conv_state`); `session.cpp:60`: `gdn_n * gdn_state_floats * 4` for 30 layers (2,195,456 B each) |
| MoE, block buffers | `layer.cpp:267`, `:1382` |
| PLE history | `session.cpp:46`: `NG_HIST (9) * ple_hc_dim (8192) * 4` (`include/.../kernels/ngram.hpp:47`) |

## 3. The two exact equations as sums of terms
Each leaf is the difference of its own formula at 8,192 and 16,384 tokens; the four measured contexts (8K, 16K, 32K, 64K) then give the same line. The fixed and per-position columns add up to the measured equations.
<!-- BEGIN GENERATED: hawkeye-equations -->
**NVFP4 main (`kv cuda0`)** = 73,575,424 B + 7,310 B per position
| term | fixed B | B per position |
|---|---:|---:|
| gdn_scratch (one layer's scratch, state and conv state included) | 2,360,928 | 0 |
| gdn_state (30 layers x recurrent + conv) | 65,863,680 | 0 |
| attention K/V codes + scales (10 layers) | 1,280 | 5,760 |
| page tables (10 layers) | 0 | 10 |
| FP32 pooled indexer keys (10 layers) | 10,240 | 1,280 |
| RoPE cos+sin tables (first state only) | 0 | 256 |
| indexer tail (10 layers) | 15,360 | 0 |
| indexer dead row (10 layers) | 5,120 | 0 |
| block_pos + step counts + pos_dev (10 layers) | 960 | 0 |
| QSA state 16-byte align + 256 trailer (10 layers) | 2,560 | 0 |
| cell_scores buffer (max_cells x 4) | 0 | 4 |
| other QSA scratch + align | 4,864,128 | 0 |
| MoE buffers | 33,648 | 0 |
| block buffers | 118,384 | 0 |
| PLE history | 294,912 | 0 |
| session align 256 + 4,096 | 4,224 | 0 |
| **sum** | **73,575,424** | **7,310** |

**NVFP4 MTP draft (`kv draft cuda0`)** = 3,552 B + 705 B per position
| term | fixed B | B per position |
|---|---:|---:|
| kv_pool | 128 | 576 |
| page_table | 0 | 1 |
| idx_tail | 1,536 | 0 |
| idx_dead | 512 | 0 |
| idx_pooled | 1,024 | 128 |
| step_pos | 96 | 0 |
| qsa_state_align | 256 | 0 |
| **sum** | **3,552** | **705** |

**FP16 main (`kv cuda0`)** = 73,574,656 B + 22,030 B per position
| term | fixed B | B per position |
|---|---:|---:|
| gdn_scratch (one layer's scratch, state and conv state included) | 2,360,928 | 0 |
| gdn_state (30 layers x recurrent + conv) | 65,863,680 | 0 |
| attention K/V codes + scales (10 layers) | 640 | 20,480 |
| page tables (10 layers) | 0 | 10 |
| FP32 pooled indexer keys (10 layers) | 10,240 | 1,280 |
| RoPE cos+sin tables (first state only) | 0 | 256 |
| indexer tail (10 layers) | 15,360 | 0 |
| indexer dead row (10 layers) | 5,120 | 0 |
| block_pos + step counts + pos_dev (10 layers) | 960 | 0 |
| QSA state 16-byte align + 256 trailer (10 layers) | 2,560 | 0 |
| cell_scores buffer (max_cells x 4) | 0 | 4 |
| other QSA scratch + align | 4,864,128 | 0 |
| MoE buffers | 33,648 | 0 |
| block buffers | 118,384 | 0 |
| PLE history | 294,912 | 0 |
| session align 256 + 4,096 | 4,096 | 0 |
| **sum** | **73,574,656** | **22,030** |

**FP16 MTP draft (`kv draft cuda0`)** = 3,488 B + 2,177 B per position
| term | fixed B | B per position |
|---|---:|---:|
| kv_pool | 64 | 2,048 |
| page_table | 0 | 1 |
| idx_tail | 1,536 | 0 |
| idx_dead | 512 | 0 |
| idx_pooled | 1,024 | 128 |
| step_pos | 96 | 0 |
| qsa_state_align | 256 | 0 |
| **sum** | **3,488** | **2,177** |

<!-- END GENERATED: hawkeye-equations -->
The 768 B difference of the fixed parts of the FP16 and NVFP4 main equations is 10 x 64 B (the NVFP4 pool's `+ 64`) + 128 B (one more 256-byte alignment step of the session total).

## 4. Reproduction of every measured point
<!-- BEGIN GENERATED: hawkeye-checks -->
| format | state | tokens | measured B | recomputed B | difference |
|---|---|---:|---:|---:|---:|
| nvfp4 | main | 8,192 | 133,458,944 | 133,458,944 | 0 |
| nvfp4 | main | 16,384 | 193,342,464 | 193,342,464 | 0 |
| nvfp4 | main | 32,768 | 313,109,504 | 313,109,504 | 0 |
| nvfp4 | main | 65,536 | 552,643,584 | 552,643,584 | 0 |
| nvfp4 | draft | 8,192 | 5,778,912 | 5,778,912 | 0 |
| nvfp4 | draft | 16,384 | 11,554,272 | 11,554,272 | 0 |
| nvfp4 | draft | 32,768 | 23,104,992 | 23,104,992 | 0 |
| nvfp4 | draft | 65,536 | 46,206,432 | 46,206,432 | 0 |
| fp16 | main | 8,192 | 254,044,416 | 254,044,416 | 0 |
| fp16 | main | 16,384 | 434,514,176 | 434,514,176 | 0 |
| fp16 | main | 32,768 | 795,453,696 | 795,453,696 | 0 |
| fp16 | draft | 8,192 | 17,837,472 | 17,837,472 | 0 |
| fp16 | draft | 16,384 | 35,671,456 | 35,671,456 | 0 |
| fp16 | draft | 32,768 | 71,339,424 | 71,339,424 | 0 |
<!-- END GENERATED: hawkeye-checks -->

## 5. The owner's decomposition of the 7,310 B per position (step 1b)
**Confirmed from source, with the 270 resolved.** Per position of the main session: native NVFP4 attention KV **5,760 B** (10 layers x 576 B) + FP32 pooled indexer keys **1,280 B** (10 layers x 128 B) + other **270 B** = RoPE tables 256 B (one state, 32 pairs x 4 B x cos and sin) + `cell_scores` buffer 4 B + page tables 10 B (10 layers x 1 B). The other 270 B are position-proportional per-session items; the GDN state, the convolution state and the PLE history are fixed (section 3), not per position.

Indexer saving. The two figures differ by what is stored besides the codes:
* **960 B per position** (1,280 to 320): E4M3 codes only, 128 B per block of 4 cells per layer. This is what FreeToken PR 981 stores (below): no scale.
* **950 B per position** (1,280 to 330): codes plus one FP32 scale per 128-value row, 132 B per block (`docs/SPEC_FP8_INDEXER.md`). The 10 B difference is 10 layers x 4 B per block / 4 cells.
* 920 B (to 360): scale per 32 values, 144 B per block, the spec's fallback.
The owner's 320 B is the unscaled figure; the spec's 330 B is the one that pays for a per-row scale. Which the engine needs is a numerical question (section 7 of the spec and `tools/wildfire/indexer_fp8.py`): keys that are rms-normed times gamma are O(1), so an unscaled cast keeps its bits, but any row with an outlier channel or a small gain loses them. The synthetic study (class synthetic) shows the unscaled cast failing the 0.99 mean recall gate where the scaled variants pass, and failing it badly on keys scaled by 1e-3.

Not counted twice. The drafter's own indexer rows (128 B per position, allocated and never read, `draft` table above) are inside the MTP draft state. With DFlash2 the whole MTP head and draft state are replaced (exactly one drafter is loaded, `load/qfn_run.cpp:73`), so the drafter-side FP8 saving is credited to no configuration; the FP8 saving is taken on the main session's 10 indexer layers only.

### Stretch arithmetic (1,572,864 positions), source-derived
Inputs, all existing evidence: main NVFP4 73,575,424 + 7,310 N; MTP draft 3,552 + 705 N and the 279 MiB MTP head (engine-log claim); DFlash2 weights 790,326,352 B (753.7 MiB) or 402.2 MiB with `--dflash2-weights nvfp4` (PR 1341), one ring set 10,813,440 B, two lanes 293,650,432 B (`tools/wildfire/dflash2_capacity.py`, `docs/DFLASH2_INTEGRATION.md`); 10,046 MiB free at zero context (Campaign R). No further target-weight compression is assumed anywhere. Assumption stated: the 10,046 MiB was measured with the MTP head loaded; if it was not, add 279 MiB of requirement to each `dflash2_*` row.
<!-- BEGIN GENERATED: hawkeye-stretch -->
Free VRAM at zero context 10,046 MiB (Campaign R); requirement at 1,572,864 positions.

| configuration | main B/position | main KV MiB | drafter MiB | needs MiB | free left MiB | positions that fit | reaches 1,572,864 |
|---|---:|---:|---:|---:|---:|---:|---|
| baseline_mtp | 7,310 | 11,035.2 | 1,336.5 | 12,371.7 | -2,325.7 | 1,268,604 | no |
| fp8_idx_row_mtp | 6,360 | 9,610.2 | 1,336.5 | 10,946.7 | -900.7 | 1,439,187 | no |
| fp8_idx_codes_only_mtp | 6,350 | 9,595.2 | 1,336.5 | 10,931.7 | -885.7 | 1,441,227 | no |
| dflash2_bf16 | 7,310 | 11,035.2 | 1,044.1 | 12,079.2 | -2,033.2 | 1,281,207 | no |
| dflash2_nvfp4 | 7,310 | 11,035.2 | 692.5 | 11,727.7 | -1,681.7 | 1,331,637 | no |
| fp8_idx_row_dflash2_bf16 | 6,360 | 9,610.2 | 1,044.1 | 10,654.2 | -608.2 | 1,472,583 | no |
| fp8_idx_row_dflash2_nvfp4 | 6,360 | 9,610.2 | 692.5 | 10,302.7 | -256.7 | 1,530,545 | no |
| fp8_idx_g32_dflash2_nvfp4 | 6,390 | 9,655.2 | 692.5 | 10,347.7 | -301.7 | 1,523,359 | no |
<!-- END GENERATED: hawkeye-stretch -->
`baseline_mtp` is the doc's earlier figure reached by a plain division, 10,046 MiB / 8,015 B = 1,314,285 positions (`docs/OVERDRIVE_CAMPAIGN_O_RESULTS.md` section 6, "about 1,314,000"); the table also takes off the fixed 73.6 MB and the MTP head, which is why it reads 1,268,604. Reading: on this accounting the stretch is not reached by the FP8 indexer (row scale), DFlash2 and its NVFP4 projections together (`fp8_idx_row_dflash2_nvfp4`: 1,530,545 positions fit, 256.7 MiB short of 1,572,864 at 10,046 MiB free); the owner's 960 B figure instead of 950 adds 15 MiB at that length and does not close it. The unmeasured items that decide it: the free VRAM at long context after the prefill workspace, the DFlash2 lane under-count (100,712,448 B, `DFLASH2_INTEGRATION.md`), and the per-sequence serve-mode state below.

Per-sequence state in serve mode (source-derived, unmeasured): a batch slot past the first holds `slot_state_bytes` (`session.cpp:138`) = 30-layer GDN state + 10 QSA states **without** the RoPE tables (borrowed from the first state) + the PLE history: 7,050 B per position and 66,198,272 B fixed at NVFP4 (`alloc_breakdown.slot_state`). The solo session's `cell_scores` and gather scratch are shared by the verifier, not per slot.

## 6. FreeToken PR 981 as an independent reference (read, not imported)
[FlashML-org/FreeToken#981](https://github.com/FlashML-org/FreeToken/pull/981), merged d9658350, head 28ce4408, Apache-2.0 (registered in FEAT-001, `docs/UPSTREAM_PRS_PHASE2.md`), Triton/Python. I read its diff (21 files, GitHub API). No code is imported: our engine is C++/CUDA and a licence-compatible port would still be new code. Geometry check: its QSA index rows are `index_head_dim` 128 with ratio 4 and the same 10 index layers, so the byte arithmetic carries over.

| | FreeToken PR 981 | our design |
|---|---|---|
| NVFP4 KV element | `float4_e2m1fn` pairs, even channel in the low nibble | E2M1 nibbles, `qs[j] = code(j) | code(j+16) << 4` (kv_q4.cu `fp4_group`) |
| scale | one E4M3 per 16 channels, `e4m3(clamp(amax / 6, 2^-9, 448))`, no global scale (`fp4_codec.py` `fp4_e4m3_scale`) | the same rule (`kv4_group_scale`); 144 B per 256-element row |
| scale search | none (the legacy rule) | none by default; f6 (patch 0010) is ours, the rule of `kv_profiles.py` |
| indexer storage | `--indexer-kv-dtype fp8`: uint8 E4M3 codes of the bf16-rounded row clamped to +-448, **no scale** (`compress.py` `OUT_FP8`) | `row` scale per 128 values, or `g32` |
| indexer query | also E4M3 (uint8), scores by a bf16 dot of the decoded codes (E4M3 x E4M3 products are exact in fp32) | FP32 query, dequantize the key in registers (the spec's first variant); FP8 query is a separate variant |
| bytes per position, 10 index layers | 128 x 10 / 4 = **320 B** (`base.py` `spec_kv_bytes_per_token`: `index_head_dim * layers * index_bytes // ratio`) | 330 B (row) or 360 B (g32) |
| numerical tests in the PR | none among the 21 files it changes (no test file); a code comment says the codes must equal an e4m3 cast of the bf16 rows | `tests/wildfire/test_indexer_fp8.py` (synthetic) and the recall gates |
FreeToken's indexer variant answers the 960 B figure and shows the unscaled form is a deployed choice, not a proof that it holds for our keys. Our `indexer_fp8.py` models `unscaled` and `q_fp8` so the paired GPU cells can include them if the patch is ever built.

## 7. What this step delivers, and what it does not
| item | state |
|---|---|
| allocation table and both equations from source terms | done, exact (section 3, 4) |
| 7,310 B decomposition 5,760 + 1,280 + 270 | confirmed; 270 = 256 + 4 + 10 |
| patch 0006 `qwen4exp-kv-component-report` | written, applies on bd262913 + 0004, built on gremlin-1 (identities in `results/wildfire/overdrive2/identities.json` engine `UPKVREPORT`): the `basalt kv: components` line for the main session and the draft state; log only |
| patch 0010 `qwen4exp-four-over-six-kv-writer` | written, applies on 0004 and on 0004 + 0006, built (engine `UPF6`), golden vectors + host-compiled test pass; compiled, never run on a GPU |
| patch 0009 `qwen4exp-fp8-indexer` | **NOT REACHED** (reason below). CPU reference, tests and cells delivered |
| combined interaction build | `series.upstream-kv` = 0004 + 0006 + 0010 (engine `UPKV`): report + f6. It is not the planned 0004+0006+0009+0010 because 0009 is absent |

### Why 0009 was not written
The task allowed a patch scoped to kernel plus storage under the flag, and required "not reached" if even that was not safe. The pooled indexer keys are written and read in more places than a flag can reach without a GPU to check them:
* **writers of `pooled`**: `native_qsa_indexer_body.inc` (`append`, `commit_layers`, `commit_seg`, `append_first`, `append_blocks`, the spare-row and `dead` copies), `qsa_dec_fused_body.inc:138-140` (the fused decode post kernel writes the row itself), `qsa.cu:200,221-223` (the generic indexer kernels);
* **readers**: `qsa_select.cu` (40 references: `block_scores_kernel`, `block_scores_tc_kernel`, `block_scores_seg_kernel`, the two-pass and wide selectors), `qsa_select_wide.cu`, `qsa.cu`, the prompt path (`prefill/qsa.cpp`), the verify record and commit paths (`decode/verify/record_qsa.cpp`, `commit.cpp`, `batch_sessions.cpp`);
* **state that copies the rows**: conversation snapshot and restore (`conversation/conversation_snapshot.cpp`, 14 references), `core/conversation_store.cpp` checkpoints, and the elastic-KV arena layout (`decode/layer.cpp:627` sizes the pooled range per page in `page_bytes`).
A storage change that misses one writer, one reader or one snapshot field does not fail loudly: it leaves a cache that is half FP32 and half codes, or a restored conversation whose indexer rows are stale. A numerical-only emulation (quantize-dequantize inside the FP32 buffer after each append) was considered and not done either: it would still need the fused decode path and the commit paths covered, and it would cost the same review for a variant that saves no bytes. Without a GPU to compare against the FP32 default, I judged neither safe. What remains is the minimum plan for whoever builds it: (1) one `BASALT_QWEN4_INDEXER_FP8` reader at the host in `native_qsa_indexer_*` and `qsa_dec_fused`; (2) a device function `idx_row_encode/decode` shared by every writer and reader; (3) the allocation in `kv_plan`/`qsa_state_bytes`/`qsa_state_init` and the arena `page_bytes`; (4) snapshot and checkpoint field widths; (5) the component report (0006) to read the saving back. The CPU reference (`tools/wildfire/indexer_fp8.py`) and the cells in `kv-cells.json` are written against that design, so the patch has its acceptance test waiting.

## 8. Findings that change earlier text
* `docs/SPEC_FP8_INDEXER.md` says the indexer keeps "the top 2,048 blocks"; the source budget `idx_top_k = 2048` is **cells** (`include/.../decode/layout.hpp:46`, selection width `idx_top_k + idx_block - 1` cells, `qsa.hpp:130`), i.e. 512 blocks of 4. `indexer_fp8.py` reports both (512 blocks from the source, 2,048 blocks from the spec text).
* `docs/OVERDRIVE_CAMPAIGN_O_RESULTS.md` section 6: "whether the `kv cuda0` figure contains the indexer keys is unmeasured" is answered by source: it does (section 1). Whether the engine's `kv cuda0` at a serve start (elastic) contains them is a different question, and 0006's line answers it on a GPU cell.
