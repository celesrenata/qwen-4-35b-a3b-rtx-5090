# LV-01 BASIN: full-history tiered sparse KV (FEAT-001..004)

Engine: Basalt branch `lv01-basin` (patches `patches/overclock/lv01/` on top of arm F). Opt-in: `--kv nvfp4 --kv-resident N` (N cells of hot K/V per QSA layer per slot, minimum 20,480). Without `--kv-resident` the engine is arm F.

Storage: exact NVFP4 K/V codes and scales for every cell live in a pinned, device-mapped host copy per QSA layer per state (identity layout, 4-cell pages = one indexer block). VRAM holds N cells of pages and a page table. The full-history indexer stays in VRAM and grows with context; GPU memory is not constant in context length. Host bytes are the complete K/V of every state: sessions x 10 QSA layers x max context x 576 B per cell per layer for NVFP4 (2 KV heads x (K + V) x 144 B). Measured: 0.35 GiB for one 65,536-cell state.

Mechanism (existing kv_stream, extended to NVFP4): after top-k, a device-side resolve (one block per map) stamps hits, claims misses once, picks CLOCK victims that never include a block used in the same call, then a zero-copy gather copies missed blocks from the host copy. One resolve call covers all rows of a verification window (the row union). All in-graph, no CPU sync.

FEAT-001 changes: fused prelude for streamed NVFP4/Q4_0 (appends write host always, VRAM slot only if resident); segment (batch) windows accept streamed Q4_0/NVFP4 (copy_seg q4 runs); `kv_has_batch_kernels` true for streamed q4; pinned K/V freed only after `cudaDeviceSynchronize`; `BASALT_QWEN4_BASIN_STATS=1` logs per-state counters (calls, lookups, misses, hits, overflow) and reports resolve overflow; `BASALT_QWEN4_BASIN_FAIL_HOSTALLOC=N` fails the Nth pinned K/V allocation. (The record-time warning was replaced by a start-time refusal in patches 0007/0008; see Review fixes.)

Ordering: a drafted row later rejected leaves host cells past the committed length; no reader names a cell beyond its sequence length and a block copied whole carries only unread cells past the end. `kv_stream_reset` (qsa_state_zero, restore) clears the map; the host copy is not cleared.

Tests: `tools/leviathan/jobs/job_lv01_smoke.sh` (kv_stream_parity NVFP4 single/segment/8-row union, then `lv01_smoke.py` resident vs streamed serve).

## Results (2026-12-10)

Engine `basalt-lv01`: /nix/store/ngkgcg29w58s3sq0igm50aas024pd5qr-basalt-qwen4-lv01-0.7.2, bin/basalt sha256 baf9fdf56fb495bf1a3caeec8bc7d937da982764ccb6399e1c5099e6c15b887f.
Tests `basalt-lv01-tests`: /nix/store/1s03qzdfr87ai4nfis2y3mxs2fry8vz2-basalt-qwen4-lv01-tests-0.7.2 (all 132 CPU tests pass in its check phase; kv_stream_parity sha256 88b6e7b9d5adee1dba05b9bebc35f2c6f2691a161299b857b08821f5ac3ec902).

gpuq `20261210-111232-lv01-smoke`: succeeded, verdict pass.
- kv_stream_parity: the single form is bitwise equal for INT8, FP16, Q4_0 and NVFP4, and ring restore/save are identical. The segment form is bitwise equal to the resident pools and to the solo path for INT8, Q4_0 and NVFP4. The 8-row union test on 1,024 slots (union up to 693 blocks, 123 rounds) never evicted a block another row needed; overflow 0.
- Serve with `--kv nvfp4 --kv-resident 20480 --max-context 65536 --spec 0` and 38,914-token prompts. Engine line: "KV streaming: 20480 of 65536 cells per QSA layer in VRAM, the K/V in 0.35 GiB of pinned RAM". Batch windows ran with streamed K/V (a 2-row window was captured). Device counters over 40 state reports: 5,880 resolve calls, 3,060,460 block lookups, 169,383 misses (94.5% hit), overflow 0. Solo, warm concurrent and cold concurrent answers are byte-equal to the resident answers. Arm F (dcf154e8...) resident output is byte-equal to lv01 resident output.
- `BASALT_QWEN4_BASIN_FAIL_HOSTALLOC=1`: the start exits 1 with "KV streaming: cannot pin 0.04 GiB of RAM for a layer's KV copy ...; session_init failed", no crash.

