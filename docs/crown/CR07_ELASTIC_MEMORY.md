# CR-07 elastic heterogeneous memory (FEAT-001..004)

## Engines
| Engine | Store path | `bin/basalt` sha256 | Built from | Used by |
|---|---|---|---|---|
| CR-07/CR-08 test engine | `/nix/store/ni50hbaq2a5wlk2jm3g1yb0fil0x3fp9-basalt-qwen4-crown-mem-0.7.2` | `1f210cba261d365725b9ee5c25655953072023a7b02a903377351a0b652da063` | `patches/crown/mem` 0001-0010 (drv `a6xa34z4`) | every FEAT-003 job, every capacity and growth run below (r10-r12) |
| Final engine (committed tree) | `/nix/store/19i5ignclcc0jr53njzxrmdb6nqq3bsp-basalt-qwen4-crown-mem-0.7.2` | `3d0d664d87ab9443ce7e7bcfd657bdcba68797c16df214e1a4330c3cfbf482fb` | 0001-0011 on `crownBase` (drv `db4jv8yv`, gremlin-4) | Tier 0 r13 jobs |
| Tests (final) | `/nix/store/7r8mi1rzarg3qxm7b7ywz5n87xpp2xvy-basalt-qwen4-crown-mem-tests-0.7.2` | `kv_stream_parity` `6ba96d3b...`, `kv_nvfp4_parity` `79d03657...` (unchanged since FEAT-001) | same | ctest 136/136 in the check phase (gremlin-3) |

Earlier engines: `af9c58a6` (FEAT-001, `4a4qgpjv`), `626c2b1a` (FEAT-002, `66dgk7lb`), empty-stack baseline `df602389` (`k7xyk3ra`).

The FEAT-003 findings say the CR-08 engine was built from 0001-0011. That is wrong: the derivation of `ni50hbaq` has no 0011. Patch 0011 only removes an unused local in `host_kv_pool.hpp::share()`, but the binary differs, so Tier 0 was rerun on the final engine (r13, below).

`crownMem` is now `ocDirs crownBase ++ patches/crown/mem`. `crownBase = asF ++ [lv01 lv05up]` is the list of `basalt-crown-base` in `docs/crown/CROWN_BASE.md` (flake `ef27147`). Every patch directory has the same git tree id in both flakes, so the base derivations are the same.

## Design as built
Basalt branch `crown-mem` (off `lv01-basin`), exported as `patches/crown/mem` 0001-0011.

- **D1 host backing.** `HostKvPool` (`include/basalt/models/qwen4exp/decode/host_kv_pool.hpp`, header-only accounting, CPU-tested) with two backends in `decode/host_kv_pool.cpp`:
  - Host VMM (default): `cuMemCreate` with `HOST_NUMA`, `cuMemMap` and `cuMemSetAccess` for host and device. The GPU gathers through the same VA, so captured graphs keep their addresses.
  - `BASALT_QWEN4_KV_HOST_BACKEND=pinned`: the whole ceiling in one `cudaHostAlloc`, still accounted by the pool.
  - The probe (gpuq `20261211-050956-crown-mem-vmm-probe`) measured: host granularity 2,097,152 B, map 339 us and unmap 195 us median per chunk. The mapped 2,304 B block gather ran at 25.93 GB/s on host VMM vs 25.57 GB/s on cudaHostAlloc.
  - The c-suite showed the two backends give identical replies (`-r2-backend-cmp`). GPU-initiated mapped gathers are unchanged and there is no DMA path.
