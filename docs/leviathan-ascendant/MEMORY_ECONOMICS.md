# Phase II: measured memory economics
All numbers are the engine's own start-up accounting or telemetry from the runs named; nothing here is a projection except where marked. Engines: `crown-rc2` (FP32 indexer) and `basalt-phx-fp8b` (`--indexer-fp8`, decode budget 4,096), same pack and flags otherwise.
## Default profile (6 x 149,504; jobs `lv-probe-d-fp32`, `lv-probe-d-fp8`, boot and accounting, no requests)
| item | FP32 | FP8 (F8-D) | change |
|---|---:|---:|---:|
| elastic KV the six sessions can take (897,024 cells) | 5.75 GiB | 4.97 GiB | **-0.78 GiB** (6,882 → 5,950 B per cell, -13.5 %) |
| expert-cache slots displaced when all six sessions are full | 3,492 | 3,015 | **-477 slots** (4.7 % of the 10,240) |
| pinned host copy of those experts | 7.99 GiB | 7.20 GiB | -0.79 GiB |
| per-slot session state at 149,504 tokens | 101.8 MB | 97.6 MB | -4.2 MB |
| verify window device buffers (width 48) | 288.9 MiB | 313.4 MiB | **+24.5 MiB** (the doubled selection) |
| KV ledger workspace | 4,869 MiB | 4,891 MiB | **+22 MiB** |
| VRAM free with everything loaded (empty sessions) | 10,062 MiB | 10,040 MiB | -22 MiB |
At empty contexts nothing is recovered: the free memory after load is the same to within 22 MiB. The saving appears as the sessions fill: at full occupancy of the default profile the KV claims 0.78 GiB less of the expert cache's tail, i.e. 477 more experts stay in VRAM, net of the doubled-selection workspace (about 47 MiB). The gross theoretical figure for 897,024 tokens was 0.80 GiB; the measured gross is 0.78 GiB.
## Profile H (16 x 262,144, `--kv-resident` 20,480 for FP32 and the required 40,960 for FP8; job `lv-cap-h-fp8` against the FP32 H capacity run `phx-h-cap`, both at `--prefill 8192`)
| item | FP32 H | F8-H | change |
|---|---:|---:|---:|
| per-slot state at 262,144 tokens | 0.49 GiB | 0.36 GiB | -0.13 GiB |
| 16 slots in all | 7.80 GiB | 5.82 GiB | -1.98 GiB |
| KV-ledger workspace (includes the slots' indexer pools) | 11,485 MiB | 7,739 MiB | **-3,746 MiB** (theoretical gross 3.75 GiB = 3,840 MiB) |
| hot KV (cells per QSA layer in VRAM, the NVFP4 floor) | 20,480 = 1,800 MiB | 40,960 = 3,600 MiB | **+1,800 MiB** |
| verify window device buffers (width 128) | 649.0 MiB | 714.5 MiB | +65.5 MiB |
| expert cache sizing ("auto: free GiB, 128 MiB reserved") | 19.17 GiB free | 21.14 GiB free | +1.97 GiB |
| **VRAM free with everything loaded** | **1,644 MiB** | **3,590 MiB** | **+1,946 MiB net** |
| peak VRAM during the full run | 31,400 MiB | 31,058 MiB | -342 MiB |
So the gross indexer saving (3.7 GiB) is cut roughly in half by the doubled streamed-KV floor (+1.76 GiB) and the wider verify window: the net recovered is **1.9 GiB**, about 51 % of the gross. 10,240 experts stayed resident in both (`min_expert_slots` 10,240 over the whole run).
## Not measured
Resident (physical) memory per phase beyond start-up and the run's peak: the per-phase table the directive lists (empty admitted, partial, full, active prefill, concurrent prefill and decode, speculative verification, prefix restoration, cancellation) was not captured as separate series; the engine's ledger lines (`results/foxfire/`, `docs/leviathan-ascendant/PROFILE_H_RECOVERY.md`) give committed tokens, host pinned memory and workspace through the fill and the decode. CUDA graph memory and prefix-cache state are inside the workspace figures and not separated. Host pinned memory is reported for the capacity runs (`CAPACITY_FRONTIER.md`).
