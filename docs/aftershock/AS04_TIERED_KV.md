# AS-04 research: tiered sparse KV (cold NVFP4 K/V in host RAM, indexer and hot KV resident)

Question (owner, after upstream issues #2107 and #2126): with all 10,240 experts and the FP8 sparse indexer resident, would keeping
only hot NVFP4 K/V in VRAM and fetching the selected cold blocks from host RAM beat expert eviction and the existing KV streaming?
Implement only if real traces show a credible advantage. Upstream's 32-agent budget (#2126) is an extrapolation and is not used here.

**Answer: not implemented.** The traces make the mechanism plausible (selections are block-coherent, reused across verify rows and
across rounds, and the link moves even 768-byte blocks at 21–26 GB/s), but in our deployment there is no remaining capacity deficit
for it to beat: six 262,136-token sessions with DFlash2 now keep all 10,240 experts (AS04_MEMORY.md, `asx-cap2`). Where it would
apply (more than six 262K sessions, or ~1M context), it costs an estimated 3–6% of decode per active long session, paid on the
critical path. The existing streaming mode is not an alternative on our KV format: `--kv nvfp4` is documented "not with
`--kv-resident`" (engine help), so the only fallback today is the expert cache lending its slots.

## Method

- Engine as-trace = as-up1 + `BASALT_QWEN4_QSA_TRACE` (`patches/overclock/astrace`, env-gated; with it unset nothing is allocated or
  launched): every verify window's QSA layers copy their selection (`sel_`, the cells each row attends, before KV streaming would
  resolve them) and row steps into mapped pinned memory with one captured D2H copy per layer, appended to a file after the window's
  sync. `/nix/store/f5lc09fb6qpcnah718r8c1h7d8jd3ihs-basalt-qwen4-as-trace-0.7.2`, bin sha256 `6c49ee43…6a65`.
- Workload (`tools/aftershock/trace_run.py`, job `as04t-trace` 20261209-220327, pass): real prompts made of Basalt source files
  (upstream main `41f19c6d`, 1,556 files) with code-reading questions, greedy, FP32 indexer, `--kv nvfp4`:
  t1 one session ~118K prompt, DFlash2 d8, 768 out (321 windows); t2 the same, native, 512 out (513 windows); t3 one session ~248K,
  d8, 768 out (260 windows); t4 six sessions ~38.5K each, d8, 512 out (220 windows, 3,617 rows).
- Analysis (`tools/aftershock/qsa_trace_analyze.py`, off the GPU queue): per QSA layer (10: layers 3, 7, …, 39), block size B cells,
  hot window W (last W cells resident), LRU device cache of C blocks per layer and stream. Bytes use 680 B per cell per layer for the
  NVFP4 K/V body (our engine's slot accounting; the indexer keys stay resident and are not counted).
- PCIe (`tools/aftershock/pcie_bench.cu`, job `pcie2` 20261209-224200, pass): link Gen4 x16 (host maximum Gen4). Pinned copies
  28.3 GB/s H2D and 28.6 D2H from 4 MiB up; 24 GB/s at 256 KiB; a 4 KiB synchronized copy 5.0 µs median (5.9 p99), 1.96 µs per
  copy pipelined. Zero-copy gather kernel from mapped host memory: 21.2 GB/s for 512 blocks of 768 B (18.6 µs), 25.9 for 8,192;
  26.1–26.2 GB/s at 3–12 KiB blocks.

## Trace results (means over the 10 QSA layers)

Every row selects 2,051 cells (the pack's budget).

| scenario | cold share of selected cells (W=4096) | cold blocks per round, union (B=4 / 16 / 64) | reuse across verify rows (row-sum / union, B=16) | LRU hit, B=16, C=512 / 2048 / 8192 blocks | MB per round, all layers, B=16, no cache / C=2048 / C=8192 |
|---|---:|---|---:|---|---|
| t1 118K d8 | 85% | 829 / 517 / 314 | 1.81 | 31% / 88% / 97% | 56.3 / 7.3 / 1.7 |
| t2 118K native | 87% | 450 / 294 / 190 | 1.00 | 68% / 93% / 97% | 32.0 / 2.3 / 0.9 |
| t3 248K d8 | 86% | 1,022 / 683 / 451 | 1.79 | 13% / 75% / 94% | 74.4 / 19.9 / 4.8 |
| t4 6 x 38.5K d8 | 40% | 218 / 116 / 57 | 1.33 | 61% / 95% / 95% | 12.7 / 0.6 / 0.6 |

Reuse distance (layer 3, B=64, W=4096): of the cold blocks a round needs that were seen before, 49–57% were used in the previous
round, 10–14% two rounds back, 6–8% three back. The hit rates plateau near 95–98% because the rest are first touches.

Caveats: four scenarios of one corpus kind (source code); the batch trace groups rows per slot by consecutive steps; the LRU is an
idealised per-layer cache; bytes are the K/V body only.

## Cost estimate where it would apply

The fetch for a layer can start only after that layer's indexer has selected, and the layer's attention needs it, so it sits on
the critical path (the previous round's selection could prefetch about half of it, which the LRU numbers already credit).

- t3 (248K, d8), B=4, C=2,048 blocks (8,192 cells a layer cached + 4,096 hot = 12,288 of ~248K cells resident, about 95% of that
  session's K/V body, ~1.6 GB, freed): 12.4 MB a round, at ~25 GB/s plus ~10 µs a layer = about 0.6 ms a round. Against a round
  of about 11 ms (derived from t3: 768 tokens in 260 rounds, ~2.8 s of decode after a ~6.9 s prompt read in a 9.74 s request), that
  is about 5–6% decode slowdown for that session.
- t1 (118K, d8), B=16, C=2,048: 7.3 MB, about 0.4 ms a round (about 3%).
- When the full context fits in VRAM the path is bypassed: zero cost, as the owner requires.

## What would reopen it

A workload that does not fit after AS-04: more than six concurrent 262K sessions, or 1M context, where the alternative is expert
eviction. Then the design that the traces support is: indexer keys and the last 4,096 cells resident; cold K/V in pinned host RAM;
a per-layer device cache of ~2,048 4-cell blocks; selected misses fetched by a zero-copy gather kernel launched between the layer's
selection and its attention (one fetch per round for all verify rows, which removes the 1.7–1.9x row duplication); last round's
selection as a prefetch hint; exact (no truncation). A first measurement then would be decode tok/s of that path against the same
load with expert eviction, both unprofiled.