- **D2 commit unit.** A chunk is the backend granularity (2 MiB). Each layer range is one VA reserve with one chunk-aligned array per K/V part (NVFP4 K and V, 1,152 B per block each) plus a 1,024 B pad. A 4-cell block may straddle chunks; commits back the whole byte extent. The base chunk is committed at open and never trimmed. Fresh chunks are zeroed on the CPU.
- **D3 commit-ahead invariant.** `QfnEngine::slot_host_back` runs before every window, append and prefill chunk. It commits `positions + 2 * kVerifySegMaxT + 64` cells on every side and layer of the slot. `kv_stream.cu` resolve only names selected ids (bounded by the committed position plus the window rows), so no kernel clamp was needed.
- **D4 budget and ceilings.**
  - `--kv-ram-pool-mib M` (needs `--serve` and `--kv-resident`; refused above RAM minus `--ram-reserve-mib`). 0 keeps LV-01 whole pinning; with the pool and slot contexts off, the engine is bit-for-bit lv01 (r2/r8 c-suite pool0 = lv01).
  - `--slot-contexts CxN[,CxN]`: per-slot ceilings fixed at start. Slot 0, the solo session, keeps `--max-context` state but reports its own ceiling.
  - The serve layer picks the smallest empty slot that holds prompt + margin.
- **D5 reclamation.** `slot_kv_trim` drains the device, then trims to `cells_needed(positions)` (0 means the base chunk only). Ranges carry generations, and rollback never shrinks below the committed length.
- **D6 failure recovery.** A short commit leaves earlier chunks mapped and returns `Status::Refused`, which the serve layer maps to `BWAIT` (idle conversations are parked). A running slot is never aborted. Commits are all-or-rollback across the layers and sides of a slot. Engine lines: `host K/V pool:`, `host K/V: slot N backs C cells (was P)`, `... gives back ...`, `... cannot back ...`.
- **D7 adaptive residency.** `--kv-resident auto` (`serve/kv_auto.hpp`) is a start-time pick:
  - Up to 4 sessions get 81,920 hot cells per layer; more sessions get 20,480.
  - A window wider than the class can hold is refused, naming its minimum.
  - On an expert shortfall the engine restarts once with a smaller pick, or refuses. It never evicts experts.
  - There is no live resident/tiered transition; the startup bypass stays the fallback.
- **Ledger.** One `KV ledger:` line (and INFO `kv_*` words) reports: admitted of slots, active, logical, committed, host physical (with budget and fragmentation), hot cells and MiB, and workspace. It prints at start and when admitted slots, committed tokens (by 65,536) or host bytes (by 512 MiB) move.

**Compared with #2173.** The flag name `--kv-ram-pool-mib` and the `KvArena` reserve/extent/flat-fallback pattern were kept. CR-07 adds:
- per-slot ceilings;
- the mapped host VMM backend instead of DMA staging, because BASIN's GPU-initiated gathers need stable mapped VAs;
- the all-or-rollback commit tied to the existing Refused/BWAIT path.

The BASIN properties are unchanged: exact NVFP4 codes and scales, complete host history, the GPU full-history indexer, GPU recurrent state, device CLOCK, 4-cell blocks, the speculative row union, rollback and ownership, resident bypass, and expert-residency protection.

## Correctness (Tier 0, before any capacity run)
Every job here is `succeeded` with verdict `pass`, read with `gpuq status` and the job's own verdict file. Each verdict comes from the engine's own lines and counters and from response bytes, never from file names.

