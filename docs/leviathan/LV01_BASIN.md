# LV-01 BASIN: full-history tiered KV (FEAT-001)

Engine: Basalt branch `lv01-basin` (patches `patches/overclock/lv01/` on top of arm F). Opt-in: `--kv nvfp4 --kv-resident N` (N cells of hot K/V per QSA layer per slot, minimum 20,480). Without `--kv-resident` the engine is arm F.

Storage: exact NVFP4 K/V codes and scales for every cell live in a pinned, device-mapped host copy per QSA layer per state (identity layout, 4-cell pages = one indexer block). VRAM holds N cells of pages and a page table. The full-history indexer stays in VRAM and grows with context; GPU memory is not constant in context length. Host bytes are the complete K/V of every state: sessions x 10 QSA layers x max context x 576 B per cell per layer for NVFP4 (2 KV heads x (K + V) x 144 B). Measured: 0.35 GiB for one 65,536-cell state.

Mechanism (existing kv_stream, extended to NVFP4): after top-k, a device-side resolve (one block per map) stamps hits, claims misses once, picks CLOCK victims that never include a block used in the same call, then a zero-copy gather copies missed blocks from the host copy. One resolve call covers all rows of a verification window (the row union). All in-graph, no CPU sync.

FEAT-001 changes: fused prelude for streamed NVFP4/Q4_0 (appends write host always, VRAM slot only if resident); segment (batch) windows accept streamed Q4_0/NVFP4 (copy_seg q4 runs); `kv_has_batch_kernels` true for streamed q4; pinned K/V freed only after `cudaDeviceSynchronize`; `BASALT_QWEN4_BASIN_STATS=1` logs per-state counters (calls, lookups, misses, hits, overflow) and reports resolve overflow; `BASALT_QWEN4_BASIN_FAIL_HOSTALLOC=N` fails the Nth pinned K/V allocation; a record-time warning when a window could need more blocks than slots.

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

Not covered yet: DFlash2/speculative serve windows (the smoke runs --spec 0), transfer overhead timing, 512K/1M prefill staging cost, the slot-reuse and prompt-split map-reset audit beyond qsa_state_zero and conversation restore, and a host-only sizing test for the accounting.
