# Six-agent shared KV pool at 262,144 positions per agent
Code: `tools/wildfire/kv_pool_derive.py` (tests: `tests/wildfire/test_kv_pool_derive.py`). Inputs: `tools/quantize/kv_alloc.py` ([D], engine source, see `docs/KV_ALLOCATION_MODEL.md`)
and, when it exists, `tools/wildfire/kv_measure.py` fits from the wf-01-fl04-v2 runs ([M]). The native KV representation is not modified.
## Method
`pooled positions = floor((VRAM - weights - reserve - fixed) / marginal bytes per position)`, with VRAM 32 GiB, weights 20.5 GiB (the task's figure; the R0 pack's measured GPU
weights are 20.060 GiB + 0.275 GiB MTP, `docs/KV_ALLOCATION_MODEL.md`), reserve 1 GiB (the `--vram-reserve-mib 1024` FIRST LIGHT used). Six sessions each reserve
rope tables and cell scores at their own full context, so those two terms are charged at 6 x 262,144 positions and not by pool use. Everything else per position
(K/V payload, FP32 indexer keys of 128 B per position and layer, the drafter's K/V and its unused indexer rows) is shared. Whether the drafter's K/V is elastic or fully resident
at each session's context is not established (`ring = -1` in `mtp/load.cpp`); both cases are computed. `derived` means read from source, `measured` means a >= 2-capacity fit.
**Status: every term below is `derived` until the wf-01-fl04-v2 experiment is authorized and run; regenerate with `python3 tools/wildfire/kv_pool_derive.py --write` (add `--measured fits.json`).**
FP16 KV for the whole demand needs 31.9 to 35.1 GiB and cannot fit; the question is how far NVFP4 gets.
## Derivation
### fp16, drafter by pool use

Demand: 6 agents x 262,144 = 1,572,864 positions. Labels used: derived.

| term | label | bytes | MiB |
|---|---|---:|---:|
| VRAM | given | 34,359,738,368 | 32,768.0 |
| minus weights (20.5 GiB) | given | -22,011,707,392 | -20,992.0 |
| minus reserve (1.0 GiB) | given | -1,073,741,824 | -1,024.0 |
| minus session_context_arrays (rope + cell scores, every session at its full context) | derived | -408,944,640 | -390.0 |
| minus gdn_recurrent_and_conv x 6 sessions | derived | -395,182,080 | -376.9 |
| minus ple_history x 6 sessions | derived | -1,769,472 | -1.7 |
| minus qsa_indexer_tail_dead x 6 sessions | derived | -185,280 | -0.2 |
| minus granule_waste_max | derived | -528,482,304 | -504.0 |
| minus verify_windows | derived | -100,663,296 | -96.0 |
| minus lazy_kernels | derived | -100,663,296 | -96.0 |
| minus batch_window_rows | derived | -352,321,536 | -336.0 |
| minus slot_windows | derived | -25,165,824 | -24.0 |
| minus rollback_gdn_snapshot | derived | -65,863,680 | -62.8 |
| **free for pooled K/V** | | 9,295,047,744 | 8,864.4 |

| per-position term | label | bytes |
|---|---|---:|
| backbone_kv_payload | derived | 20,480 |
| backbone_indexer_keys | derived | 1,280 |
| mtp_kv_payload | derived | 2,048 |
| mtp_indexer_keys_unused | derived | 128 |
| **marginal bytes per pooled position** | | 23,936 |

Pooled positions = floor(9,295,047,744 / 23,936) = **388,329** (64,721 per agent). Full demand 1,572,864: **does not fit**; needs 35.06 GiB, shortfall 26.41 GiB. No weight budget makes the demand fit at this reserve.

### fp16, drafter fully resident

Demand: 6 agents x 262,144 = 1,572,864 positions. Labels used: derived.

| term | label | bytes | MiB |
|---|---|---:|---:|
| VRAM | given | 34,359,738,368 | 32,768.0 |
| minus weights (20.5 GiB) | given | -22,011,707,392 | -20,992.0 |
| minus reserve (1.0 GiB) | given | -1,073,741,824 | -1,024.0 |
| minus session_context_arrays (rope + cell scores, every session at its full context) | derived | -408,944,640 | -390.0 |
| minus gdn_recurrent_and_conv x 6 sessions | derived | -395,182,080 | -376.9 |
| minus ple_history x 6 sessions | derived | -1,769,472 | -1.7 |
| minus qsa_indexer_tail_dead x 6 sessions | derived | -185,280 | -0.2 |
| minus granule_waste_max | derived | -528,482,304 | -504.0 |
| minus verify_windows | derived | -100,663,296 | -96.0 |
| minus lazy_kernels | derived | -100,663,296 | -96.0 |
| minus batch_window_rows | derived | -352,321,536 | -336.0 |
| minus slot_windows | derived | -25,165,824 | -24.0 |
| minus rollback_gdn_snapshot | derived | -65,863,680 | -62.8 |
| minus mtp_kv_payload (drafter fully resident at agents x ctx) | derived | -3,221,225,472 | -3,072.0 |
| minus mtp_indexer_keys_unused (drafter fully resident at agents x ctx) | derived | -201,326,592 | -192.0 |
| **free for pooled K/V** | | 5,872,495,680 | 5,600.4 |

| per-position term | label | bytes |
|---|---|---:|
| backbone_kv_payload | derived | 20,480 |
| backbone_indexer_keys | derived | 1,280 |
| **marginal bytes per pooled position** | | 21,760 |

Pooled positions = floor(5,872,495,680 / 21,760) = **269,875** (44,979 per agent). Full demand 1,572,864: **does not fit**; needs 31.88 GiB, shortfall 26.41 GiB. No weight budget makes the demand fit at this reserve.

### nvfp4, drafter by pool use

Demand: 6 agents x 262,144 = 1,572,864 positions. Labels used: derived.

| term | label | bytes | MiB |
|---|---|---:|---:|
| VRAM | given | 34,359,738,368 | 32,768.0 |
| minus weights (20.5 GiB) | given | -22,011,707,392 | -20,992.0 |
| minus reserve (1.0 GiB) | given | -1,073,741,824 | -1,024.0 |
| minus session_context_arrays (rope + cell scores, every session at its full context) | derived | -408,944,640 | -390.0 |
| minus gdn_recurrent_and_conv x 6 sessions | derived | -395,182,080 | -376.9 |
| minus ple_history x 6 sessions | derived | -1,769,472 | -1.7 |
| minus qsa_indexer_tail_dead x 6 sessions | derived | -185,280 | -0.2 |
| minus granule_waste_max | derived | -528,482,304 | -504.0 |
| minus verify_windows | derived | -100,663,296 | -96.0 |
| minus lazy_kernels | derived | -100,663,296 | -96.0 |
| minus batch_window_rows | derived | -352,321,536 | -336.0 |
| minus slot_windows | derived | -25,165,824 | -24.0 |
| minus rollback_gdn_snapshot | derived | -65,863,680 | -62.8 |
| **free for pooled K/V** | | 9,295,047,744 | 8,864.4 |

| per-position term | label | bytes |
|---|---|---:|
| backbone_kv_payload | derived | 5,760 |
| backbone_indexer_keys | derived | 1,280 |
| mtp_kv_payload | derived | 576 |
| mtp_indexer_keys_unused | derived | 128 |
| **marginal bytes per pooled position** | | 7,744 |

Pooled positions = floor(9,295,047,744 / 7,744) = **1,200,290** (200,048 per agent). Full demand 1,572,864: **does not fit**; needs 11.34 GiB, shortfall 2.69 GiB. Weights would have to be at most 17.81 GiB for the demand to fit.

### nvfp4, drafter fully resident

Demand: 6 agents x 262,144 = 1,572,864 positions. Labels used: derived.

| term | label | bytes | MiB |
|---|---|---:|---:|
| VRAM | given | 34,359,738,368 | 32,768.0 |
| minus weights (20.5 GiB) | given | -22,011,707,392 | -20,992.0 |
| minus reserve (1.0 GiB) | given | -1,073,741,824 | -1,024.0 |
| minus session_context_arrays (rope + cell scores, every session at its full context) | derived | -408,944,640 | -390.0 |
| minus gdn_recurrent_and_conv x 6 sessions | derived | -395,182,080 | -376.9 |
| minus ple_history x 6 sessions | derived | -1,769,472 | -1.7 |
| minus qsa_indexer_tail_dead x 6 sessions | derived | -185,280 | -0.2 |
| minus granule_waste_max | derived | -528,482,304 | -504.0 |
| minus verify_windows | derived | -100,663,296 | -96.0 |
| minus lazy_kernels | derived | -100,663,296 | -96.0 |
| minus batch_window_rows | derived | -352,321,536 | -336.0 |
| minus slot_windows | derived | -25,165,824 | -24.0 |
| minus rollback_gdn_snapshot | derived | -65,863,680 | -62.8 |
| minus mtp_kv_payload (drafter fully resident at agents x ctx) | derived | -905,969,664 | -864.0 |
| minus mtp_indexer_keys_unused (drafter fully resident at agents x ctx) | derived | -201,326,592 | -192.0 |
| **free for pooled K/V** | | 8,187,751,488 | 7,808.4 |

| per-position term | label | bytes |
|---|---|---:|
| backbone_kv_payload | derived | 5,760 |
| backbone_indexer_keys | derived | 1,280 |
| **marginal bytes per pooled position** | | 7,040 |

Pooled positions = floor(8,187,751,488 / 7,040) = **1,163,032** (193,838 per agent). Full demand 1,572,864: **does not fit**; needs 10.31 GiB, shortfall 2.69 GiB. Weights would have to be at most 17.81 GiB for the demand to fit.

## Reading the result
The `Weights would have to be at most` figure (when present) is the weight budget at which the whole demand fits with the same reserve; compare it with the 20.5 GiB used here. The two drafter cases bound the unresolved elastic-versus-resident question; FL-04 v2's `draft_bytes` fits (marginal bytes per position at several capacities does not settle it by itself: a fully resident drafter shows up as the same marginal either way, so it is settled by the nvidia-smi footprint at a capacity where the session has not yet filled its context).
