# LV-01 BASIN: full-history tiered KV (FEAT-001)

Engine: Basalt branch `lv01-basin` (patches `patches/overclock/lv01/` on top of arm F). Opt-in: `--kv nvfp4 --kv-resident N` (N cells of hot K/V per QSA layer per slot, minimum 20,480). Without `--kv-resident` the engine is arm F.

Storage: exact NVFP4 K/V codes and scales for every cell live in a pinned, device-mapped host copy per QSA layer per state (identity layout, 4-cell pages = one indexer block). VRAM holds N cells of pages and a page table. The full-history indexer stays in VRAM and grows with context; GPU memory is not constant in context length. Host bytes are the complete K/V of every state (sessions x 10 QSA layers x max context x 680 B per cell per layer).

Mechanism (existing kv_stream, extended to NVFP4): after top-k, a device-side resolve (one block per map) stamps hits, claims misses once, picks CLOCK victims that never include a block used in the same call, then a zero-copy gather copies missed blocks from the host copy. One resolve call covers all rows of a verification window (the row union). All in-graph, no CPU sync.

FEAT-001 changes: fused prelude for streamed NVFP4/Q4_0 (appends write host always, VRAM slot only if resident); segment (batch) windows accept streamed Q4_0/NVFP4 (copy_seg q4 runs); `kv_has_batch_kernels` true for streamed q4; pinned K/V freed only after `cudaDeviceSynchronize`; `BASALT_QWEN4_BASIN_STATS=1` logs per-state counters (calls, lookups, misses, hits, overflow) and reports resolve overflow; `BASALT_QWEN4_BASIN_FAIL_HOSTALLOC=N` fails the Nth pinned K/V allocation; a record-time warning when a window could need more blocks than slots.

Ordering: a drafted row later rejected leaves host cells past the committed length; no reader names a cell beyond its sequence length and a block copied whole carries only unread cells past the end. `kv_stream_reset` (qsa_state_zero, restore) clears the map; the host copy is not cleared.

Tests: `tools/leviathan/jobs/job_lv01_smoke.sh` (kv_stream_parity NVFP4 single/segment/8-row union, then `lv01_smoke.py` resident vs streamed serve).