- **FEAT-001, engine af9c58a6:**
  - `20261211-055120-crown-mem-r2-parity`;
  - `-r2-c-native-pool0` and `-r2-c-dflash-pool0` (equal to lv01);
  - `-r2-c-native-pool16384` and `-r2-c-dflash-pool16384` (incl. c16-c20);
  - `-r2-identity-vmm` and `-r2-identity-pinned` (1x64K and 4x256K, tiered pool vs resident byte-identical);
  - `-r2-backend-cmp`.
  - Superseded: `20261211-050956-crown-mem-c-{native,dflash}-pool16384` were **unsuccessful** on c18 (BatchWindow bounded by the lead slot's context, fixed in `ebdb804d6`).
- **FEAT-002, engine 626c2b1a:** `20261211-091403-crown-mem-r3-parity`, `-r3-c-native-pool0`, `-r3-c-native-pool16384`, `-r3-c-dflash-pool16384`.
- **FEAT-003, engine 1f210cba:** `20261211-161330-crown-mem-r4-parity`, `20261211-190843-crown-mem-r8-c-{native,dflash}-pool{0,16384}` (c01-c25).
- **Final engine 3d0d664d:** `20261211-223209-crown-mem-r13-final-c-{native,dflash}-pool{0,16384}`, results in the table at the end. The parity binaries are unchanged (same sha256), so r4-parity covers them.

## Memory model (refit, FEAT-002)
`tools/leviathan/basin_model.py` and `data_gpu_model.json` are fitted on `tools/leviathan/data/basin_probes.json`: 86 rows, lv01 boots plus the crown-mem boot probes `20261211-091408-crown-mem-r3-boots-{dflash,native,extra}`. The terms are documented in `docs/crown/CR07_MEMORY_MODEL.md`.

The engine keeps every expert iff `X - reserve - draft - late - first >= 10240 x 1.688 MiB`, where:
- X is the free VRAM at sizing: `x0 - d*N - c_solo*max_ctx - c_sess*sum(ctx) - k_pin*pinned GiB - sum(slot bytes)`. Native: x0 28,288 MiB, d 1.579 MiB, c_solo 300.3 MiB/Mtok, k_pin 2.287 MiB/GiB. DFlash2: 27,809, 7.514, 255.6, 2.032.
- late + first is fixed + per-session + per-session-Mtok, plus an 8 MiB graph term per captured row count. DFlash2 rows are `min(256, 8 x sessions)`.

Fit errors on the 86 probe rows:

| Family | Rows | Free-at-sizing abs. error (median / max) | Late+first abs. error (median / max) | Expert-slot error (max) |
|---|---|---|---|---|
| native | 44 | 21.9 / 695.7 MiB | 0.6 / 454.0 MiB | 0 slots |
| DFlash2 | 42 | 5.0 / 54.8 MiB | 0.4 / 1.7 MiB | 6 slots |

The native maximum comes from `20261210-172208-lv01d-n12-4x1m`, a configuration with an 8.3 GB surplus, so it does not move a feasibility decision. Near the edge the model matched the engine within 15 MiB: 36x256K native, 530 MiB engine surplus with the pool off and 622 MiB with it on; 28x256K DFlash2, 418 / 500 MiB.

**Preflight fix (the 32x256K DFlash2 case).** LEVIATHAN's two-point DFlash2 line missed that the verify-window rows reach `kVerifyMaxT = 256` at 32 sessions. The refit adds the graph term. Preflight now refuses 32x256K DFlash2 before anything is allocated: gpuq `20261211-195932-crown-mem-r10-cap-d32x256k-dflash`, `infeasible_by_accounting`, predicted 9,723 expert slots, 871 MiB short. The engine's own boot probe gave 9,729 slots (r3-boots-dflash `b-d32-*`). gpuq records the job as **unsuccessful** because its verdict is `infeasible`, not `pass`. This is a real measurement made with the card free, not a contention artefact.

## Capacity, mixed-context and growth runs (item 9)
Harness: `tools/leviathan/basin_capacity.py` through `tools/crown/jobs/job_crown_mem_cap.sh` (wrappers `job_crown_mem_cap_*.sh`), and `tools/crown/mem_growth.py` through `job_crown_mem_growth{,_native,_dflash}.sh`. Results are under `esnixi:/var/lib/foxfire/crown/mem/{cap,growth}/`.

A capacity verdict is `pass` only from measured fields:
- every session exact (prompt + completion = ceiling - 8, finish `length`);
- every session decoding at once;
- 10,240 expert slots;
- no pool waits, crash or overflow line;
- engine ledger lines with committed tokens and every slot admitted.

Per-run telemetry (tok/s, PCIe, hit rate) is recorded as telemetry only.

Results (all on engine 1f210cba, every one `succeeded` / `pass`):
- **(a) 16x262,144 + 4x1,048,576 = 8,388,608 tokens, pool on, tiered.**
  - Native, `20261211-210052-crown-mem-r12-cap-m8m-native`: held 8,388,448 tokens (each session exactly its ceiling - 8), ledger committed 8,388,580; 20 admitted, 20 active and 20 decoding at once; 10,240 experts; VRAM peak 28,651 MiB; host 46,600 MiB committed of a 49,152 MiB budget.
  - DFlash2, `20261211-204204-crown-mem-r12-cap-m8m-dflash`: held 8,388,448, committed 8,385,592, 20 / 20 / 20, 10,240 experts, VRAM peak 30,595 MiB, host 46,720 MiB.
- **(c) Other mixtures from the model's feasible region:** 28x262,144 + 1x1,048,576 native (8,388,608 tokens, 29 sessions); 8x1,048,576 + 8x262,144 DFlash2 (10,485,760 tokens, 16 sessions).
- **(d) 32x256K DFlash2:** refused by preflight (see the memory model section).
- **(e) `--kv-resident auto`:** the engine picked 81,920 hot cells at 4x256K and 20,480 at 28x256K, both at 10,240 experts.
- **(f) LEVIATHAN capacities with the pool on:** 36x256K native, 28x256K DFlash2, and 12x1M in both modes all pass.

| Job | Att. | gpuq state / verdict | Engine | Slots | Spec | Hot cells | Pool MiB | Result | Held tokens | Committed (ledger max) | Admitted / active (max) | Experts (min) | Decoding at once | VRAM peak MiB | Host committed MiB (max) | Fragmentation MiB | Mlocked GiB (peak) | MemAvailable min GiB | PCIe rx MB/s mean / max | Hit % | tok/s (overlap) | Failed checks |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `20261211-210052-crown-mem-r12-cap-m8m-native` | a1 | succeeded / pass | 1f210cba | 262144x16,1048576x4 | native | 20480 | 49,152 | pass | 8,388,448 | 8,388,580 | 20 / 20 | 10,240 | 20 | 28,651 | 46,600 | 787.7 | 0.04 | 53.18 | 3,141 / 7,546 | 77.90 | 988.9 |  |
| `20261211-204204-crown-mem-r12-cap-m8m-dflash` | a1 | succeeded / pass | 1f210cba | 262144x16,1048576x4 | dflash8 | 20480 | 49,152 | pass | 8,388,448 | 8,385,592 | 20 / 20 | 10,240 | 20 | 30,595 | 46,720 | 786.8 | 0.04 | 45.10 | 6,753 / 13,856 | 75.69 | 1,452.9 |  |
| `20261211-200629-crown-mem-r11-cap-mix-28x256k-1x1m-native` | a1 | succeeded / pass | 1f210cba | 262144x28,1048576x1 | native | 20480 | 49,152 | pass | 8,388,376 | 8,388,596 | 29 / 29 | 10,240 | 29 | 30,011 | 47,120 | 1,142.2 | 0.04 | 52.75 | 3,776 / 5,783 | 79.11 | 1,276.4 |  |
| `20261211-221101-crown-mem-r12-cap-mix-8x1m-8x256k-dflash` | a1 | succeeded / pass | 1f210cba | 1048576x8,262144x8 | dflash8 | 20480 | 61,440 | pass | 10,485,632 | 10,482,396 | 16 / 16 | 10,240 | 16 | 30,293 | 58,120 | 629.5 | 0.04 | 34.21 | 6,108 / 8,629 | 73.32 | 1,181.5 |  |
| `20261211-200629-crown-mem-r11-cap-auto-4x256k` | a1 | succeeded / pass | 1f210cba | 4x262144 | dflash8 | 81920 | 8,192 | pass | 1,048,544 | 1,018,432 | 4 / 4 | 10,240 | 4 | 27,860 | 5,600 | 157.4 | 0.04 | 97.00 | 2,011 / 3,711 | 92.28 | 1,253.0 |  |
| `20261211-200630-crown-mem-r11-cap-auto-28x256k` | a1 | succeeded / pass | 1f210cba | 28x262144 | dflash8 | 20480 | 45,056 | pass | 7,339,808 | 7,339,764 | 28 / 28 | 10,240 | 28 | 31,671 | 41,360 | 1,101.5 | 0.04 | 56.54 | 8,317 / 12,367 | 77.31 | 1,906.2 |  |
| `20261211-200630-crown-mem-r11-cap-n36x256k` | a1 | succeeded / pass | 1f210cba | 36x262144 | native | 20480 | 55,296 | pass | 9,436,896 | 9,437,168 | 36 / 36 | 10,240 | 36 | 31,163 | 53,120 | 1,417.9 | 0.04 | 47.00 | 4,989 / 8,113 | 79.36 | 1,697.9 |  |
| `20261211-200630-crown-mem-r11-cap-d28x256k` | a1 | succeeded / pass | 1f210cba | 28x262144 | dflash8 | 20480 | 45,056 | pass | 7,339,808 | 7,338,796 | 28 / 28 | 10,240 | 28 | 31,703 | 41,360 | 1,101.5 | 0.04 | 56.67 | 8,175 / 11,965 | 77.23 | 1,892.7 |  |
| `20261211-200630-crown-mem-r11-cap-n12x1m` | a1 | succeeded / pass | 1f210cba | 12x1048576 | native | 20480 | 72,000 | pass | 12,582,816 | 12,557,968 | 12 / 12 | 10,240 | 12 | 30,048 | 69,120 | 472.6 | 0.04 | 31.30 | 2,708 / 4,421 | 72.14 | 662.2 |  |
| `20261211-200630-crown-mem-r11-cap-d12x1m` | a1 | succeeded / pass | 1f210cba | 12x1048576 | dflash8 | 20480 | 72,000 | pass | 12,582,816 | 12,558,028 | 12 / 12 | 10,240 | 12 | 30,029 | 69,120 | 472.1 | 0.04 | 28.83 | 5,197 / 8,261 | 69.29 | 856.1 |  |

"Held" is the sum of prompt + completion tokens the serve layer reported. "Committed" is the engine ledger's maximum `committed_tokens`. The ledger prints in steps of 65,536 tokens, so it can trail the held total by up to one step. It also includes each slot's commit-ahead margin, so it can exceed the held total by `2 x 256 + 64` cells per slot.

### Growth (empty start, grow / shrink / regrow)
Phases: grow-a 4x100K, grow-b 2x600K, shrink 8 short conversations (replacing held ones), regrow-a 6x200K, regrow-b 2x900K, with max_tokens 8 each. Committed counts every conversation still held, idle ones included, so it is cumulative while 'tokens sent' is per phase. After shrink, the engine's `gives back` lines return slots to their base (99,944 -> 3,828 cells).

**`20261211-200030-crown-mem-r10-growth-native`** (succeeded / pass, engine 1f210cba, native, slots 262144x8,1048576x2, pool 28672 MiB): result pass, experts min 10240, VRAM peak 29304 MiB, MemAvailable min 84.25 GiB, boot 11.1 s

| Phase | Conversations | Tokens sent (prompt + completion) | Ledger committed peak | Committed after | Admitted | Active | Host MiB | Fragmentation MiB | Wall s |
|---|---|---|---|---|---|---|---|---|---|
| grow-a | 4 | 399,458 | 399,784 | 399,784 | 4 | 0 | 2,480 | 283.9 | 16.2 |
| grow-b | 2 | 1,243,820 | 1,643,764 | 1,643,764 | 6 | 3 | 9,280 | 250.5 | 52.7 |
| shrink | 8 | 30,041 | 1,659,084 | 1,274,620 | 10 | 2 | 7,200 | 198.3 | 4.0 |
| regrow-a | 6 | 1,204,862 | 2,456,960 | 2,456,960 | 10 | 6 | 13,680 | 183.5 | 40.6 |
| regrow-b | 2 | 1,876,856 | 3,090,028 | 3,090,028 | 10 | 4 | 17,120 | 146.0 | 89.2 |

Checks: loaded ok, all_phases_ran ok, all_requests_ok ok, experts_10240 ok, no_crash ok, no_overflow ok, no_pool_waits ok, ledger_pool_committed ok, committed_covers_held_each_phase ok, shrink_returns_below_grow_peak ok, regrow_exceeds_grow_peak ok

**`20261211-201939-crown-mem-r11-growth-dflash`** (succeeded / pass, engine 1f210cba, dflash8, slots 262144x8,1048576x2, pool 28672 MiB): result pass, experts min 10240, VRAM peak 30392 MiB, MemAvailable min 83.32 GiB, boot 13.1 s

| Phase | Conversations | Tokens sent (prompt + completion) | Ledger committed peak | Committed after | Admitted | Active | Host MiB | Fragmentation MiB | Wall s |
|---|---|---|---|---|---|---|---|---|---|
| grow-a | 4 | 399,461 | 399,812 | 399,812 | 4 | 0 | 2,480 | 283.8 | 16.2 |
| grow-b | 2 | 1,243,819 | 1,643,796 | 1,643,796 | 6 | 3 | 9,280 | 250.4 | 52.7 |
| shrink | 8 | 30,031 | 1,659,124 | 1,274,672 | 10 | 3 | 7,200 | 198.0 | 4.0 |
| regrow-a | 6 | 1,204,867 | 2,457,020 | 2,457,020 | 10 | 7 | 13,680 | 183.2 | 40.5 |
| regrow-b | 2 | 1,876,858 | 3,090,080 | 3,090,080 | 10 | 5 | 17,120 | 145.7 | 89.2 |

Checks: loaded ok, all_phases_ran ok, all_requests_ok ok, experts_10240 ok, no_crash ok, no_overflow ok, no_pool_waits ok, ledger_pool_committed ok, committed_covers_held_each_phase ok, shrink_returns_below_grow_peak ok, regrow_exceeds_grow_peak ok

### Failed and superseded runs (kept, reported as such)
- `20261211-200629-crown-mem-r11-cap-m8m-native`: unsuccessful / fail. All 20 sessions exact, 10,240 experts, ledger max 7,340,192 committed tokens, but only 19 of 20 decoded at once (`overlap_all_sessions`). Harness ordering defect: the best-fit slot picker gave a 256K prompt an empty 1M slot. Fixed in `620cb01`/`11de28b`/`9885971`; attempt 2 was stopped. The r12 rerun passed.
- `20261211-200629-crown-mem-r11-cap-m8m-dflash`: unsuccessful / fail. All 20 sessions exact, 10,240 experts, ledger max 7,315,028 committed tokens, but only 19 of 20 decoded at once (`overlap_all_sessions`). Harness ordering defect: the best-fit slot picker gave a 256K prompt an empty 1M slot. Fixed in `620cb01`/`11de28b`/`9885971`; attempt 2 was stopped. The r12 rerun passed.
- `20261211-195932-crown-mem-r10-cap-d32x256k-dflash`: unsuccessful / infeasible. Preflight refused it (`infeasible_by_accounting`, predicted 9,723 expert slots, 871 MiB short); nothing was allocated. This is the CR-07 answer for 32x256K DFlash2 (above).
- `20261211-200630-crown-mem-r11-cap-mix-8x1m-8x256k-dflash`: unsuccessful / fail. The first gate version waited its full 900 s because the ledger's admitted count falls when slots release, so the 256K prompts arrived after the 1M sessions had finished. Stopped and rerun as r12, which passed.
- `20261211-200030-crown-mem-r10-growth-dflash`: unsuccessful / fail. An orphaned process from another track held 20.6 GB of VRAM, so the engine booted with 1,435 expert slots (`experts_10240` failed). Its ledger rows equal the r11 rerun's within 60 tokens. Rerun as r11, which passed.
- r10 capacity jobs `20261211-195932-crown-mem-r10-cap-{m8m-native,m8m-dflash,mix-28x256k-1x1m-native,mix-8x1m-8x256k-dflash,n36x256k,d28x256k,auto-4x256k,auto-28x256k,n12x1m,d12x1m}`: all unsuccessful / fail at boot ('no room for the int8 head', 'no VRAM left for the expert cache', 'prefill buffers do not fit', or for auto-4x256k the auto refusal at 2,197 slots). The cause was the same orphan holding 20.6 GB (job `20261211-192839-cr03c-s1` had ended but its server escaped the runner's process-group kill; the parent killed it and the runner now kills by GPUQ_JOB env). All were rerun as r11/r12.

## Final engine 3d0d664d: Tier 0 c-suite (r13, read states)
Engine `/nix/store/19i5ignclcc0jr53njzxrmdb6nqq3bsp-basalt-qwen4-crown-mem-0.7.2`, sha256 `3d0d664d87ab9443ce7e7bcfd657bdcba68797c16df214e1a4330c3cfbf482fb` (each job log prints this hash). States from `gpuq status`, verdict from each job's verdict file and its `VERDICT` line. No case failed; not_applicable cases are those the mode or pool setting cannot exercise.
| Job | State | Verdict | Cases (26 lines) |
|---|---|---|---|
| `20261211-223209-crown-mem-r13-final-c-native-pool0` | succeeded | pass | 14 pass, 12 not_applicable |
| `20261211-223209-crown-mem-r13-final-c-native-pool16384` | succeeded | pass | 22 pass, 4 not_applicable (c02, c03, c20 need drafts; c23 no vision) |
| `20261211-223209-crown-mem-r13-final-c-dflash-pool0` | succeeded | pass | 16 pass, 10 not_applicable (pool cases) |
| `20261211-223209-crown-mem-r13-final-c-dflash-pool16384` | succeeded | pass | 25 pass, 1 not_applicable (c23) |
`20261211-231435-crown-mem-r13-final-prefix-bench` (succeeded, pass) is in CR08_PREFIX_REUSE.md.
## Job verdict ledger (every r12 and r13 job)
| Job | gpuq state | Verdict |
|---|---|---|
| `20261211-204204-crown-mem-r12-cap-m8m-dflash` | succeeded | pass |
| `20261211-210052-crown-mem-r12-cap-m8m-native` | succeeded | pass |
| `20261211-221101-crown-mem-r12-cap-mix-8x1m-8x256k-dflash` | succeeded | pass |
| `20261211-223209-crown-mem-r13-final-c-{native,dflash}-pool{0,16384}` | succeeded (4 jobs) | pass (4 jobs) |
| `20261211-231435-crown-mem-r13-final-prefix-bench` | succeeded | pass |
## Limits
- Ceilings are fixed at start. A live ceiling raise is not built, and neither is a live resident/tiered transition.
- The pool budget is physical host memory: a configuration whose committed tokens exceed it waits (BWAIT) instead of failing. Host VMM granularity on this driver is 2 MiB, and the per-slot base chunk is never trimmed (fragmentation 146-1,142 MiB in the runs above).
- 32x256K DFlash2 stays infeasible at 10,240 experts, with or without the pool. Fitting it needs fewer sessions or a smaller late/first term.
- The serve layer's best-fit slot choice puts a short prompt in the smallest empty slot. When short prompts arrive while a long prompt is still being tokenized, a short one can take an empty long slot (r11 m8m runs). The harness orders the burst, but a real client mix can hit the same case.
- MTP ring states (`kv_mode 2`) keep legacy pinning; only streamed QSA states (`kv_mode 1`) use the pool.