Earlier attempts:
- `20261210-023435-lv01-smoke` unsuccessful: illegal memory access in copy_seg_kernel for streamed 4-bit slots (runs_q4 called the host-only kv_q4_bytes_per_head from device code, nvcc warning #20011). Its serve grader also read server.out instead of the engine's engine.log.
- `20261210-053323-lv01-sanitize` unsuccessful: the CUDA 13.5 compute-sanitizer aborts at start on esnixi (protobuf descriptor check, even on /bin/true).
- `20261210-062133-lv01-sanitize2` (CUDA 13.3 sanitizer) located the copy_seg_kernel bad reads; fixed in patch 0004.

# FEAT-002: observability, geometry and the miss path
## Basin summary line
With `BASALT_QWEN4_BASIN_STATS=1` each streamed state's counters are read from the device's own ctl block (one synchronous read per state, at map reset for a new sequence and at release, never per layer per window), logged as before, and followed by a running summary over all states reported so far:
`basin: layers=N misses=M lookups=K hit=P% h2d_bytes=B blocks/round=R overflow_states=O`
`h2d_bytes` = misses x `kv_block_bytes` of one block (K+V, one layer, 4 cells; measured 2,304 B for NVFP4, from 576 B per cell). `blocks/round` = misses / resolve calls (one call per layer per window). The smoke grader requires the last summary line to equal the sum of the per-state lines.
## Geometry: how many hot cells
The resolve unit is fixed at one indexer block of 4 cells (the AFTERSHOCK B=4 winner). `--kv-resident N` is the hot cells per QSA layer per slot (floor 20,480 = 5,120 blocks); the per-layer map is unchanged. Hit rates replayed from the AFTERSHOCK traces (`/var/lib/foxfire/leviathan/lv01/geometry/`, B=4, LRU over every selected block, mean over QSA layers; the engine uses CLOCK, so treat these as estimates):
| trace | context | N=20,480 cells (5,120 blk) hit / misses per layer-round | N=40,960 (10,240) | N=81,920 (20,480) |
|---|---|---|---|---|
| t1 d8 120K | 118,687 | 87.5% / 120 | 93.7% / 60 | 95.3% / 44 |
| t2 native 120K | 118,433 | 92.7% / 38 | 95.6% / 23 | 96.1% / 20 |
| t3 d8 250K | 248,668 | 77.6% / 255 | 86.8% / 151 | 91.4% / 97 |
| t4 d8 6x40K | 39,134 | 89.7% / 30 | 92.3% / 23 | 92.3% / 23 |
At 248K the transfer per round over 10 layers is 5.6 MB (N=20,480), 3.3 MB (40,960) and 2.1 MB (81,920) at 2,304 B per block. Each extra 20K hot cells costs 11.5 MB of VRAM per layer per slot at 576 B per cell. The capacity sweep should start at 40,960 and move to 20,480 only where VRAM requires it.
## Miss path: mapped gather vs DMA (decision: keep the mapped gather)
A cudaMemcpyAsync path needs the miss count on the host, which is a CPU sync per QSA layer (forbidden), and node addresses of a captured memcpy are fixed. `tools/leviathan/pcie_miss_bench.cu` (job `20261210-111927-lv01-pcie-miss`, state succeeded, verdict pass; bytes compared with the host source, `bad`=0) measured one layer's resolve of M blocks of 2,720 B (the bench's block size; the engine's NVFP4 block is 2,304 B), medians in microseconds, idle / with 4 memcpy threads and 2 random-read threads on the host:
| M | mapped gather (a) | per-block DMA, GPU time (b1) | graph of M memcpy nodes, fixed addresses (b2) | compaction + host poll + DMA, wall (c) |
|---|---|---|---|---|
| 30 | 12.5 / 16.0 | 58 / 121 | 47 / 98 | 67 / 146 |
| 60 | 16.9 / 26.2 | 117 / 249 | 94 / 186 | 125 / 257 |
| 100 | 25.1 / 37.5 | 195 / 336 | 158 / 236 | 206 / 270 |
The gather is 4.7-9.5x faster than DMA in every case, idle and loaded, and it is the only form that needs no host round trip. Inside a graph of 10 layers it costs 7.9-26.8 us per layer-round. No DMA mode was implemented. The bench's PCIe link read "Current Generation 1" from nvidia-smi at job start (idle power state); the gather numbers are from the running link.
## Ordering contract
Documented in `kv_stream.hpp` and checked by `kv_stream_parity` (append, resolve, attend, plus a rejected-tail overwrite bitwise against a resident pool): host copy written first (same kernel as the slot write), resolve after the append in stream order, committed length advances only after the window's stream sync, rejected cells overwritten by the next append and never selected, pinned memory freed only after a device drain, map reset on a new sequence.


# FEAT-003: LV-01C correctness matrix
Engine `basalt-lv01` /nix/store/piky12bpnx9jf40x4vqcjcdvvwzqgv7a-basalt-qwen4-lv01-0.7.2, bin/basalt sha256 0beb13a937bc6a671bc36858d991df96fb28aa7cc6a27e7b042d43736fc87ebe (hash-gated in every job). Harness `tools/leviathan/basin_matrix.py`; each case compares the tiered server's responses (sha256 of the full text, prompt/completion tokens, finish reason) with a resident server of the same case and reads the engine's own per-state device counters.

| case | native job `20261210-121216-lv01-c-native` | DFlash2 d8 job `20261210-121216-lv01-c-dflash` | evidence (native / dflash) |
|---|---|---|---|
| c01a resident vs host-backed identity, 100K | pass | pass | byte-equal; hit 90.36% / 91.67% |
| c01b identity, 250K | pass | pass | byte-equal; hit 86.53% / 87.63% |
| c02 forced rejection (`BASALT_QWEN4_BASIN_ACCEPT_CAP=0`) | not_applicable (no drafts in native decode) | pass | 382 of 382 windows rejected every draft (1,454 offered, 0 accepted); byte-equal to resident; hit 98.81%, overflow 0 |
| c03 partial acceptance (`BASALT_QWEN4_BASIN_ACCEPT_CAP=3` and natural) | not_applicable | pass | cap3: 78 of 113 windows partial; natural: 19 partial, 52 full |
| c04 snapshot save/restore | pass | pass | 36,232 cached tokens restored; equal |
| c05 prefix reuse | pass | pass | 59,941 cached; equal |
| c06 cancellation | pass | pass | `end=cancelled` logged; follow-ups equal |
| c07 slot reuse | pass | pass | A/B 30,046 tokens each, no cross leak |
| c08 context exhaustion | pass | pass | 62,464 + 3,064 = 65,528 = ctx-8, finish length; oversize prompt HTTP 400 in both |
| c09 concurrent distinct requests | pass | pass | 4 x ~30K streamed batch windows, equal to solo resident |
| c10 eviction under pressure (250K, 20,480 hot cells) | pass | pass | 10/10 states missed more blocks than slots; equal; overflow 0 |
| c11 host allocation failure | pass | pass | `BASALT_QWEN4_BASIN_FAIL_HOSTALLOC=1/7`: rc 1, "cannot pin ... session_init failed", no crash |
| c12 stale entries / ownership change | pass | pass | restored 34,165 cached, other slot same length; equal |
| c13 fully resident bypass (ctx 16,384 < 20,480 hot) | pass | pass | no "KV streaming" line, zero counters, equal |

Both jobs: state succeeded, verdict pass. Development runs `20261210-120057-lv01-c-dev1`, `20261210-120401-lv01-c-dev2`, `20261210-120606-lv01-c-dev3`, `20261210-120931-lv01-c-dev4`: unsuccessful (harness defects fixed before the full jobs; dev2-4 were case subsets). Limit: c11 covers the pin-failure path through the test hook; a real exhaustion of the 125 GiB host was not provoked.

# FEAT-004: LV-01D capacity expansion
## Design as built
- **Host tier.** Per state and QSA layer, a `cudaHostAlloc(Mapped)` buffer holds the exact NVFP4 K/V codes and scales of every cell up to `--max-context`, identity layout, 4-cell blocks of 2,304 B (K+V, 2 KV heads, 576 B per cell per layer; context.json's 680 B was wrong). It is the authoritative copy: appends always write it.
- **VRAM hot set.** `--kv-resident N` cells per QSA layer per slot (N >= 20,480 = 5,120 blocks): a slot pool of blocks plus per-layer metadata: `page_table[block]` (slot, -1 absent, -2 while claimed), `slot_block`, `slot_stamp` (CLOCK reference), `slot_ref` (the call that last used it), miss lists and a `ctl` block of counters. Per-layer ownership, per-state map; `kv_stream_reset` clears the map on a new sequence, conversation restore and `qsa_state_zero`.
- **Lookup and miss path.** After top-k, one device-side resolve per layer per window (1 block x 1,024 threads) stamps hits, claims each missing block once (atomicCAS -1 -> -2, which deduplicates rows that select the same block), chooses CLOCK second-chance victims, never a slot referenced in the same call, then a zero-copy gather (uint4 loads from mapped host memory) fills the slots. The unchanged sparse-attention kernels read through `page_table` (physical-row indirection). All of it is inside the captured CUDA graphs: no CPU sync per QSA layer.
- **Speculative row union.** One resolve call covers every row of a verification window, so a block selected by any row of the round cannot be evicted for another row of the same round. Overflow (union > slots) is counted in `ctl`; it was 0 in every run below.
- **Ordering.** Host write in the same kernel as the slot write; resolve after the append in stream order; committed length advances only after the window's stream sync; rejected draft cells lie beyond the committed length and are overwritten by the next append.
- **Snapshot / prefix reuse.** The host copy is the source; restore resets the map so the hot set refills on demand (c04, c05, c12).
- **Bypass.** No streaming when `max_context <= N` (c13): the state is fully resident and the counters stay zero. Without `--kv-resident` the engine runs the arm F path.
- **Pinned lifetime / failure.** Pinned buffers are freed only after `cudaDeviceSynchronize` in `qsa_state_release`; a failed pin aborts `session_init` with an engine error line (c11).
- **Indexer and recurrent state.** The full-history sparse indexer and the GDN recurrent state stay in VRAM. The indexer grows with context, so GPU memory is not constant in context: about 330 B per token per slot with the FP8 indexer, 1,290 B with FP32 (probe table).

## Memory formulas (fitted from the boot probes, engine's own `load: kv slot` lines)
Per-slot VRAM (bytes) = 66.2e6 + c_idx x max_context + 5,811 x N, with c_idx = 330 (FP8) or 1,290 (FP32); 5,811 = 5,760 (10 QSA layers x 576 B) + 51 B of map/metadata per hot cell. Fit error <= 49 KB on seven probes. Free VRAM after load with one such slot: 10,443 MiB (reserve 128 MiB); each extra slot takes its slot bytes; DFlash2 d8 adds about 437 MiB + 37 MiB per slot (from 2 and 16 slot probes; under-predicts at 32, see below).
Host pinned K/V = sessions x 10 x max_context x 576 B: the complete history, counted in full. Other measured host pins: expert RAM complement 3.8-12.5 GiB, DFlash2 codebooks 0.24 GiB, token embedding 0.5 GiB; plus the Python server (~3 GiB) and an OS margin (6 GiB). The pack's page cache (up to ~97 GiB) is clean and dropped by the kernel when pins need the RAM (MemAvailable counts it); pinned memory cannot be paged.
`basin_capacity.py` refuses a configuration before allocating anything when the VRAM prediction leaves < 600 MiB free or the host need exceeds MemTotal; at boot the engine's own accounting must report 10,240 expert slots and a "KV streaming: N of M cells" line with N < M, or the run stops at the boot gate.

Boot probes `20261210-123716-lv01d-probe2` (succeeded, pass; the first try `20261210-123158-lv01d-probe` was unsuccessful: a regex bug in the harness):

| probe | slot bytes | free VRAM after load MiB | host K/V per state GiB |
|---|---|---|---|
| 1x256K resident (arm F path) | 97,644,032 (elastic KV) | 10,669 | 0 |
| 1x256K FP8 N=20,480 | 271,688,448 | 10,443 | 1.41 |
| 1x256K FP32 N=20,480 | 523,354,368 | 10,203 | 1.41 |
| 1x256K FP8 N=40,960 | 390,677,248 | 10,329 | 1.41 |
| 1x512K FP8 / FP32 | 358,195,968 / 861,520,128 | 10,289 / 9,809 | 2.81 |
| 1x1M FP8 / FP32 | 531,021,056 / 1,537,108,736 | 9,989 / 9,029 | 5.62 |
| 8x256K / 16x256K FP8 | 271,688,448 each | 8,533 / 6,389 | 1.41 each |
| 16x256K FP8 DFlash2 d8 | 271,688,448 each | 5,391 | 1.41 each |

All 15 probes booted with 10,240 expert slots.
## Capacity harness
`tools/leviathan/basin_capacity.py` (derived from `tools/ascend/capacity_exact.py`, which is unchanged), wrappers `tools/leviathan/jobs/job_lv01d.sh` + `job_lv01d_<name>.sh` (made by `mk_lv01d_jobs.py`), table `basin_report.py`. One fresh server per attempt, at most 3 attempts per job, engine hash-gated, arm F environment, `--kv nvfp4 --indexer-fp8 --vram-reserve-mib 128 --prefill 16384 --eos-ids 248319`. Each session is a raw `/v1/completions` continuation of a numbered report calibrated with the engine's `/tokenize` so that prompt = target - gen exactly, `max_tokens` = gen. A run passes only if every session's stream usage chunk gives prompt + completion = max_context - 8 with finish `length` (and the serve layer's `/metrics` record agrees where it still lists the request), the number of sessions decoding at once (maximum overlap of the sessions' first-to-last streamed token intervals) equals the session count, the engine never logs fewer than 10,240 expert slots (boot `expert cache auto ... -> N slots` and every `expert cache A -> B slots`), no `waits for slot` line, no crash line, and for tiered runs per-state device counter lines exist with lookups > misses > 0, overflow 0, `KV streaming: N of M cells` with N < M, and the engine's pinned GiB matches the formula. Decode tok/s = tokens streamed by all sessions inside the window where all are decoding, divided by its length. PCIe from `nvidia-smi dmon -s t` in that window; host from /proc/meminfo and the server group's RSS. H2D MiB = misses x 2,304 B over the whole run (prefill included).

Harness defects found on the way (all graded unsuccessful, not counted): `logit_bias` refused by the serve layer even with one slot (first sweep `20261210-124430-*`, `20261210-124629-*`); greedy chat replies to the "count" instruction end on `<|im_end|>` after 17-3,893 tokens (`20261210-165204-lv01d-instr` succeeded/pass established this: "count" 292 / 3,893 tokens finish stop, "ok" 12,000/12,000 length; second sweep `20261210-172207-*` chat rows); `/metrics` lists only the newest 12 requests, so with > 12 sessions finishing together records were missing (`20261210-182521-lv01d-n06-16x256k`, 16/16 exact but unsuccessful; rerun `20261210-201529-lv01d-n06-16x256k` pass).

## Capacity results
Hot cells 40,960 for single-session and 2x512K tiered runs, 20,480 otherwise; FP8 indexer everywhere; reserve 128 MiB. Every configuration listed as pass had all sessions exact at max_context - 8 (prompt + generated = 262,136 / 524,280 / 1,047,992 per session), all of them decoding at once, 10,240 experts throughout, no pool waits, overflow 0.

Summary (passing attempt per configuration; tok/s is the aggregate decode rate while all sessions decode):

| config | native: job, tok/s, peak VRAM MiB, hit %, PCIe rx MB/s | DFlash2 d8: job, tok/s, peak VRAM MiB, hit %, PCIe rx MB/s | host pinned K/V GiB | resident reference (native) |
|---|---|---|---|---|
| 1x512K | `20261210-172207-lv01d-n01-1x512k` 273.3, 25,507, 99.7, 230 | `20261210-201415-lv01d-d01-1x512k` 688.1, 26,017, 82.2, 2,329 | 2.81 | `20261210-172207-lv01d-r01-res-1x512k` 281.7 (-3.0%) |
| 1x1M (1,048,000) | `20261210-172207-lv01d-n02-1x1m` 238.4, 26,477, 99.8, 183 | `20261210-201415-lv01d-d02-1x1m` 548.4, 26,993, 80.0, 2,134 | 5.62 | `20261210-172208-lv01d-r04-res-1x1m` 242.3 (-1.6%) |
| 2x512K | `20261210-172207-lv01d-n03-2x512k` 397.2, 25,975, 99.8, 202 | `20261210-201415-lv01d-d03-2x512k` 725.5, 26,539, 82.4, 2,692 | 5.62 | `20261210-172207-lv01d-r02-res-2x512k` 385.0 (+3.2%, noise) |
| 4x512K | `20261210-172207-lv01d-n09-4x512k` 548.7, 26,864, 74.0, 2,155 | `20261210-201415-lv01d-d09-4x512k` 836.7, 27,377, 71.0, 4,848 | 11.25 | does not fit resident |
| 8x256K | `20261210-182521-lv01d-n04-8x256k` 968.6, 26,909, 79.4, 2,952 | `20261210-201415-lv01d-d04-8x256k` 1,462.6, 27,777, 77.3, 6,451 | 11.25 | resident fails: experts drop to 7,637 (`20261210-172207-lv01d-r05-res-8x256k`) |
| 12x256K | `20261210-182521-lv01d-n05-12x256k` 1,171.7, 27,981, 79.6, 3,455 | `20261210-201415-lv01d-d05-12x256k` 1,628.3, 29,067, 77.3, 7,117 | 16.88 | - |
| 16x256K | `20261210-201529-lv01d-n06-16x256k` 1,342.3, 29,053, 79.3, 4,030 | `20261210-201416-lv01d-d06-16x256k` 1,746.2, 30,369, 77.2, 7,600 | 22.5 | - |
| 24x256K | `20261210-182521-lv01d-n07-24x256k` 1,466.0, 27,949, 79.3, 4,327 | `20261210-210218-lv01d-d07-24x256k` 1,870.8, 30,477, 77.3, 8,124 | 33.75 | - |
| 28x256K | - | `20261210-215924-lv01d-d19-28x256k` 1,888.6, 31,765, 77.3, 8,392 | 39.38 | - |
| 32x256K | `20261210-182521-lv01d-n08-32x256k` 1,575.5, 30,229, 79.4, 4,601 | boot gate: 9,729 expert slots (`20261210-210218-lv01d-d08-32x256k`) | 45.0 | - |
| 36x256K | `20261210-210218-lv01d-n15-36x256k` 1,698.6, 31,161, 79.4, 5,024 | refused by accounting (`20261210-210218-lv01d-d15-36x256k`) | 50.6 | - |
| 48x256K | refused by accounting (`20261210-172207-lv01d-n14-48x256k`) | - | 67.5 | - |
| 8x512K | `20261210-172207-lv01d-n10-8x512k` 776.4, 28,174, 74.2, 2,953 | `20261210-201415-lv01d-d10-8x512k` 1,205.6, 29,025, 72.2, 5,855 | 22.5 | - |
| 16x512K | `20261210-210218-lv01d-n16-16x512k` 1,027.4, 30,941, 74.0, 3,834 | `20261210-210218-lv01d-d16-16x512k` 1,282.1, 28,979, 70.8, 7,221 | 45.0 | - |
| 20x512K | `20261210-210218-lv01d-n17-20x512k` 1,042.5, 28,967, 74.0, 3,909 | `20261210-210218-lv01d-d17-20x512k` 1,313.7, 30,767, 70.9, 7,432 | 56.25 | - |
| 2x1M | `20261210-172207-lv01d-n11-2x1m` 303.6, 26,884, 71.7, 1,301 | `20261210-201415-lv01d-d11-2x1m` 491.9, 27,463, 66.6, 3,575 | 11.24 | - |
| 4x1M | `20261210-172208-lv01d-n12-4x1m` 433.8, 27,984, 72.5, 1,833 | `20261210-201415-lv01d-d12-4x1m` 649.7, 28,649, 70.5, 3,676 | 22.49 | - |
| 8x1M | `20261210-172208-lv01d-n13-8x1m` 580.4, 30,153, 72.1, 2,408 | `20261210-201415-lv01d-d13-8x1m` 797.6, 30,953, 70.2, 4,629 | 44.98 | - |
| 12x1M | `20261210-210218-lv01d-n18-12x1m` 663.6, 28,343, 72.0, 2,723 | `20261210-210218-lv01d-d18-12x1m` 875.0, 29,517, 69.9, 5,092 | 67.46 | - |

Largest passing: 36 x 256K native (9.4M tokens of exact occupancy) and 28 x 256K DFlash2; 12 x 1M (12.6M tokens) in both modes, with 67.5 GiB of K/V pinned on the host and MemAvailable falling to 29.6-31.6 GiB. The previous objective was six 262,136-token sessions.

Resident references at the old objective: 6x256K fully resident (arm F path, same engine, unset tier flag) under this exact-occupancy harness drops the expert cache to 9,148-9,157 slots native (`20261210-172207-lv01d-r03-res-6x256k`, 812-828 tok/s, unsuccessful) and to 8,783 under DFlash2 d8 (`20261210-201416-lv01d-rd3-res-6x256k`, 1,154-1,158 tok/s, unsuccessful). AS-06 reached six-session full residency only with elastic KV (`20261210-124430-lv01d-r03-res-6x256k` passed once with the earlier chat harness, 916.5 tok/s). So with every one of 10,240 experts resident, the tiered engine is the only way past 2x512K / 1x1M of exact occupancy on this card.

### Transfer overhead
Where a resident run of the same configuration exists, decode is within 3% (1x512K -3.0%, 1x1M -1.6%, 2x512K +3.2%); those runs used 40,960 hot cells and hit 99.7-99.8% (the decode working set of one counting session fits). The many-session runs at 20,480 hot cells hit 70-80% with 105-145 missed blocks per layer per native round (830-1,170 per DFlash2 window of 8 rows), 1.3-5.0 GB/s of PCIe rx native and 2.1-8.4 GB/s with DFlash2 (of 28.3 GB/s measured H2D). No resident baseline exists at those sizes, so their transfer cost is not isolated here; AFTERSHOCK's 3-6% estimate is neither confirmed nor refuted beyond the three pairs above. Aggregate decode keeps rising with sessions up to 36x256K native (1,699 tok/s) and 28x256K DFlash2 (1,889 tok/s).

### Mapped vs DMA
Only the mapped zero-copy gather was built (FEAT-002 decision; bench numbers in the section above: gather 12.5-37.5 us vs per-block DMA 58-336 us per layer for 30-100 blocks). No DMA mode exists, so no capacity configuration was run in both modes.

### Accounting misses
The pre-flight VRAM model under-predicted DFlash2 at 32 sessions: predicted free after load >= 600 MiB, the engine's boot reserved 1,687 + 880 MiB for later start allocations and first requests and gave 9,729 expert slots; the harness stopped at the boot gate without sending requests (`d08`). 28 sessions fit. Host accounting was never the limit: the largest pin (12x1M, 67.5 GiB K/V plus about 10 GiB of experts and buffers) left 29.6 GiB available.

## Known limits
- Hot cells fixed per configuration (20,480 or 40,960); not tuned per workload beyond that. The prefill path stages the streamed prefix from host per chunk (quadratic in prompt length); time to first token at 1M was 41-45 s for one session and is reported in result.json `first_token_offsets_s`, not separated from compute.
- Host K/V is allocated per state for the full max_context at start (no shared dynamic pool), so the host bill is sessions x max_context x 5,760 B even for short requests.
- The prompts are synthetic (numbered report continuation). Hit rates on real long-context work are the AFTERSHOCK trace replays in the geometry table above.
- gpuq runner: after the 19:22 host lockup on 2026-12-10 the runner restarted without closing `20261210-172207-lv01d-r05-res-8x256k`; its state was set to failed by hand with a note (its earlier attempts' data are kept). Not fixed in `tools/gpuq/`.

## External designs and licenses
vLLM HiSparse (Apache-2.0), llama.cpp qsa-ram-kv branch (MIT), sglang PR 37771 (Apache-2.0): design ideas only (host-backed pool, device-resident residency map, compacted misses, speculative row union); no code copied. The engine mechanism extends Basalt's own `kv_stream`.

## Full attempt table (every attempt of every job after the first sweep)
| gpuq job | att | config | spec | hot cells/layer/slot | status | exact (prompt+completion = target) | decoding at once | min experts | pool waits | peak VRAM MiB | host pinned K/V GiB (all sessions) | MemAvailable min GiB | PCIe rx MB/s mean (overlap) | hit % | H2D MiB total | miss blocks/layer-round | decode tok/s, all sessions |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 20261210-201415-lv01d-d01-1x512k | a1 | 1x512K | dflash8 | 40960 | pass | 1/1 @ 524280 | 1/1 | 10240 | 0 | 26017 | 2.81 | 97.83 | 2328.9 | 82.18 | 28281 | 570.78 | 688.11 |
| 20261210-201415-lv01d-d02-1x1m | a1 | 1x1M | dflash8 | 40960 | pass | 1/1 @ 1047992 | 1/1 | 10240 | 0 | 26993 | 5.62 | 91.54 | 2133.9 | 79.98 | 33485 | 599.5 | 548.43 |
| 20261210-201415-lv01d-d03-2x512k | a1 | 2x512K | dflash8 | 40960 | pass | 2/2 @ 524280 | 2/2 | 10240 | 0 | 26539 | 5.62 | 97.0 | 2691.8 | 82.4 | 67458 | 621.86 | 725.53 |
| 20261210-201415-lv01d-d04-8x256k | a1 | 8x256K | dflash8 | 20480 | pass | 8/8 @ 262136 | 8/8 | 10240 | 0 | 27777 | 11.25 | 89.86 | 6450.8 | 77.26 | 671903 | 830.48 | 1462.6 |
| 20261210-201415-lv01d-d05-12x256k | a1 | 12x256K | dflash8 | 20480 | pass | 12/12 @ 262136 | 12/12 | 10240 | 0 | 29067 | 16.88 | 82.96 | 7117.0 | 77.33 | 1006826 | 825.35 | 1628.29 |
| 20261210-201416-lv01d-d06-16x256k | a1 | 16x256K | dflash8 | 20480 | pass | 16/16 @ 262136 | 16/16 | 10240 | 0 | 30369 | 22.5 | 76.04 | 7600.3 | 77.19 | 1343286 | 831.42 | 1746.23 |
| 20261210-210218-lv01d-d07-24x256k | a1 | 24x256K | dflash8 | 20480 | pass | 24/24 @ 262136 | 24/24 | 10240 | 0 | 30477 | 33.75 | 63.54 | 8124.0 | 77.31 | 2009307 | 825.87 | 1870.77 |
| 20261210-210218-lv01d-d08-32x256k | a1 | 32x256K | dflash8 | 20480 | boot_gate_failed | - @ 262136 | -/32 | 9729 | 0 | 30853 | 45.0 | 53.71 | - | - | - | - | - |
| 20261210-201415-lv01d-d09-4x512k | a1 | 4x512K | dflash8 | 20480 | pass | 4/4 @ 524280 | 4/4 | 10240 | 0 | 27377 | 11.25 | 90.59 | 4847.5 | 70.98 | 436312 | 1041.16 | 836.74 |
| 20261210-201415-lv01d-d10-8x512k | a1 | 8x512K | dflash8 | 20480 | pass | 8/8 @ 524280 | 8/8 | 10240 | 0 | 29025 | 22.5 | 77.91 | 5854.5 | 72.16 | 740117 | 928.15 | 1205.64 |
| 20261210-201415-lv01d-d11-2x1m | a1 | 2x1M | dflash8 | 20480 | pass | 2/2 @ 1047992 | 2/2 | 10240 | 0 | 27463 | 11.24 | 90.66 | 3575.0 | 66.61 | 138153 | 1169.12 | 491.89 |
| 20261210-201415-lv01d-d12-4x1m | a1 | 4x1M | dflash8 | 20480 | pass | 4/4 @ 1047992 | 4/4 | 10240 | 0 | 28649 | 22.49 | 78.45 | 3675.8 | 70.47 | 425455 | 1111.53 | 649.65 |
| 20261210-201415-lv01d-d13-8x1m | a1 | 8x1M | dflash8 | 20480 | pass | 8/8 @ 1047992 | 8/8 | 10240 | 0 | 30953 | 44.98 | 54.12 | 4629.0 | 70.18 | 878140 | 1113.33 | 797.6 |
| 20261210-210218-lv01d-d15-36x256k | a1 | 36x256K | dflash8 | 20480 | infeasible_by_accounting | - @ 262136 | -/36 | - | 0 | - | 50.62 | - | - | - | - | - | - |
| 20261210-210218-lv01d-d16-16x512k | a1 | 16x512K | dflash8 | 20480 | pass | 16/16 @ 524280 | 16/16 | 10240 | 0 | 28979 | 45.0 | 52.7 | 7221.3 | 70.76 | 1767528 | 1043.21 | 1282.08 |
| 20261210-210218-lv01d-d17-20x512k | a1 | 20x512K | dflash8 | 20480 | pass | 20/20 @ 524280 | 20/20 | 10240 | 0 | 30767 | 56.25 | 25.34 | 7432.2 | 70.93 | 2183577 | 1037.85 | 1313.74 |
| 20261210-210218-lv01d-d18-12x1m | a1 | 12x1M | dflash8 | 20480 | pass | 12/12 @ 1047992 | 12/12 | 10240 | 0 | 29517 | 67.46 | 29.57 | 5092.0 | 69.86 | 1348790 | 1115.1 | 875.0 |
| 20261210-215924-lv01d-d19-28x256k | a1 | 28x256K | dflash8 | 20480 | pass | 28/28 @ 262136 | 28/28 | 10240 | 0 | 31765 | 39.38 | 57.66 | 8391.5 | 77.27 | 2356421 | 829.26 | 1888.58 |
| 20261210-172207-lv01d-n01-1x512k | a1 | 1x512K | native | 40960 | pass | 1/1 @ 524280 | 1/1 | 10240 | 0 | 25507 | 2.81 | 97.88 | 230.4 | 99.72 | 376 | 1.43 | 273.33 |
| 20261210-172207-lv01d-n02-1x1m | a1 | 1x1M | native | 40960 | pass | 1/1 @ 1047992 | 1/1 | 10240 | 0 | 26477 | 5.62 | 91.63 | 183.3 | 99.76 | 322 | 1.22 | 238.39 |
| 20261210-172207-lv01d-n03-2x512k | a1 | 2x512K | native | 40960 | unsuccessful | 0/2 @ 524280 | 1/2 | 10240 | 0 | 25975 | 5.62 | 96.65 | - | 60.33 | 75 | 94.33 | - |
| 20261210-172207-lv01d-n03-2x512k | a2 | 2x512K | native | 40960 | pass | 2/2 @ 524280 | 2/2 | 10240 | 0 | 25975 | 5.62 | 96.82 | 202.3 | 99.75 | 676 | 1.28 | 397.2 |
| 20261210-172207-lv01d-n04-8x256k | a1 | 8x256K | native | 20480 | unsuccessful | 0/8 @ 262136 | 8/8 | 10240 | 0 | 26968 | 11.25 | 90.36 | None | 86.41 | 754 | 49.36 | 1024.48 |
| 20261210-172207-lv01d-n04-8x256k | a2 | 8x256K | native | 20480 | unsuccessful | 0/8 @ 262136 | 8/8 | 10240 | 0 | 27466 | 11.25 | 90.21 | None | 84.49 | 480 | 45.74 | 1050.4 |
| 20261210-172207-lv01d-n04-8x256k | a3 | 8x256K | native | 20480 | unsuccessful | 0/8 @ 262136 | 8/8 | 10240 | 0 | 26968 | 11.25 | 90.28 | None | 86.01 | 638 | 47.78 | 1014.18 |
| 20261210-182521-lv01d-n04-8x256k | a1 | 8x256K | native | 20480 | pass | 8/8 @ 262136 | 8/8 | 10240 | 0 | 26909 | 11.25 | 90.81 | 2952.3 | 79.37 | 446820 | 105.8 | 968.58 |
| 20261210-172207-lv01d-n05-12x256k | a1 | 12x256K | native | 20480 | unsuccessful | 0/12 @ 262136 | 12/12 | 10240 | 0 | 28204 | 16.88 | 83.86 | None | 86.57 | 1063 | 46.63 | 1256.19 |
| 20261210-172207-lv01d-n05-12x256k | a2 | 12x256K | native | 20480 | unsuccessful | 0/12 @ 262136 | 12/12 | 10240 | 0 | 28204 | 16.88 | 83.93 | None | 85.61 | 988 | 47.6 | 1267.78 |
| 20261210-172207-lv01d-n05-12x256k | a3 | 12x256K | native | 20480 | unsuccessful | 0/12 @ 262136 | 12/12 | 10240 | 0 | 28204 | 16.88 | 83.71 | None | 86.69 | 1322 | 49.46 | 1287.51 |
| 20261210-182521-lv01d-n05-12x256k | a1 | 12x256K | native | 20480 | pass | 12/12 @ 262136 | 12/12 | 10240 | 0 | 27981 | 16.88 | 84.27 | 3455.0 | 79.59 | 663346 | 104.7 | 1171.71 |
| 20261210-172207-lv01d-n06-16x256k | a1 | 16x256K | native | 20480 | unsuccessful | 1/16 @ 262136 | 16/16 | 10240 | 0 | 29112 | 22.5 | 77.21 | None | 99.15 | 2409 | 4.3 | 1468.31 |
| 20261210-172207-lv01d-n06-16x256k | a2 | 16x256K | native | 20480 | unsuccessful | 3/16 @ 262136 | 16/16 | 10240 | 0 | 29112 | 22.5 | 77.21 | None | 99.58 | 3480 | 2.16 | 1433.87 |
| 20261210-172207-lv01d-n06-16x256k | a3 | 16x256K | native | 20480 | unsuccessful | 7/16 @ 262136 | 16/16 | 10240 | 0 | 29112 | 22.5 | 77.39 | None | 99.69 | 5825 | 1.57 | 1409.27 |
| 20261210-182521-lv01d-n06-16x256k | a1 | 16x256K | native | 20480 | unsuccessful | 16/16 @ 262136 | 16/16 | 10240 | 0 | 29053 | 22.5 | 77.47 | 4012.9 | 79.3 | 896724 | 106.15 | 1337.14 |
| 20261210-182521-lv01d-n06-16x256k | a2 | 16x256K | native | 20480 | unsuccessful | 16/16 @ 262136 | 16/16 | 10240 | 0 | 29029 | 22.5 | 77.73 | 4082.5 | 79.22 | 900513 | 106.59 | 1365.67 |
| 20261210-182521-lv01d-n06-16x256k | a3 | 16x256K | native | 20480 | unsuccessful | 16/16 @ 262136 | 16/16 | 10240 | 0 | 29053 | 22.5 | 77.6 | 4049.6 | 79.25 | 899081 | 106.43 | 1374.07 |
| 20261210-201529-lv01d-n06-16x256k | a1 | 16x256K | native | 20480 | pass | 16/16 @ 262136 | 16/16 | 10240 | 0 | 29053 | 22.5 | 77.64 | 4030.4 | 79.3 | 896792 | 106.15 | 1342.26 |
| 20261210-172207-lv01d-n07-24x256k | a1 | 24x256K | native | 20480 | unsuccessful | 8/24 @ 262136 | 24/24 | 10240 | 0 | 28144 | 33.75 | 64.81 | None | 99.62 | 8197 | 1.92 | 1464.0 |
| 20261210-172207-lv01d-n07-24x256k | a2 | 24x256K | native | 20480 | unsuccessful | 10/24 @ 262136 | 24/24 | 10240 | 0 | 28478 | 33.75 | 65.68 | None | 99.67 | 9101 | 1.71 | 1540.48 |
| 20261210-172207-lv01d-n07-24x256k | a3 | 24x256K | native | 20480 | unsuccessful | 6/24 @ 262136 | 24/24 | 10240 | 0 | 28144 | 33.75 | 65.68 | None | 99.64 | 5879 | 1.84 | 1528.06 |
| 20261210-182521-lv01d-n07-24x256k | a1 | 24x256K | native | 20480 | pass | 24/24 @ 262136 | 24/24 | 10240 | 0 | 27949 | 33.75 | 66.1 | 4327.3 | 79.28 | 1346323 | 106.24 | 1465.98 |
| 20261210-172207-lv01d-n08-32x256k | a1 | 32x256K | native | 20480 | unsuccessful | 8/32 @ 262136 | 32/32 | 10240 | 0 | 30284 | 45.0 | 54.21 | None | 99.61 | 8468 | 1.98 | 1608.84 |
| 20261210-172207-lv01d-n08-32x256k | a2 | 32x256K | native | 20480 | unsuccessful | 10/32 @ 262136 | 32/32 | 10240 | 0 | 30216 | 45.0 | 54.16 | None | 99.64 | 9694 | 1.82 | 1660.28 |
| 20261210-172207-lv01d-n08-32x256k | a3 | 32x256K | native | 20480 | unsuccessful | 32/32 @ 262136 | 32/32 | 10240 | 0 | 30284 | 45.0 | 54.28 | 4674.3 | 79.33 | 1791147 | 106.0 | 1573.17 |
| 20261210-182521-lv01d-n08-32x256k | a1 | 32x256K | native | 20480 | pass | 32/32 @ 262136 | 32/32 | 10240 | 0 | 30229 | 45.0 | 54.54 | 4601.0 | 79.44 | 1781697 | 105.44 | 1575.5 |
| 20261210-172207-lv01d-n09-4x512k | a1 | 4x512K | native | 20480 | pass | 4/4 @ 524280 | 4/4 | 10240 | 0 | 26864 | 11.25 | 90.97 | 2154.6 | 73.98 | 281867 | 133.49 | 548.65 |
| 20261210-172207-lv01d-n10-8x512k | a1 | 8x512K | native | 20480 | pass | 8/8 @ 524280 | 8/8 | 10240 | 0 | 28174 | 22.5 | 78.24 | 2952.5 | 74.15 | 560081 | 132.62 | 776.36 |
| 20261210-172207-lv01d-n11-2x1m | a1 | 2x1M | native | 20480 | pass | 2/2 @ 1047992 | 2/2 | 10240 | 0 | 26884 | 11.24 | 90.51 | 1301.0 | 71.7 | 76623 | 145.09 | 303.56 |
| 20261210-172208-lv01d-n12-4x1m | a1 | 4x1M | native | 20480 | pass | 4/4 @ 1047992 | 4/4 | 10240 | 0 | 27984 | 22.49 | 79.57 | 1833.3 | 72.51 | 297715 | 140.99 | 433.79 |
| 20261210-172208-lv01d-n13-8x1m | a1 | 8x1M | native | 20480 | pass | 8/8 @ 1047992 | 8/8 | 10240 | 0 | 30153 | 44.98 | 55.66 | 2408.4 | 72.14 | 603582 | 142.92 | 580.42 |
| 20261210-172207-lv01d-n14-48x256k | a1 | 48x256K | native | 20480 | infeasible_by_accounting | - @ 262136 | -/48 | - | 0 | - | 67.5 | - | - | - | - | - | - |
| 20261210-210218-lv01d-n15-36x256k | a1 | 36x256K | native | 20480 | pass | 36/36 @ 262136 | 36/36 | 10240 | 0 | 31161 | 50.62 | 48.55 | 5024.1 | 79.41 | 2006913 | 105.57 | 1698.62 |
| 20261210-210218-lv01d-n16-16x512k | a1 | 16x512K | native | 20480 | pass | 16/16 @ 524280 | 16/16 | 10240 | 0 | 30941 | 45.0 | 54.36 | 3834.2 | 73.98 | 1127552 | 133.47 | 1027.36 |
| 20261210-210218-lv01d-n17-20x512k | a1 | 20x512K | native | 20480 | pass | 20/20 @ 524280 | 20/20 | 10240 | 0 | 28967 | 56.25 | 42.71 | 3908.8 | 74.02 | 1407195 | 133.25 | 1042.53 |
| 20261210-210218-lv01d-n18-12x1m | a1 | 12x1M | native | 20480 | pass | 12/12 @ 1047992 | 12/12 | 10240 | 0 | 28343 | 67.46 | 31.56 | 2723.1 | 72.0 | 909757 | 143.59 | 663.56 |
| 20261210-172207-lv01d-r01-res-1x512k | a1 | 1x512K | native | resident | pass | 1/1 @ 524280 | 1/1 | 10240 | 0 | 27798 | 0 | 97.74 | 192.5 | - | - | - | 281.65 |
| 20261210-172207-lv01d-r02-res-2x512k | a1 | 2x512K | native | resident | pass | 2/2 @ 524280 | 2/2 | 10240 | 0 | 30844 | 0 | 96.66 | 197.7 | - | - | - | 384.96 |
| 20261210-172207-lv01d-r03-res-6x256k | a1 | 6x256K | native | resident | unsuccessful | 6/6 @ 262136 | 6/6 | 9157 | 0 | 31929 | 0 | 92.95 | 250.3 | - | - | - | 827.59 |
| 20261210-172207-lv01d-r03-res-6x256k | a2 | 6x256K | native | resident | unsuccessful | 6/6 @ 262136 | 6/6 | 9148 | 0 | 31929 | 0 | 92.89 | 241.3 | - | - | - | 811.54 |
| 20261210-172207-lv01d-r03-res-6x256k | a3 | 6x256K | native | resident | unsuccessful | 6/6 @ 262136 | 6/6 | 9148 | 0 | 31929 | 0 | 93.08 | 263.2 | - | - | - | 811.71 |
| 20261210-172208-lv01d-r04-res-1x1m | a1 | 1x1M | native | resident | pass | 1/1 @ 1047992 | 1/1 | 10240 | 0 | 27793 | 0 | 91.78 | 184.0 | - | - | - | 242.29 |
| 20261210-172207-lv01d-r05-res-8x256k | a1 | 8x256K | native | resident | unsuccessful | 8/8 @ 262136 | 8/8 | 7639 | 0 | 31930 | 0 | 88.82 | 407.8 | - | - | - | 716.34 |
| 20261210-172207-lv01d-r05-res-8x256k | a2 | 8x256K | native | resident | unsuccessful | 8/8 @ 262136 | 8/8 | 7637 | 0 | 31930 | 0 | 90.42 | 423.2 | - | - | - | 696.94 |
| 20261210-201416-lv01d-rd3-res-6x256k | a1 | 6x256K | dflash8 | resident | unsuccessful | 6/6 @ 262136 | 6/6 | 8783 | 0 | 32069 | 0 | 93.01 | 387.4 | - | - | - | 1156.43 |
| 20261210-201416-lv01d-rd3-res-6x256k | a2 | 6x256K | dflash8 | resident | unsuccessful | 6/6 @ 262136 | 6/6 | 8783 | 0 | 32069 | 0 | 92.93 | 352.8 | - | - | - | 1157.72 |
| 20261210-201416-lv01d-rd3-res-6x256k | a3 | 6x256K | dflash8 | resident | unsuccessful | 6/6 @ 262136 | 6/6 | 8783 | 0 | 32069 | 0 | 93.02 | 380.2 | - | - | - | 1154.05 |

First sweep (harness defects, not results): `20261210-124430-lv01d-{n01-1x512k,n02-1x1m,n03-2x512k,n04-8x256k,r01-res-1x512k,r02-res-2x512k,r03-res-6x256k}` and `20261210-124629-lv01d-{n05-12x256k,n06-16x256k,n07-24x256k,n08-32x256k,n09-4x512k,n10-8x512k,n11-2x1m,n12-4x1m,n13-8x1m,r04-res-1x1m,r05-res-8x256k}`: all unsuccessful except n04 (a2 pass), r03 (pass) and r04 (a2 pass); defects logit_bias refusal (single session) and chat replies ending early.

## Integration check (2026-12-11, FEAT-001..004 together)
- Patches: `patches/overclock/lv01/0001..0006` in the flake worktree have the same `git patch-id --stable` as the six commits `065bc043..b3112588` of Basalt branch `lv01-basin`.
- Build: `sched.py build .worktrees/lv01 basalt-lv01 basalt-lv01-tests`. Engine `/nix/store/piky12bpnx9jf40x4vqcjcdvvwzqgv7a-basalt-qwen4-lv01-0.7.2` (gremlin-3, cached, 10.7 s), bin/basalt sha256 0beb13a937bc6a671bc36858d991df96fb28aa7cc6a27e7b042d43736fc87ebe, the engine every FEAT-003/004 job ran. Tests `/nix/store/j33lfiflp2wjmsgbfc4wl15075h84jwb-basalt-qwen4-lv01-tests-0.7.2` (gremlin-3, 810 s, CPU ctest in the check phase passed); its kv_stream_parity is byte-identical (sha256 a941781b...) to the one in the earlier ncv046ab tests closure. gremlin-4 refused the first engine attempt at its 40 GC-root cap; no roots were removed.
- Smoke on that pair: gpuq `20261211-001349-lv01-smoke3` succeeded, verdict pass (101 s). kv_stream_parity exit 0 with 0 failures in every section (single, segment, 8-row union, rejected tail, ring save/restore for NVFP4). Serve: 40 per-state counter lines, 3,060,460 lookups, 169,370 misses (94.47% hit), overflow 0, the last basin summary equal to their sum; solo, warm and cold concurrent answers byte-equal to resident; resident output byte-equal to arm F (engine sha256 dcf154e8..., checked by the harness); FAIL_HOSTALLOC=1 exits 1 with the engine's 'cannot pin' line, no crash.
- Doc fixes: the c02/c03 rows and the capacity harness pass rule had been garbled in the commit; rebuilt from the jobs' case.json and basin_capacity.py. The 32x256K native summary cited the unsuccessful `20261210-172207-lv01d-n08-32x256k` a3; the passing run is `20261210-182521-lv01d-n08-32x256k` a1.

gpuq state and verdict read on esnixi for every LV-01C and LV-01D job this document cites:

| gpuq job | state | verdict |
|---|---|---|
| `20261210-120057-lv01-c-dev1` | unsuccessful | fail |
| `20261210-120401-lv01-c-dev2` | unsuccessful | partial |
| `20261210-120606-lv01-c-dev3` | unsuccessful | fail |
| `20261210-120931-lv01-c-dev4` | unsuccessful | partial |
| `20261210-121216-lv01-c-dflash` | succeeded | pass |
| `20261210-121216-lv01-c-native` | succeeded | pass |
| `20261210-123158-lv01d-probe` | unsuccessful | fail |
| `20261210-123716-lv01d-probe2` | succeeded | pass |
| `20261210-124430-lv01d-r03-res-6x256k` | succeeded | pass |
| `20261210-165204-lv01d-instr` | succeeded | pass |
| `20261210-172207-lv01d-n01-1x512k` | succeeded | pass |
| `20261210-172207-lv01d-n02-1x1m` | succeeded | pass |
| `20261210-172207-lv01d-n03-2x512k` | succeeded | pass |
| `20261210-172207-lv01d-n04-8x256k` | unsuccessful | fail |
| `20261210-172207-lv01d-n05-12x256k` | unsuccessful | fail |
| `20261210-172207-lv01d-n06-16x256k` | unsuccessful | fail |
| `20261210-172207-lv01d-n07-24x256k` | unsuccessful | fail |
| `20261210-172207-lv01d-n08-32x256k` | unsuccessful | fail |
| `20261210-172207-lv01d-n09-4x512k` | succeeded | pass |
| `20261210-172207-lv01d-n10-8x512k` | succeeded | pass |
| `20261210-172207-lv01d-n11-2x1m` | succeeded | pass |
| `20261210-172207-lv01d-n14-48x256k` | unsuccessful | infeasible |
| `20261210-172207-lv01d-r01-res-1x512k` | succeeded | pass |
| `20261210-172207-lv01d-r02-res-2x512k` | succeeded | pass |
| `20261210-172207-lv01d-r03-res-6x256k` | unsuccessful | fail |
| `20261210-172207-lv01d-r05-res-8x256k` | failed | fail |
| `20261210-172208-lv01d-n12-4x1m` | succeeded | pass |
| `20261210-172208-lv01d-n13-8x1m` | succeeded | pass |
| `20261210-172208-lv01d-r04-res-1x1m` | succeeded | pass |
| `20261210-182521-lv01d-n04-8x256k` | succeeded | pass |
| `20261210-182521-lv01d-n05-12x256k` | succeeded | pass |
| `20261210-182521-lv01d-n06-16x256k` | unsuccessful | fail |
| `20261210-182521-lv01d-n07-24x256k` | succeeded | pass |
| `20261210-182521-lv01d-n08-32x256k` | succeeded | pass |
| `20261210-201415-lv01d-d01-1x512k` | succeeded | pass |
| `20261210-201415-lv01d-d02-1x1m` | succeeded | pass |
| `20261210-201415-lv01d-d03-2x512k` | succeeded | pass |
| `20261210-201415-lv01d-d04-8x256k` | succeeded | pass |
| `20261210-201415-lv01d-d05-12x256k` | succeeded | pass |
| `20261210-201415-lv01d-d09-4x512k` | succeeded | pass |
| `20261210-201415-lv01d-d10-8x512k` | succeeded | pass |
| `20261210-201415-lv01d-d11-2x1m` | succeeded | pass |
| `20261210-201415-lv01d-d12-4x1m` | succeeded | pass |
| `20261210-201415-lv01d-d13-8x1m` | succeeded | pass |
| `20261210-201416-lv01d-d06-16x256k` | succeeded | pass |
| `20261210-201416-lv01d-rd3-res-6x256k` | unsuccessful | fail |
| `20261210-201529-lv01d-n06-16x256k` | succeeded | pass |
| `20261210-210218-lv01d-d07-24x256k` | succeeded | pass |
| `20261210-210218-lv01d-d08-32x256k` | unsuccessful | fail |
| `20261210-210218-lv01d-d15-36x256k` | unsuccessful | infeasible |
| `20261210-210218-lv01d-d16-16x512k` | succeeded | pass |
| `20261210-210218-lv01d-d17-20x512k` | succeeded | pass |
| `20261210-210218-lv01d-d18-12x1m` | succeeded | pass |
| `20261210-210218-lv01d-n15-36x256k` | succeeded | pass |
| `20261210-210218-lv01d-n16-16x512k` | succeeded | pass |
| `20261210-210218-lv01d-n17-20x512k` | succeeded | pass |
| `20261210-210218-lv01d-n18-12x1m` | succeeded | pass |
| `20261210-215924-lv01d-d19-28x256k` | succeeded | pass |
## Review fixes (2026-12-11, iteration 2)
### Resolve overflow fails closed (patches 0007, 0008)
- At start, the serve path computes how many slots one slot's widest resolve can need: rows x (cap / page + 2). That is `o.spec` rows with slots, or the verifier width for a solo engine. If a streamed pool is smaller, the engine refuses to start. The message names `--kv-resident` N, the window width and the smallest N that fits.
- At run time the resolve kernels set a process-wide flag in mapped host memory when a call cannot place every selected block. The flag is always on. It is read after the stream sync that already ends every solo window, batch window and native token, and an overflowed window or token is failed with an error instead of returned. At state release the device counters are always read and an overflow is logged, without `BASALT_QWEN4_BASIN_STATS`.
- Host test `qwen4exp_kv_stream_refusal_test`: tested pools (20,480 / 40,960 / 81,920 cells) accept a 9-row window; 4,096 cells refuses it; the minimum N named fits exactly, and one slot less is refused. A 10-row window at 20,480 cells is refused.
- Patch 0007 first sized the check by the verifier's total batch rows (`max_t`). gpuq `20261211-004235-lv01-c-dflash` failed on that: c04, c09 and c12 (2-4 slots, DFlash2 d8) were refused at start, and `20261211-004235-lv01d-d20-4x256k` was refused in all three attempts ("cannot hold a 16-row / 32-row window"). Each slot's resolve sees at most its own segment (8 rows), so this was an engine defect in the check, not an overflow. Patch 0008 sizes the check by one slot's window.
- Smoke check (`lv01_smoke.py`, `wide_window_refused`): `--spec 16 --drafter dflash2` at `--kv-resident 20480` must exit non-zero with the engine's refusal line, and the tested 9-row configuration must log no overflow line.
### Graders and new case
- `map_reset_after_cancel`, `map_reset_between_requests` and `map_reset` in `basin_matrix.py` now read the engine's ordered log. Between finished request i (`basalt serve: prompt ... generated ...`, `(cancelled)` for the cancelled one) and request i+1, the engine must log either the slot's `basin: kv stream (new sequence)` counter lines with calls > 0 (a fresh request resets the map) or a `conversation cache: restored` line (a resumed request). The cancel check needs reset lines right after the cancelled request. I replayed the previous matrix logs through these parsers: c06 gave 10 resets after the cancelled request; c07 gave reset, restore, restore for A->B, B->A2, A2->B2.
- New case `c14_stale_tail`: one slot, prompts of about 36,000, 12,000, 2,500 and then 30,000 tokens, each byte-compared with a resident server. The host copy is not cleared on reset, so a read past the committed length would return the previous request's cells.
### n03 retry explained
`20261210-172207-lv01d-n03-2x512k` a1 was unsuccessful because both sessions ended with `end=stop` after 3 generated tokens: the engine's server.out shows `s2 done pp=512280 ... tg=3 ... end=stop` and the same for s1. So the run was 0/2 exact, the two sessions never decoded at the same time, and the hit rate (60.3%) covers prefill only. This is the serve layer ending a reply on its own stop text, the case the harness retries for. a2 passed 2/2.
### Transfer overhead against resident (iteration 2 pairs)
Decode tok/s = aggregate while all sessions decode (`decode_tokps_overlap_total`, result.json). Every job below: gpuq state succeeded, verdict pass, all sessions exact at max_context - 8, all decoding at once, 10,240 experts. Tiered engine for d01-d03: sha256 c8d0efcb...; resident references ran on the same engine with no `--kv-resident`.
| config | resident (job, tok/s, peak VRAM MiB) | tiered (job, tok/s, peak VRAM MiB, hit %, PCIe rx MB/s, miss blocks per round) | change |
|---|---|---|---|
| DFlash2 1x512K, 40,960 hot | `20261211-004235-lv01d-rd11-res-1x512k` 752.6, 28,312 | `20261211-004240-lv01d-d01-1x512k-eng2` 673.1, 26,017, 82.3, 2,163, 564 | -10.6% |
| DFlash2 1x1M, 40,960 hot | `20261211-004235-lv01d-rd12-res-1x1m` 614.2, 28,298 | `20261211-004240-lv01d-d02-1x1m-eng2` 576.8 | -6.1% |
| DFlash2 2x512K, 40,960 hot | `20261211-004235-lv01d-rd13-res-2x512k` 796.1, 28,345 | `20261211-004240-lv01d-d03-2x512k-eng2` 722.3, 26,539, 82.4, 2,725, 617 | -9.3% |
| native 4x256K, 20,480 hot | `20261211-004235-lv01d-r06-res-4x256k` 702.5, 30,642 | `20261211-004235-lv01d-n19-4x256k` 634.8, 25,764, 79.1, 1,989, 107 | -9.6% |
| DFlash2 1x512K, `--stats 0` | `20261211-004235-lv01d-rd15-res-1x512k-nostats` 765.5, 28,311 | `20261211-004235-lv01d-d21-1x512k-nostats` 667.7, 26,018, -, 2,261, - | -12.8% |
| DFlash2 4x256K, 20,480 hot | `20261211-004235-lv01d-rd14-res-4x256k` 1,300.3, 31,351 | `20261211-013834-lv01d-d20-4x256k` 1,097.3, 26,487, 77.1, 4,854, 821 (engine b9824c34..., patch 0008) | -15.6% |
- The measured cost is 6-11% at 79-82% hit and 15.6% for DFlash2 4x256K at 77% hit (4.9 GB/s PCIe rx), against AFTERSHOCK's 3-6% estimate. The earlier native pairs at 99.7% hit stayed within ±3%. The cost follows the miss rate.
- Per-window logging (`BASALT_QWEN4_BASIN_STATS=1`): stats on and off differ by 0.8% tiered (d01 673.1 vs d21 667.7) and 1.7% resident (rd11 752.6 vs rd15 765.5), within run-to-run noise. Capacity numbers measured with stats on stand.
- d01 on this engine (673.1) is 2.2% below the earlier `20261210-201415-lv01d-d01-1x512k` (688.1). One run each: noise or the always-on overflow check, not separated.
- Each pair is one run; earlier pairs varied by about ±3%.
## FLAGGED for planning: tier cost, capacity payoff, untested headroom
1. **The tier costs 6-11% of decode at 79-82% hit, and 15.6% for DFlash2 4x256K at 77% hit.** That is above AFTERSHOCK's 3-6% estimate. Below the resident ceiling (1x512K, 1x1M, 2x512K, 4x256K) the tier only adds cost. The fully resident bypass (patches 0009, 0010, section below) now switches those starts to resident automatically, at resident speed (-0.6% to -0.8%).
2. **Above the resident ceiling the tier wins clearly.** The best resident DFlash2 configuration with all 10,240 experts is 4x256K at 1,300 tok/s; 6x256K resident drops to 8,783 expert slots. Tiered DFlash2 reaches 1,463 (8x256K), 1,746 (16x256K) and 1,889 tok/s (28x256K, +45%), and 12x1M at 875 tok/s.
3. **Unused VRAM headroom that could buy back the cost (measured since; see Hot-cache size sweep: 81,920 cells recovers 15% at 4x256K).** Tiered DFlash2 1x512K peaked at 26,017 MiB against 28,312 MiB resident, so about 2.2 GiB is free. A larger hot set (`--kv-resident` above 40,960 cells per QSA layer per slot) should raise the 82% hit rate and lower the transfer cost. A sweep of `--kv-resident` (for example 40,960 / 61,440 / 81,920 / 122,880) against hit rate, PCIe rx and tok/s at 1x512K and 8x256K DFlash2 is the next tuning experiment. For many-session runs the same trade applies per slot: hot cells x sessions x 10 layers x 576 B.
4. **The miss traffic is mostly DFlash2 width.** Native 4x256K misses about 107 blocks per layer-round; DFlash2 misses 560-640 per window at the same hit rate class. Other levers: draft depth vs hit rate, and prefetching the next window's likely blocks. Neither has been measured.
## Fully resident bypass (LV-01A; patches 0009, 0010)
- **Decision at start (0009).** With `--kv-resident` given (one card, serve), the tiered start adds each streamed state's whole K/V and pooled keys to its own expert-cache accounting. If all experts still fit, it logs `basin: N sessions resident would take X GiB more VRAM -> S of 10240 expert slots; the whole context fits resident: bypassing the tier` and re-executes itself with `--kv-resident 0`. That re-executed start is the resident path itself, so its bytes and speed are the resident engine's. It logs `basin: fully resident bypass: ...`. `BASALT_QWEN4_BASIN_FORCE_TIER=1` keeps the tier on; the tier test harnesses set it.
- **Defect found and fixed (0010).** `20261211-020600-lv01d-b04-6x256k-auto` (native 6x256K, 3/3 attempts unsuccessful) was a real decision fault, not a grader defect. The start estimated 7.76 GiB more for resident and 10,240 of 10,240 slots, and bypassed. At full occupancy the resident run's expert cache fell 10,240 -> 10,080 -> 9,181. All six sessions were still exact, at 813-818 tok/s. The boot accounting misses memory the resident start takes at run time: the 1,958 MiB pinned checkpoint pool and the elastic KV's use of the cache tail. Fix: the bypassed start re-checks at session prepare, when everything is loaded and the checkpoint pool is reserved. It computes the cells every session can back from the VRAM above the reserve and window headroom without taking any expert slot (`basin: bypass check: C of F cells fit beside every expert`). If that is short of every session's whole context, it re-executes with the asked `--kv-resident` and the tier forced, and that start logs `basin: bypass undone: ...`.
### Bypass speed against resident (engine 5da16a29..., patch 0009)
| config | bypass job, tok/s, peak VRAM MiB, min experts | resident reference | change |
|---|---|---|---|
| native 4x256K, asked `--kv-resident 20480` | `20261211-020600-lv01d-b01-4x256k-bypass` 698.4, 30,652, 10,240 | `20261211-004235-lv01d-r06-res-4x256k` 702.5, 30,642 | -0.6% |
| DFlash2 4x256K, asked 20480 | `20261211-020600-lv01d-b02-4x256k-bypass` 1,289.8, 31,351, 10,240 | `20261211-004235-lv01d-rd14-res-4x256k` 1,300.3, 31,351 | -0.8% |
| DFlash2 1x512K, asked 40960 | `20261211-020600-lv01d-b05-1x512k-bypass` 746.5, 28,311, 10,240 | `20261211-004235-lv01d-rd11-res-1x512k` 752.6, 28,312 | -0.8% |
All three: state succeeded, verdict pass, all sessions exact, peak VRAM equal to the resident run within 10 MiB, no streaming line and no counter lines after the bypass line. `20261211-020600-lv01d-b03-6x256k-auto` (DFlash2 6x256K) kept the tier: 1,277.7 tok/s, 10,240 experts, 77.2% hit. The resident 6x256K DFlash2 reference loses experts (8,783 slots, `20261210-201416-lv01d-rd3-res-6x256k`). Matrix case `c15_auto_bypass` (2x64K, bytes equal to resident) passed in `20261211-020600-lv01-c-dflash` and `20261211-020600-lv01-c-native`. Smoke `auto_bypass` passed in `20261211-020600-lv01-smoke7`.
## Hot-cache size sweep (engine 5da16a29..., tier forced)
DFlash2 d8, FP8 indexer, every job state succeeded, verdict pass, all sessions exact, 10,240 experts.
| config | `--kv-resident` cells | job | tok/s | peak VRAM MiB | hit % | PCIe rx MB/s | miss blocks per window |
|---|---|---|---|---|---|---|---|
| 1x512K | 40,960 | `20261211-020600-lv01d-sw-1x512k-h40960` | 757.0 | 26,017 | 82.8 | 2,020 | 609 |
| 1x512K | 61,440 | `20261211-020600-lv01d-sw-1x512k-h61440` | 689.3 | 26,129 | 85.4 | 1,802 | 471 |
| 1x512K | 81,920 | `20261211-020600-lv01d-sw-1x512k-h81920` | 691.1 | 26,243 | 87.2 | 1,646 | 405 |
| 1x512K | 122,880 | `20261211-020600-lv01d-sw-1x512k-h122880` | 695.1 | 26,471 | 90.3 | 1,361 | 307 |
| 4x256K | 20,480 | `20261211-020600-lv01d-sw-4x256k-h20480` | 1,089.7 | 26,487 | 77.5 | 4,725 | 809 |
| 4x256K | 40,960 | `20261211-020600-lv01d-sw-4x256k-h40960` | 1,182.7 | 26,943 | 87.2 | 3,084 | 463 |
| 4x256K | 61,440 | `20261211-020600-lv01d-sw-4x256k-h61440` | 1,196.2 | 27,399 | 90.3 | 2,420 | 352 |
| 4x256K | 81,920 | `20261211-020600-lv01d-sw-4x256k-h81920` | 1,252.2 | 27,847 | 92.2 | 2,039 | 287 |
| 4x256K | 122,880 | `20261211-020600-lv01d-sw-4x256k-h122880` | 1,228.0 | 28,735 | 95.2 | 1,346 | 173 |
- 4x256K: going from 20,480 to 81,920 hot cells raises the hit rate from 77.5% to 92.2%, cuts PCIe rx 2.3x and raises decode 15% (1,089.7 -> 1,252.2 tok/s, 3.7% below resident rd14). 122,880 is no faster (1,228.0, within noise of 81,920).
- 1x512K: hit and PCIe improve the same way, but decode stays at 689-695 tok/s from 61,440 to 122,880. The 40,960 point (757.0) is an outlier against the three earlier runs of the identical configuration (`20261210-201415-lv01d-d01-1x512k` 688.1, `20261211-004240-lv01d-d01-1x512k-eng2` 673.1, `20261211-004235-lv01d-d21-1x512k-nostats` 667.7). Same-configuration runs therefore spread by about 13%, so single-session differences under that are not resolved; a repeat (`20261211-030008-lv01d-sw-1x512k-h40960-p10`) is queued. With one session, decode is not limited by the miss traffic once hit is above about 83%.
- Each hot cell costs 5,760 B of VRAM per slot (10 QSA layers x 576 B): 81,920 cells is 0.44 GiB per slot, against 0.11 GiB at 20,480. Peak VRAM rose 1,360 MiB for 4 slots from 20,480 to 81,920, matching that.
- **Recommended default: 81,920 hot cells per QSA layer per slot** for configurations up to about 8 sessions. It was the best measured point for 4x256K and costs nothing in decode at 1x512K. Many-session configurations need less. At 28x256K, 81,920 cells take 12.3 GiB of slots against 3.1 GiB at 20,480; that does not fit beside 10,240 experts. Their default stays 20,480 until measured. Untested: a hot size chosen automatically from free VRAM after the expert cache (the same accounting the bypass uses).
- Untested levers, recorded: DFlash2 draft depth against hit rate (a window's 8 rows miss 2.8-7x the blocks of a native round), and prefetching the next window's likely blocks.
### Mode selection (owner decision 2026-12-11)
The engine keeps its current switches: no `--kv-resident` = resident (arm F), `--kv-resident N` = auto (tiered start, bypass to resident when everything fits, undone by the resident start's check when it does not), `--kv-resident N` with `BASALT_QWEN4_BASIN_FORCE_TIER=1` = always tiered. A `resident|tiered|auto` choice is to be exposed in the Nix service wrapper, not as a new engine flag. A bypassed start takes 18-22 s to ready against 11.6-12.1 s resident (b01/b02/b05 against r06/rd14/rd11); an undone bypass adds a second restart (measured by the b04 rerun).
### Production target (owner direction 2026-12-11)
The production deployment will run **tiered** (`BASALT_QWEN4_BASIN_FORCE_TIER=1` in the Nix wrapper), not auto: 8-12M tokens of KV in total across many connections whose contexts vary. What the measurements so far say for that target:
- Measured nearby: 36x256K native (9.4M tokens), 28x256K DFlash2 (7.3M), 12x1M in both modes (12.6M), all exact with 10,240 experts. 12x1M pinned 67.5 GiB of host K/V and left 29.6 GiB of MemAvailable.
- Host K/V is allocated per slot at the full `--max-context` (sessions x max_context x 5,760 B), whatever each connection actually uses. With varying contexts, the pinned bill is set by slots x the largest context allowed, not by the 8-12M in use: 12M tokens of capacity costs about 64 GiB pinned. Basalt does have dynamic pools, but none covers the streamed host copy. The elastic KV (`kv_arena`/`QsaKvGroup`, VMM pages backed on demand from the expert cache's tail; `2c987811`, `ca817de1`, `570daa13`) is VRAM-only and is switched off whenever `--kv-resident` is set (`elastic_kv_floor` and `pooled_slots` both require `kv_resident == 0`; `kv_elastic_state` requires `kv_mode == 0`). The conversation cache's parked tier (`76e8077e`, `95685497 --conversation-cache-total-mib`, disk tier `bc811e11`) pools idle conversations in RAM and on disk, not the live streamed K/V. Extending the elastic arena's on-demand backing to the pinned host copy (map host pages as a sequence grows instead of `cudaHostAlloc` at max_context) is the missing piece; not built.
- Hot cells are per slot: at many slots, 20,480 cells (0.11 GiB per slot) is the measured setting. 81,920 is measured only up to 4 slots and would take 12.3 GiB at 28 slots.
- Untested for this target: mixed-length connections in one server (every capacity run used equal contexts), and the tier's cost at 8-12M with DFlash2 against a resident run, which cannot be measured because resident does not fit.
### 6x256K native bypass defect: found and fixed (patch 0011, orchestrator, 2026-12-11)
Cause, from the engine log of `20261211-030008-lv01d-b04-6x256k-auto-p10`: the resident start's bypass check ran right after the
prompt-path warm-up, when the warm-up reads had already freed the buffers they keep of their own. It found "1572864 of 1572864 cells
fit beside every expert (10.18 GiB free above the reserve)". During the run, a prompt read beside the five decoding sessions holds a
3.02-3.30 GiB buffer of its own while the sixth session's K/V is mapped (log: "a read keeps its buffers in 3.02 GiB of memory of its
own"), and the first slot drop (10240 -> 10080) came at that admission. 7.76 GiB of K/V plus a 3.02 GiB read is more than 10.18 GiB.
Fix (Basalt `lv01-basin`, patch `0011-fix-qwen4exp-LV-01-BASIN-the-bypass-check-holds-back.patch`): each read part records the largest
own buffer it has held (`own_peak`), and the bypass check subtracts the largest one from its free figure. Engine
`/nix/store/37q8khjvip8ymjchipi1383qprwgcq7s-basalt-qwen4-lv01-0.7.2`, bin/basalt sha256
`5d92c69f4a1c4a8ef289122171319204405e9e6de2cd49f21e87eada6c2a3a60`.
Reruns on that engine, all succeeded/pass:
- `20261211-034651-lv01d-b04-p11b` (6x256K native, auto): "bypass check: 1162752 of 1572864 cells fit beside every expert (6.88 GiB
  free above the reserve and a 3.30 GiB prompt read); full occupancy would take expert slots: undoing the bypass", then "bypass undone",
  ran tiered, all sessions exact, 10,240 experts.
- `-b03-p11b` (6x256K DFlash2, auto): the start-time estimate already kept the tier (10079 of 10240), pass.
- `-b01-p11b` (4x256K native) and `-b05-p11b` (1x512K DFlash2), bypass expected: the check still keeps resident ("1048576 of 1048576",
  "524288 of 524288" with the 3.30 / 3.37 GiB read held back), pass.
The three jobs `20261211-034533-lv01d-b0{1,3,4}-p11` were submitted before the engine was imported; their cmd was neutralised (verdict
note "superseded") and they record as unsuccessful.
Patch 0010 jobs read after the close of iteration 2: `20261211-030008-lv01d-b05-1x512k-bypass-p10` and
`-sw-1x512k-h40960-p10` succeeded, pass. Case results on patch 0010 (`20261211-030008-lv01-c-dflash`, `-c-native`, both pass):
`c14_stale_tail` pass (30.5 s DFlash2, 31.5 s native), `c15_auto_bypass` pass (31.7 s, 29.9 s).
Patch 0010 reruns read: `20261211-030008-lv01-smoke8`, `-lv01-c-dflash`, `-lv01-c-native`, `-lv01d-b01-4x256k-bypass-p10`, `-lv01d-b02-4x256k-bypass-p10`, `-lv01d-b03-6x256k-auto-p10`: succeeded, pass.
