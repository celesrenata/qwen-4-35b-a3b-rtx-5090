# PHOENIX FEAT-003: context memory model for the UP07 baseline

Scope: bytes per context position and the pooled-context capacity of Qwen4-35B-A3B on one RTX 5090 at the selected baseline `jesdga95/basalt` `a8c99e072946458da9744423202cb2d3795cefa9` (FEAT-001, `UPSTREAM_CORRECTNESS_AUDIT.md`). CPU-only. Nothing here was measured by this workflow; no GPU ran and no engine binary was started.

Evidence tags used in this file:
- **[M]** a number measured on a GPU by an earlier campaign (our own, cited with its document). Prior measurement, not reproduced here.
- **[C]** calculated from engine source or from a [M] number by stated arithmetic. Reproducible on a CPU.
- **[E]** estimated: a [C] calculation that rests on an assumption this workflow could not verify. The assumption is named in the same row.
- **[U]** unknown.

## 1. Inputs

| input | value | tag | source |
|---|---|---|---|
| Cells (positions) demanded, six agents at 256K | 6 x 262,144 = 1,572,864 | given | mission section 1 |
| QSA (full attention) layers | 10 of 40 | [C] | `tools/quantize/kv_alloc.py` geometry; `docs/KV_ALLOCATION_MODEL.md` |
| KV heads x head_dim | 2 x 256 | [C] | same |
| NVFP4 K/V per layer-position | 576 B = 2 heads x 2 arrays x 144 B | [C] | `kernels/kv_q4.hpp`; `KV_ALLOCATION_MODEL.md` |
| Indexer pooled key row | 128 floats = 512 B per `idx_block` = 4 cells, so 128 B per cell and layer | [C] | `decode/layer.cpp` `kv_plan`, `qsa_state_bytes` at `a8c99e07` (`p.pooled_rows = max_cells / idx_block + 2`, `idx_dim * 4`) |
| RoPE tables | 32 pairs x 4 B x 2 = 256 B per cell, once per state that owns the table | [C] | `qsa_state_bytes`: `max_cells * (n_rot / 2) * 4 * 2` |
| Cell scores | 4 B per cell per session | [C] | `kv_alloc.py` `SESSION_BUFFER_BYTES_PER_CELL` (from `qsa_buffers_bytes`) |
| MTP drafter K/V | one QSA layer, persistent (`ring = -1`): 576 B + 128 B unused indexer row per cell | [C] | `docs/KV_ALLOCATION_MODEL.md` "MTP, verified" |
| Fixed per extra session | 66,198,272 B (GDN 30 layers + 10 QSA states without RoPE + PLE history) | [C] | `session.cpp` `slot_state_bytes`, value from `docs/HAWKEYE_ALLOCATION.md` section 5 |
| Window planner constants | verify 96 MiB, lazy kernels 96 MiB, batch rows 336 MiB, slot windows 24 MiB, rollback GDN snapshot 62.8 MiB | [C] | `kv_alloc.py` `planner_reserve_bytes` |
| Card | RTX 5090, 32,607 MiB (31.843 GiB) reported by `nvidia-smi` | [M] | `docs/VRAM_BUDGET.md` |
| Free VRAM at zero context, all 10,240 experts resident, 1,024 MiB reserve kept | 10,046 MiB | [M] | `docs/COMBUSTION_CAMPAIGN_R_RESULTS.md` "Derived context pool"; pin `53aa09a6`, MTP loaded, desktop graphics held about 1.13 GiB |
| Measured NVFP4 slopes | main 7,310 B/position + 73,575,424 B fixed; MTP draft 705 B/position + 3,552 B | [M] | `docs/OVERDRIVE_CAMPAIGN_O_RESULTS.md` section 6 (four points, exact fits) |

## 2. Reproducing the 8,015 B/position slope and the 1.314M pool

Formulas:

```
slope_measured = 7,310 (main) + 705 (MTP draft)                 = 8,015 B/position   [M]
pool_single    = floor(free / slope) = floor(10,046 MiB x 1,048,576 / 8,015) = 1,314,285 positions   [C on an M input]
```

Decomposition of the measured 7,310 B (main) and 705 B (draft) into engine allocations. The `kv_alloc.py` derivation reproduces all but 10 B and 1 B per position:

