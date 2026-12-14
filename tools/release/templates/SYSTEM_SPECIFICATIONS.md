# System specifications (benchmark host, 2026-12-14)

Read live on the benchmark host while the previous default (F8-D) was running, before the profile was switched. Sanitised: no addresses, credentials or unrelated private paths. The raw capture, which does contain host-local details, is kept apart in `results/release/local/` and is not part of the public summary. Machine-readable copy: `results/release/system.json`.

## Hardware

| Item | Value |
|---|---|
| CPU | AMD Ryzen 9 3900X, 12 cores / 24 threads, 1 socket, 1 NUMA node, 64 MiB L3 |
| CPU frequency | driver `amd-pstate-epp`, governor `powersave`; cpufreq reports 644.6 to 5,350.1 MHz; observed idle core clock 4,350 MHz |
| CPU overclock | not determined. No overclock setting was read or changed. |
| Board / BIOS | ASUS ROG Crosshair VIII Dark Hero Rev X.0x, AMI BIOS 5002 (2025-01-13) |
| Memory | 128 GB DDR4, 4 × 32 GiB Corsair CMK128GX4M4E3200C16 (rated 3200 MT/s CL16), configured 3,533 MT/s at 1.2 V, no ECC, dual channel with two modules per channel. The configured speed is above the kit's rating, so the memory is tuned in BIOS. |
| GPU | NVIDIA GeForce RTX 5090, 32,607 MiB, compute capability 12.0, VBIOS 98.02.2E.40.AF; board vendor not read |
| GPU power and clocks | power limit 575 W (default 575, range 400 to 575); maximum clocks 3,090 MHz graphics and 14,001 MHz memory; no application clocks set; persistence mode off. Observed under load: SM about 2,750 to 2,860 MHz, memory 13,801 MHz. Stock. |
| PCIe | Gen4 x16 negotiated under load (observed during a 112K-token prefill); Gen1 x16 at idle. Platform maximum Gen4. |
| Resizable BAR | BAR1 aperture 256 MiB; Resizable BAR is not active by that indicator |
| GPU NUMA | single node (node 0, CPUs 0 to 23) |
| GPU role | also drives the desktop display; desktop processes hold roughly 0.6 GiB of VRAM |
| Storage | 2 × WD_BLACK SN7100 4 TB NVMe. Root is btrfs (zstd:3, noatime, discard=async) on the first drive, 2 TB, 201 GB free. The model pack lives on that filesystem. No md RAID; two 32 GiB swap partitions. |

## Software

| Item | Value |
|---|---|
| OS | NixOS 27.05.20261201.c555305 (Axolotl); generation 493 at inventory (F8-D), 494 is the release generation |
| Kernel | Linux 7.3.7 PREEMPT_DYNAMIC |
| NVIDIA driver / CUDA | 620.85.02 / CUDA 13.5 |
| Engine build toolchain | nvcc 13.5.37, cuda 13.5 cudart/nvrtc, cublas 13.10, gcc 16.2.0 |
| Engine | `basalt-phx-fp8h` = Basalt 0.7.2 sources at upstream revision `c696074aa19b348df8efcdf2ce5da31f3a61293e` + the FOXFIRE patch set (crownRc2 list, `patches/phoenix/fp8-budget`, `patches/phoenix/h-own`), flake commit `a6eb1f8` on branch `phoenix2` |
| Engine SHA-256 | `14b9ff527b01aedc89ba93de775f85a227b3022d721e174355aa97bbd159f32b` |
| Pack SHA-256 | `713ac2fbcf8e6a97d252fa55feba7a2c21fd347e4c315ddcbc547cddcd8f646c` (R0M-KV) |
| Drafter | DFlash2, window 8; draft head over 40,282 listed tokens and 1,024 context rows (engine line) |
| Serve interpreter | python 3.14.10 (rooted) |
| FOXFIRE repository | main at `28b6c7e9` when the benchmark began |
| OmniRoute | v16.3.1, local, one provider connection shared by both model aliases |

## State of the system before benchmarking

| Item | Value |
|---|---|
| Uptime | 3 days 8 hours |
| Memory | 128,704 MiB total, 101,611 MiB available; swap 65,535 MiB, 3,879 MiB in use |
| Virtual machines | one Windows guest (qemu, 6 vCPUs, 8 GiB, about 8.3 GiB resident, running since 2026-12-10). **Left running and untouched.** |
| Containers | 4 Docker containers (three MCP helper servers, an egress proxy and dnsmasq); k3s inactive |
| Other GPU consumers | the desktop session only; the FOXFIRE engine was stopped by `gpuq` for each benchmark job |
| GPU before engine load | 937 MiB used, 35.6 °C, 35 W, P8 |
| Clocks and power limit | stock; nothing was changed |
| Ambient temperature | not measured |
| Variance sources | the Windows guest, the desktop and the containers ran throughout; their load was not isolated. Analysis scripts ran on the host for a few minutes during the earlier ring-depth corpus runs (recorded in `docs/leviathan-ascendant/PROFILE_H_RECOVERY.md`); none ran during the release benchmark jobs. |

The benchmark was run on the machine as it operates. The Windows guest's 8 GiB reservation and the containers reduce the free host RAM, which matters for the experimental 12 × 1M profile (see `docs/release/LIMITATIONS.md`).