| term | main B/position | MTP draft B/position | tag |
|---|---:|---:|---|
| K/V payload (10 layers x 576 / 1 layer x 576) | 5,760 | 576 | [C] |
| Indexer pooled keys (10 x 128 / 1 x 128) | 1,280 | 128 | [C] |
| RoPE cos and sin | 256 | 0 (the drafter shares its session's table) | [C] |
| Cell scores | 4 | 0 | [C] |
| Subtotal, `kv_alloc.per_position_bytes('nvfp4')` | 7,300 | 704 | [C], total 8,004 |
| Residual to the measurement | 10 | 1 | [C] |
| Measured | 7,310 | 705 | [M] |

The residual is one page-table byte per cell and layer (a page is 4 cells, 4 B per entry), 10 layers for the main state and 1 for the drafter. This is a [C] reading that fits both numbers exactly. The pre-baseline source confirms it: commit `4524b6c0` ("whole-VRAM QSA states share one identity page table per device") states that every QSA state "carved its own" `(max_cells / 4) x 4 B` table, "1 MiB a layer and 10 MiB a slot at 1M context" [V, commit message].

Reproduction checks run in this step (`tools/quantize/kv_alloc.py` imported, plus arithmetic): `per_position_bytes('nvfp4')` sums to 8,004; `10,046 MiB / 8,015 B = 1,314,285.03` positions; the six-slot method of `docs/KV_SIX_AGENT_POOL.md` gives 1,200,290 positions (drafter by pool use) and 1,163,032 (drafter fully resident) from the same inputs, equal to that document. The "about 1.314M" figure is therefore the single-session division of a measured free figure by a measured slope. It is not a six-session capacity: it omits five extra sessions, the batch windows and the granule rounding (section 5).

## 3. What changes at the new baseline `a8c99e07` [C, source-derived]

| change | commit | effect on bytes | tag |
|---|---|---|---|
| One identity page table per (device, pages, multiplier) instead of one per QSA state | `4524b6c0` (in the baseline, not in `53aa09a6` or `bd262913`) | removes 1 B per cell per QSA state: 10 B (main) and 1 B (drafter) per position, 11 B in all. Slope 8,015 to 8,004 B/position | [C] |
| Every layer's pooled indexer keys share one row-interleaved range with the session's K/V group; row r of layer t at row `r * layers + t`; applies when `page_size == idx_block` (4 == 4 for Qwen4) | `c4beef52` (the pooled indexer layout of FEAT-001) | bytes per cell unchanged (512 B row per 4 cells, still FP32). Removes 10 per-layer mapped ranges per session, which lowers the granule rounding bound (section 5). The commit message reports the first backing of one slot at 1M context, `--kv int8`, falling from 106 MiB to 78 MiB (maintainer figure, not reproduced) | [C] bytes; [E] granule effect |
| Indexer key row still FP32, 128 floats | unchanged | the 1,280 B/position indexer term is not reduced upstream. FP8 or coarser pooling remains an engine change we would write (`HAWKEYE_ALLOCATION.md`: 1,280 to 330 or 320 B) | [C] |
| HC8: R0 and R0D carry an `hc8` section (377,236,736 B = 359.7 MiB). On one GPU without `hc_fp8` the loader holds the hyper-connection down and up matrices only as their 8-bit copies and leaves the BF16 form out of the weight arena (`load/layer_plan.cpp` lines 98-110, `hc8_only()` returns true) | present in `bd262913` and `a8c99e07` | a fixed weight-side term. It does not scale with context | [C] source read; residency never observed [U] |
| W4A16 tensor-core tiles for all-resident 2048 x 512 NVFP4 routed experts | `e87ee046` (FEAT-002) | no weight bytes added by source; any per-kernel workspace [U]. The 10,046 MiB free figure predates it, so free VRAM at this baseline is unmeasured | [U] |
| DFlash 2 plan counts what load and bind allocate | `68d371fe` | the 100,712,448 B planner under-count in `HAWKEYE_ALLOCATION.md` / `DFLASH2_INTEGRATION.md` (found at `bd262913`) is closed at the baseline for the plan; the DFlash 2 totals in section 6 use the older constants and are labelled so | [C] |

### What the three NVFP4 batch PRs change in memory [C, diffs read]

PR heads from FEAT-002: #1494 `5d2eff8b936f4ceb9051a7509d0b22416dcccdc9`, #1445 `bb0270b3072124695c035294e596919919582046`, #1554 `12188917f1fd661dd59e5cf9653580fc773e1998`. Allocation-related added lines in `src` and `include` against each merge-base (grep for `cudaMalloc`, `device_alloc`, `scratch_bytes`, `_floats`, `kWindow`):
- #1494: none. It adds shared-memory tile sizes (`NVFP4_TILE_BYTES` = 2,304 B raw rows + 512 B scales per tile), not device allocations. Layout of the pooled indexer and K/V is untouched.
- #1554: none.
- #1445: one use of the existing `qsa_decode_attn_scratch_floats(cap, s)` as a stride. No new allocation.

The memory consequence is indirect. At the baseline, `kv_has_batch_kernels` refuses NVFP4 and every NVFP4 slot runs a solo window in turn (`cli/kv_batch.hpp`, `serve/verify.cpp:181`, FEAT-001/002 [V]). If an NVFP4 slot takes turns, the batch-window rows (336 MiB) and slot windows (24 MiB) may not be carved [H]. `kv_alloc.py` charges them for any run with 2 or more slots. With one of the PRs they are real for NVFP4, so the 360 MiB line in section 5 is the right charge for the candidates and possibly an over-charge for the unpatched baseline.

## 4. Capacity at one session [E]

| assumption | slope | positions that fit in 10,046 MiB | tag |
|---|---:|---:|---|
| the measured slope at pin `53aa09a6` | 8,015 | 1,314,285 | [C on M] |
| baseline slope, page tables removed | 8,004 | 1,316,091 | [E]: assumes the 10,046 MiB free figure still holds at the baseline (`e87ee046`, 0.7.0 prefill and `hc8` handling not re-measured) |

The difference is 1,806 positions (0.14%). The baseline does not change single-session capacity materially.

## 5. Six agents at 256K: required bytes and gaps

Demand D = 1,572,864 positions. Every row adds to the rows above it. "Free" is the 10,046 MiB [M] of section 1, which already contains one session's fixed state; rows therefore add five extra sessions. Slope 8,004 B/position from section 2 (rope charged per position of every session, the conservative convention of `KV_SIX_AGENT_POOL.md`).

| row | added bytes | added MiB | cumulative MiB | gap to 10,046 MiB | positions that fit (this row's cumulative fixed) | tag |
|---|---:|---:|---:|---:|---:|---|
| A. slope x D = 8,004 x 1,572,864 | 12,589,203,456 | 12,006.0 | 12,006.0 | 1,960.0 MiB short | 1,316,091 (219,348 per agent) | [C] |
| B. five more sessions' fixed state, 5 x 66,198,272 | 330,991,360 | 315.7 | 12,321.7 | 2,275.7 MiB short | 1,274,738 (212,456 per agent) | [C] |
| C. batch windows, 336 + 24 MiB (only when slots share windows) | 377,487,360 | 360.0 | 12,681.7 | 2,635.7 MiB short | 1,227,575 (204,596 per agent) | [C] |
| D. granule rounding bound, 5 sessions x 4 ranges x 6 MiB | 125,829,120 | 120.0 | 12,801.7 | 2,755.7 MiB short (2.69 GiB) | 1,211,854 (201,976 per agent) | [E] |

Row D: the model charges one unused step of 6 MiB (8 MiB step minus a 2 MiB granule) per mapped range per session. `kv_alloc.py` counts 14 ranges per session before `c4beef52` (1 grouped K/V, 10 indexer, 1 drafter, 2 RoPE); after it the 10 indexer ranges join the K/V group range, leaving 4. The granule size (2 MiB) and the drafter's range count are assumptions, so row D is [E]. With the old 14 ranges the same row would add 420 MiB instead of 120 MiB.

Bounds:
- If extra sessions borrow the first state's RoPE tables (`slot_state_bytes` omits them, per `HAWKEYE_ALLOCATION.md`), rows A to D drop by 5 x 262,144 x 256 B = 335,544,320 B (320.0 MiB), and the row D gap becomes 2,435.7 MiB [E].
- A pure-source cross-check by the `KV_SIX_AGENT_POOL.md` method (32 GiB nominal card, 20.5 GiB weights, 1 GiB reserve, drafter by pool use) with the baseline granule bound: required 13,782,012,864 B (13,143.6 MiB), available 10,752.0 MiB, short 2,391.6 MiB, 1,249,036 positions fit. With the card's real 32,607 MiB it is short 2,552.6 MiB. The weights would have to be at most 18.16 GiB [C]. The older pin gave 1,200,290 positions and 2,751.6 MiB; the baseline gain is the 360 MiB of granule bound only.
- The two methods bracket the gap at 2.3 to 2.8 GiB. Both say that six full 256K contexts of NVFP4 KV with the persistent MTP drafter, FP32 indexer rows and R0 weights do not fit in 32 GiB [C]. The mission lists six 256K allocations as "where feasible"; this model says infeasible without a byte-level change (sections 6 and 7).

## 6. Levers and what each is worth at D = 1,572,864 [C, arithmetic on cited rows]

| lever | bytes at D | MiB | status | tag |
|---|---:|---:|---|---|
| FP8 pooled indexer, 950 B/position row-scaled (`HAWKEYE_ALLOCATION.md`) | 1,494,220,800 | 1,425.0 | an engine change we would write; not in any upstream commit read; accuracy gate unrun | [C] |
| DFlash 2 BF16 replaces MTP head and draft K/V (six sessions at D: 1,095.6 vs 1,336.5 MiB, `dflash2_capacity.py`) | 252,616,704 | 240.9 | uses bd262913 constants; the baseline plan counts more terms (`68d371fe`) than that tool, and R0D's BF16 section is read as stored, so the 753.7 MiB weight term stands | [C], baseline plan [U] |
| Drafter K/V as a ring (not resident) | up to 1,107,296,256 (the persistent drafter's 704 x D) | up to 1,056 | the elastic-versus-resident question of `KV_SIX_AGENT_POOL.md` is open; `ring = -1` says resident at the pin | [H] |
| Extra sessions borrow RoPE (section 5 bound) | 335,544,320 | 320.0 | source says `slot_state_bytes` omits RoPE; whether it is allocated elsewhere is [U] | [E] |
| Shared range from `c4beef52` | 377,487,360 (14 to 4 ranges, six slots) | 360.0 | in the baseline | [E] |

Sum of the first two (FP8 indexer, DFlash 2 in place of MTP) is 1,665.9 MiB, against a 2,275.7 MiB row B gap: still 609.8 MiB short before windows and rounding [C]. `HAWKEYE_ALLOCATION.md` computes a 256.7 MiB shortfall for the same two levers plus NVFP4 DFlash2 weights at a single session; the difference is the five extra sessions' state (section 5). No lever set tested here reaches six 256K contexts. Reducing the demand is the other option: the pool holds 1,211,854 to 1,316,091 positions, 1.0 to 1.3 million, which is 4.6 to 5.0 contexts of 256K, or six contexts of about 200,000 to 219,000 tokens.

## 7. Open items and what would settle them

1. [U] The free VRAM at the baseline (10,046 MiB was measured at `53aa09a6`, before 0.7.0 `hc8` and W4A16 expert handling). Settled by one `cudaMemGetInfo` reading at load in an authorised window (`PHOENIX_QUALIFICATION_PLAN.md`, stage 2).
2. [U] Whether the NVFP4 baseline allocates batch windows when slots take turns (section 3). Settled by the engine's own alloc breakdown (`tools/wildfire/alloc_breakdown.py`) in the same window.
3. [U] Granule size and the drafter's mapped-range count (section 5, row D). Settled by one capacity point at two positions of the same session.
4. [U] RoPE and cell-score allocation for sessions past the first (section 5 bound).
5. [U] Whole-card measured slope: Campaign O sampled 7,350 B/position against 8,015 from allocation lines at 0.5 s sampling; it could not resolve the 156 MiB difference (`OVERDRIVE_CAMPAIGN_O_RESULTS.md` section 6).
6. [U] Pack-side `hc8` residency at 359.7 MiB is source-read; no log line was seen at the baseline.

## 8. Measurement checklist and revised slopes (IGNITION, for later HAWKEYE FP8 work)
**The 1.212 to 1.316 million position pool is a prediction [C, E], not a measured capacity.** Nothing in this file is measured at the baseline. Stage 1 (`IGNITION_STAGE1_PLAN.md`, cells M-01 to M-11) records the items below, keeps the 1,024 MiB free-VRAM reserve and never allocates six x 262,144 positions:
- [ ] baseline GPU memory before load
- [ ] model load allocations
- [ ] actual free VRAM after load (replaces the 10,046 MiB figure from pin `53aa09a6`)
- [ ] fixed runtime allocations
- [ ] per-slot backing
- [ ] NVFP4 cache allocation at two positions of one session (gives the slope)
- [ ] pool granularity
- [ ] batch-window allocation
- [ ] DFlash2 allocations (R0D)
- [ ] PLE residency
- [ ] expert residency

Revised slope derivation, reproduced by `tools/phoenix/memory_slopes.py` (tested in `tests/phoenix/test_gen_stage1_plan.py`): per-position bytes main 7,310 + draft 705 = 8,015 [M]; 8,004 at the baseline after page tables [C]. Required bytes for D positions over S sessions: `fixed[U] + (S - 1) x 66,198,272 + D x 8,004 + batch windows 360 MiB [E] + granule bound 120 MiB [E]`. The fixed part, pool granularity and the batch-window allocation are unknowns to measure, not assumptions. At six x 256K (D = 1,572,864) the required total is 12,801.7 MiB against 10,046 MiB free: **deficit 2.34 to 2.69 GiB** (2,391.6 to 2,755.7 MiB across the two methods) [C, E]. An FP8 pooled indexer saves 950 B per position, 1,425.0 MiB at that demand, which alone does not close it. After the window, replace each [U] with its measured value and rerun the script.

Sibling documents: `GRIDLOCK_SOURCE_ANALYSIS.md` (why NVFP4 takes turns at the baseline), `NVFP4_BATCHING_PR_COMPARISON.md`, `DFLASH2_UPSTREAM_ANALYSIS.md`, `PHOENIX_QUALIFICATION_PLAN.md`, and the pre-existing `../KV_ALLOCATION_MODEL.md`, `../KV_SIX_AGENT_POOL.md`, `../VRAM_BUDGET.md`, `../HAWKEYE_ALLOCATION.md`.

## 9. Stage 1 measured inputs (RTX 5090, esnixi, engine `8ca94396`)
Source: `STAGE1_RESULTS.md`, Memory section, cells M-01 to M-11 and the engine logs of the same runs. Sections 1 to 8 above are left as written (the pre-Stage-1 prediction). `tools/phoenix/memory_slopes.py --measured` recomputes with the rows below; `STAGE1_MEASURED` holds the numbers.
| input | model (sections 1 to 8) | measured | tag | note |
|---|---|---|---|---|
| Fixed state per extra session | 66,198,272 B | 66,186,752 B | [M] | engine `load: kv slot` lines, slots 1 to 63; 11,520 B lower |
| Main K/V slope, `--kv fp16` | not modelled (NVFP4 only) | 22,020 B/position, fixed 73,591,296 B | [M] | exact two-point fit, 1,024 and 32,768 cells; equals 10 x 2,048 + 1,280 + 256 + 4, so the page-table byte is absent at the baseline |
| MTP draft K/V slope, `--kv fp16` | not modelled | 2,176 B/position, fixed 3,488 B | [M] | exact at 1,024, 8,192 and 32,768 cells; the fixed part is 64 B below the model's 3,552 |
| MTP draft K/V, `--kv nvfp4` | 705 B/position + 3,552 B (pin), 704 at the baseline | 5,770,720 B at 8,192 cells | [M] | equals the model's fixed 3,552 + 8,192 x 704 exactly; one point only, the fixed part is assumed |
| Main K/V slope, `--kv nvfp4` | 7,300 B/position at the baseline [C] | not measured | [U] | M-06 ran with `--kv fp16`, so the NVFP4 two-point allocation was not taken |
| Free VRAM at zero context | 10,046 MiB | 11,066 MiB whole-device minimum free (S1-01, MTP, 10,240 experts resident, 1,024 cells); 10,042 MiB after the 1,024 MiB reserve | [M] | the 10,042 assumes the model's 10,046 is net of the reserve; baseline used 996 MiB |
| Verify window | 96 MiB | 97.8 to 98.1 MiB (window up to 4 tokens); 148.2 MiB (16 tokens); 1,155.1 MiB (256 tokens, 64-slot serve) | [M] | engine `verify: window` lines |
| Prompt-chunk buffers in serve | batch rows 336 MiB, slot windows 24 MiB | 0.34 GiB "of its own, lends no cache slot" | [M] | engine rounds to 0.01 GiB; slot windows not separated |
| DFlash2 BF16 weights | 753.7 MiB | 790,757,456 B (754.1 MiB) device, section 790,326,352 B | [M] | engine `dflash2: weights` line |
| Pool granularity, drafter range count | [U] | not measured | [U] | M-07 repeated the 32K allocation, it did not take a second position |

Effect (`compute_measured`): free after reserve 10,042 MiB (4 MiB below the model), pool after the row D fixed terms 1,211,338 positions (516 fewer than 1,211,854), six x 256K deficit 2,759.6 MiB (model 2,755.7). The conclusion of section 5 is unchanged: six full 256K contexts do not fit. The engine's own elastic-KV estimate with the whole expert cache displaced (`serve: elastic KV: about N cells fit`) is 524,288 cells for 64 x 8,192 and 1,006,080 cells for 64 x 32,768 (fp16 KV, MTP). It is an engine estimate, not an allocation test, and it counts expert-cache slots as reclaimable.
