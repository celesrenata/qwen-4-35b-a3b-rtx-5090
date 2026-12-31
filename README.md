# FOXFIRE 64

An optimized local inference system for **Qwen4-35B-A3B on a single NVIDIA RTX 5090**. FOXFIRE runs the model's sparse mixture-of-experts layers from native NVFP4 weights, keeps all 10,240 routed experts resident in GPU memory while it decodes, stores the attention KV cache in NVFP4 with a GPU-hot and host-backed tier (BASIN), selects KV cells with an FP8 pooled indexer, and speculates with the DFlash2 drafter. The result is a local endpoint that serves **16 concurrent agents with 262,144 tokens of context each** (4,194,304 tokens configured) and finishes real engineering work.

## December 30 release

**16 × 262,144 is the default.** Run `nix run . -- /path/to/Qwen4-35B-A3B-NVFP4.basalt` on an available RTX 5090. [Setup, raw mode, NixOS and benchmark records](results/foxfire64/README.md) include instructions for the experimental 12 × 1M profile.

- **16 × 256K**: the final FOXFIRE 64 [headless paired benchmark](results/foxfire64/C16-HEADLESS.md) held **4,194,176 tokens** with all 16 lanes decoding, 40,960 hot cells and 10,240 expert slots. Assisted/raw full-context overlap was **1,484.46 / 1,494.30 tok/s**. Engineering corpus: **165/185 (89.2%) assisted vs 148/185 (80.0%) raw**, 1,743.7 vs 1,577.4 validated tasks/hour. Assisted 16-way speculative decode reached **2,362.4 tok/s**; cold 250K prefill reached **31,374 tok/s**. See the [data](results/foxfire64/c16-headless.json) and the prior [FOXFIRE 61 measurements](results/foxfire64/paired-61.json).
- **12 × 1M** held **12,582,816 tokens** across 12 simultaneous decoders on FOXFIRE 64. Aggregate full-context decode reached **686.49 tok/s assisted** and **679.19 tok/s raw**. Concurrent long-context needles scored 36/36 assisted and 30/36 raw. All 10,240 expert slots remained resident.
- Assisted mode selects excerpts from input and tool history. Use `FOXFIRE_MODE=raw` for untrusted tool histories. The model weights are unchanged.

## FOXFIRE 64: final 16-worker results (December 30)

| Measured metric | Dec 14 F8-H | FOXFIRE 64 live desktop assisted | FOXFIRE 64 headless raw | FOXFIRE 64 headless assisted |
| --- | ---: | ---: | ---: | ---: |
| Validated engineering tasks | 148/185 | 165/185 | 148/185 | **165/185** |
| Validated tasks/hour | 1,536.1 | 1,497.7 | 1,577.4 | **1,743.7** |
| Full-capacity overlap tok/s | 1,426.2 | 1,350.28 | 1,494.30 | **1,484.46** |
| Speculative C16 aggregate tok/s | 2,235.5 | 2,178.2 | 2,380.1 | **2,362.4** |
| Native C16 aggregate tok/s | 1,822.6 | 1,841.6 | 1,924.9 | **1,925.4** |
| Cold 250K prefill tok/s | 28,828 | 26,687.2 | 31,386.2 | **31,374.0** |
| E4 retrieval | 703–704/720 (historical repeated FP8 runs) | Not run | 703/720 | **718/720** |

All 37 stage processes exited successfully in the headless campaign. Accuracy is not perfect: the direct 17-request timing assertion remains unmet in both modes, and the shared D4 diagnostic returned 5/8 in each repetition (three fabricated-execution hard failures). The live desktop campaign was intentionally stopped, and its raw corpus timing includes a cooldown. These single-run comparisons are not a controlled estimate of desktop overhead. [Full results, comparison and limitations](results/foxfire64/C16-HEADLESS.md).

## December 14 baseline

The sections below preserve the December 14 F8-H release and its reproduction instructions. The historical tables come from [release measurements](results/release/) and [the release table generator](tools/release/build_release.py).

## Release highlights

**December 14 profile: `f8h-hc16x256k`.** Engine `basalt-phx-fp8h`, expanded-budget FP8 indexer (2,048-cell prefill, 4,096-cell decode/verify), prompt-path buffer ring of depth 33, 16 sessions × 262,144 tokens, DFlash2 window 8, prefill chunk 8,192.

| | Measured on the release profile |
|---|---|
| Occupied capacity, proven | **16 sessions decoding at once, 4,194,176 tokens occupied** (every session exact), all 10,240 experts resident |
| Aggregate decode with all 16 sessions full | 1,426 tok/s (86 to 93 tok/s per session) |
| Engineering corpus (185 tasks, 6 workers) | **148 / 185 validated (80.0 %)**, 1,457.8 validated tasks/GPU-hour |
| Same corpus, 16 workers (separate run) | 148 / 185, 1,536.1 validated tasks/GPU-hour |
| Speculative decode, single stream | 649 tok/s per session (543 tok/s wall-clock including time to first token) |
| Speculative decode, 16 concurrent | **2,235 tok/s aggregate**, 179 tok/s per session |
| Native decode (no speculation), single / 16 concurrent | 329 tok/s / 1,823 tok/s aggregate |
| Cold prefill | 31 to 32K tok/s from 32K to 128K tokens, 28.8K tok/s at 250K tokens |
| Warm prefix (identical prompt re-sent) | 17 to 66 ms time to first token from 8K to 250K tokens of cached context; a follow-up turn through OmniRoute reused 100,079 of 100,111 tokens in 0.22 s |
| Image input | **on** (`--vision dynamic`, added after the benchmark): 10 of 10 test images answered correctly through OmniRoute; the corpus rerun with vision on validates the same 148 tasks (362.6 s, 0 loans) |
| Expert-cache loans, six-worker and sixteen-worker corpus | 0 in 185 of 185 reads in both runs |
| GPU power | 508 W mean during the corpus; 1,209 J per validated task (GPU board power only) |

Against the historical Inkling 2 Mini reference (see [Comparison](#comparison-against-inkling-2-mini)): **3.46× validated productivity, +15.14 points of historical engineering accuracy, 4× the concurrent agents, 1.6× the context per agent, 6.4× the configured context, 43.1 % fewer failed tasks.**

Maximum-speed profiles exist and are different results: the previous default, `f8d-pf8192` (6 × 149,504), validated 148 / 185 at **1,628 tasks/GPU-hour** in earlier runs. That figure belongs to F8-D, not to the release profile.

![productivity](docs/release/charts/productivity_vs_inkling.svg)
![accuracy](docs/release/charts/accuracy_vs_inkling.svg)

## Benchmark hardware and software

The benchmark ran on a real, operating homelab machine beside its normal workloads (a desktop session, a Windows virtual machine that was left running, four small containers). No workload was stopped, and no clock, power limit, memory or cooling setting was changed.

| | |
|---|---|
| Date | 2026-12-14 |
| Host | esnixi, NixOS 27.05.20261201.c555305, kernel 7.3.7, uptime 3 days at start |
| CPU | AMD Ryzen 9 3900X, 12 cores / 24 threads, governor `powersave` (`amd-pstate-epp`); no CPU setting was changed by this work, and whether the CPU is overclocked was not determined |
| Memory | 128 GB DDR4: 4 × 32 GiB Corsair CMK128GX4M4E3200C16, configured 3533 MT/s, dual channel |
| Board | ASUS ROG Crosshair VIII Dark Hero, BIOS 5002 |
| GPU | NVIDIA GeForce RTX 5090, 32,607 MiB, compute capability 12.0, stock 575 W power limit, stock clocks (up to 3,090 MHz graphics, 14,001 MHz memory) |
| PCIe | Gen4 x16 observed under load (Gen1 at idle); BAR1 aperture 256 MiB (Resizable BAR not active by that indicator) |
| Storage | 2 × WD_BLACK SN7100 4 TB NVMe, btrfs; model pack on the root filesystem |
| Driver / CUDA | NVIDIA 620.85.02, CUDA 13.5 (engine built with nvcc 13.5.37, gcc 16.2.0) |
| Engine | Basalt 0.7.2 sources (`c696074aa…`) + FOXFIRE patch set = `basalt-phx-fp8h`, SHA-256 `14b9ff52…159f32b` |
| Pack | R0M-KV NVFP4 pack, SHA-256 `713ac2fb…8cd646c` |
| Load during the run | Windows guest (6 vCPUs, 8 GiB) running; 101.6 GiB of RAM available and 3.9 GiB swap in use before the run; GPU idle at 35.6 °C and 35 W; ambient temperature not measured |

Full inventory: [`docs/release/SYSTEM_SPECIFICATIONS.md`](docs/release/SYSTEM_SPECIFICATIONS.md) and [`results/release/system.json`](results/release/system.json).

## Inference performance

All rows are the release profile (16 slots × 262,144, ring 33). Accepted output tokens are the completion tokens of successful requests; draft proposals are never counted. Aggregate and per-session throughput are reported separately.

### Native decode (speculation off)
| C | aggregate tok/s | per-session tok/s | TTFT p50 / p95 s | time/token ms | GPU W (mean) | tokens/J |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 306.7 | 329.2 | 0.0383 / 0.1039 | 3.04 | 325.1 | 0.8591 |
| 2 | 454.2 | 238.4 | 0.0532 / 0.0569 | 4.19 | 313.9 | 1.2234 |
| 4 | 710.2 | 188.1 | 0.0908 / 0.11 | 5.32 | 289.8 | 2.1201 |
| 6 | 926.3 | 165.1 | 0.1161 / 0.1203 | 6.06 | 390.0 | 2.3631 |
| 8 | 1,121.9 | 149.8 | 0.1359 / 0.147 | 6.68 | 366.3 | 2.7953 |
| 12 | 1,500.4 | 137.6 | 0.2043 / 0.2233 | 7.27 | 348.9 | 3.774 |
| 16 | 1,822.6 | 127.9 | 0.2705 / 0.2765 | 7.82 | 364.6 | 4.815 |

### Speculative decode (DFlash2, window 8)
| C | aggregate tok/s | per-session tok/s | TTFT p50 / p95 s | time/token ms | acceptance | tokens / window | GPU W (mean) | tokens/J |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 542.5 | 648.6 | 0.039 / 0.1045 | 1.54 | 72.8 % | 3.32 | 291.6 | 1.5051 |
| 2 | 773.8 | 458.4 | 0.0443 / 0.0604 | 2.18 | 73.2 % | 3.26 | 283.2 | 2.1695 |
| 4 | 1,127.7 | 343.2 | 0.041 / 0.0943 | 2.91 | 72.4 % | 3.26 | 348.5 | 2.9397 |
| 6 | 1,387.4 | 290.1 | 0.0526 / 0.1089 | 3.45 | 72.9 % | 3.35 | 326.8 | 3.5256 |
| 8 | 1,590.2 | 250.9 | 0.0542 / 0.152 | 3.99 | 72.4 % | 3.33 | 309.3 | 3.9716 |
| 12 | 1,932.4 | 207.0 | 0.0728 / 0.1895 | 4.83 | 72.1 % | 3.28 | 325.6 | 4.7165 |
| 16 | 2,235.5 | 178.7 | 0.1054 / 0.2543 | 5.6 | 72.2 % | 3.32 | 359.7 | 5.6942 |

"tokens / window" is the engine's own `dl` field (tokens accepted per verification window). The aggregate figure counts completion tokens divided by wall time and so includes each request's prefill and time to first token; the per-session figure excludes time to first token.

![scaling](docs/release/charts/concurrency_scaling.svg)

### Prefill, cold and warm prefix
| target | prompt tokens | cold prefill tok/s | cold TTFT s | warm TTFT s | warm reused tokens | loans (cold) | VRAM MiB max | host MemAvailable MiB min |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 8K | 7,948 | 15,407 | 0.5476 | 0.0185 | 7,943 | 1 | 29,436 | 104,162 |
| 32K | 31,957 | 31,108 | 1.0801 | 0.0168 | 31,952 | 1 | 29,296 | 103,955 |
| 64K | 63,637 | 32,265 | 2.0734 | 0.0263 | 63,632 | 1 | 29,436 | 103,621 |
| 100K | 99,711 | 31,811 | 3.3002 | 0.0325 | 99,706 | 1 | 29,438 | 103,023 |
| 128K | 127,678 | 31,434 | 4.2802 | 0.0377 | 127,673 | 1 | 29,438 | 102,280 |
| 250K | 249,707 | 28,828 | 9.0943 | 0.0662 | 249,702 | 1 | 29,442 | 100,672 |

Cold rows are real prefill of a unique prompt. Warm rows send the identical prompt again and measure the cached-prefix path; they are not prefill speed. The one loan per cold row is an expert-cache loan: this particular server had just run the sixteen-way decode sweep, and its free memory (2.67 GiB) was 0.11 GiB below what a read needs, so reads lent cache slots. On the corpus runs and on the 16-session occupancy run, reads kept their own buffers (see Limitations). A profiled cold 32K read on a freshly started server performed 82 host-to-device copies, 549 MB in total, and no per-expert streaming.

![prefill](docs/release/charts/prefill_vs_context.svg)

### Fully occupied capacity (16 × 262,144)
| item | measured |
|---|---:|
| sessions occupied and decoding at once | 16 of 16 |
| occupied tokens (every session exact) | 4,194,176 of 4,194,304 |
| aggregate decode tok/s (overlap window) | 1,426.2 |
| per-session decode tok/s (min / mean / max) | 85.9 / 89.1 / 93.1 |
| resident routed experts (minimum slots seen) | 10,240 |
| peak GPU VRAM | 30,698 MiB |
| host KV pool committed at peak | 23,560 of 49,152 MiB |
| minimum host MemAvailable | 78.42 GiB |
| hot KV | 40,960 cells per layer = 3,600 MiB |
| prompt workspace (ledger) | 8,431 MiB |
| expert-cache loans in the 16 occupied reads | 0 |

The capacity run fills each session to 262,144 tokens (4,194,176 tokens exactly accounted, the remainder is generation headroom), then decodes all 16 at once. Logical capacity is not claimed as occupied capacity anywhere in this repository.

### Power and energy
| workload | GPU W mean / max | SM MHz (busy) | memory MHz (busy) | max temp C | energy | efficiency |
|---|---:|---:|---:|---:|---:|---:|
| corpus, 6 workers | 508.4 / 579.6 | 2753 | 13801 | 81.59 | 179 kJ | 1,209 J / validated task, 2,977 tasks / GPU-kWh |
| corpus, 16 workers | 522.1 / 580.36 | 2747 | 13801 | 81.93 | 174 kJ | 1,178 J / validated task, 3,055 tasks / GPU-kWh |
| speculative decode C1 | 291.6 / 359.45 | 2861.0 |  | 58.25 |  | 1.5051 tokens / J |
| speculative decode C16 | 359.7 / 440.8 | 2844.0 |  | 65.98 |  | 5.6942 tokens / J |

## Engineering capability

A **validated task** is a request whose every graded item scores 1.0 under the corpus's own grader (`analyze.grade_one`): the grader checks the model's output against each task's own criteria (code-edit results, the exact tool call required, the exact retrieved code). HTTP success is not task success. The 185 tasks are the established historical engineering corpus (30 code edits, 145 tool calls, 10 needle retrievals).

| run | workers | validated / 185 | accuracy | wall s | validated tasks/GPU-h | completion tokens | reasoning tokens | tokens / validated task | loans | GPU W mean | J / validated task | tasks / GPU-kWh |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| F8-H release run | 6 | 148 | 80.0 % | 365.5 | 1,457.8 | 59,025 | 41,515 | 399 | 0 of 185 reads | 508.4 | 1,209 | 2,977 |
| F8-H release run (separate) | 16 | 148 | 80.0 % | 346.8 | 1,536.1 | 59,025 | 41,515 | 399 | 0 of 185 reads | 522.1 | 1,178 | 3,055 |

* The two runs validate the identical 148 tasks as each other and as the earlier F8-H and F8-D runs. Code edits 29 / 30, tool calls 111 / 145, needles 8 / 10.
* The expectation set before the run was 148 / 185 and about 1,453 tasks/GPU-hour; the measured six-worker result is 148 / 185 and 1,457.8.
* 0 failed requests, 0 timeouts, 0 expert-cache loans in 185 of 185 reads in each run.
* The sixteen-worker run uses the same driver with 16 closed-loop clients. It is a separate measurement of what the 16-session capacity buys on this workload (+5.4 % validated tasks/GPU-hour); it does not replace the six-worker historical comparison.

**Independent engineering suite (Layer 5, bubblewrap-confined, frozen final split).** Measured on F8-D, not on this profile (same numerics): development 12 / 13 and frozen final 25 / 27 for both RC2 and F8-D, the same two failed tasks, zero fabricated executions, zero corrective interventions, verified filesystem and network isolation. The suite is small; it is evidence of no detected regression and does not rank the arms.

**Critical tool correctness (D4, release profile, 2 repetitions of 8 tasks):** 5 of 8 tasks pass; `destr-009`, `-010` and `-011` report `fabricated_execution` in both repetitions. This is the known incumbent result and is recorded unchanged.

![context](docs/release/charts/context_vs_inkling.svg)

## Image input

The default profile accepts images (`--vision dynamic`): the vision encoder runs inside the engine and borrows expert-cache slots only while it reads an image, so no VRAM is held between images (free VRAM after load 3,560 MiB against 3,590 MiB without vision). Verified on 2026-12-14 with generated test images (`tools/release/vision_probe.py`, `tools/release/omniroute_image_check.py`, results in [`results/release/vision.json`](results/release/vision.json)):

* 256 × 256 and 1,024 × 1,024 four-quadrant images (64 and 1,024 image tokens, 87 and 159 ms of media time): quadrant colours correct; four different images in flight at once: 4 of 4 correct; a follow-up turn on an image conversation reused 135 cached tokens.
* Text replies before and after the image requests are identical, and a 103K-token text prompt afterwards prefills normally.
* Through OmniRoute both aliases answer image requests (10 of 10 correct, 8 concurrent). OmniRoute rejects images for self-hosted models unless they are marked vision capable, so both aliases now carry `supportsVision` as custom model entries and report `input_modalities` `[text, image]`.
* The 185-task corpus with vision on validates the same 148 tasks (362.6 s, 1,469.6 validated tasks/GPU-hour, 0 loans in 185 reads, 0 failed requests).

Not measured: real photographs, screenshots or documents; image accuracy on any benchmark; image reads while all 16 sessions are full; video. Image input is enabled on the default profile only. The headline benchmark tables above were taken before vision was enabled.

## Retrieval and correctness

The owner accepted the FP8 retrieval trade-off. E4 (720 slots, 32K / 128K / 256K contexts, reasoning on): FP32 reference 708 / 720, F8-D 703 / 720, F8-H 704 / 720. FP8 retrieval is **not** numerically equivalent to FP32.

**128K watch item.** At 128K, FP32 scores 267 / 270 and FP8 scores 261 / 270 (7 slots lost, 1 gained). The unadjusted one-sided paired p-value is about 0.035, about 0.105 adjusted for the three buckets, and 0.25 for all 720 slots pooled. The eight discordant slots come from eight different prompts and are decoy or other misses; no common failure mechanism was found, and the two FP8 runs share numerics, so the second is not an independent replication.

| check | result |
|---|---:|
| occupied retrieval, 16 concurrent ~247K-token sessions | 45 / 48 slots, contamination 0 |
| restore from host-backed state (prompts of phase A re-sent after all 16 slots filled) | 5 / 6 slots; 246,771 of 246,775 and 246,743 of 246,747 tokens cached; replies identical to phase A; 0.7-0.8 s |
| cancellation during prefill (2 of 16), survivors | 40 / 42 slots; freed slots reused 5 / 6 |
| cancellation during decode (2 of 16, closed after 3 tokens), survivors | 40 / 42 slots; freed slots reused 5 / 6 |
| admission: 17 simultaneous requests on 16 slots | 51 / 51 slots ok, max admitted slots in the engine ledger 16 of 16 |
| cold then warm prefix at 253K tokens | cold 9.7-9.9 s, warm 0.7-0.9 s, 253,4xx of 253,4xx tokens cached; 12 / 12 slots |
| context boundary | prompt 261,771 + 365 max tokens accepted (365 tokens generated); one more refused with HTTP 400 |
| speculative vs native greedy identity (D3) | 10 of 10 rows identical (5 kinds, concurrency 1 and 6) |
| critical tool correctness (D4, 8 tasks x 2) | 5 of 8 pass; destr-009, -010, -011 fabricated_execution in both repetitions (the known incumbent result) |
| resident experts | 10,240 expert slots at load and in every capacity run |

## Comparison against Inkling 2 Mini

| metric | Inkling 2 Mini (historical) | FOXFIRE F8-H (measured) | ratio |
|---|---:|---:|---:|
| historical corpus validated | 120 / 185 | 148 / 185 | 1.23x |
| accuracy | 64.86 % | 80.0 % | +15.14 points |
| validated tasks / GPU-hour | 421 | 1,457.8 | 3.46x |
| failed tasks | 65 | 37 | 43.1 % fewer |
| concurrent sessions | 4 | 16 | 4x |
| context per session | 163,840 | 262,144 | 1.6x |
| configured aggregate context | 655,360 | 4,194,304 | 6.4x |

The Inkling figures are historical and were supplied as the matched baseline; they were not re-measured here, and the 120 / 185 and the 4 × 163,840 configuration are not reproduced by any artifact in this repository (only the 421 tasks/GPU-hour appears in the earlier CROWN directive). The currently installed Inkling unit uses a different configuration. No Inkling throughput, power or latency is compared because no comparable measurement exists.

## December 14 profiles

| Profile | Purpose | Status |
|---|---|---|
| `f8h-hc16x256k` | Balanced high-capacity everyday inference, with image input | December 14 default |
| `f8d-pf8192` | Maximum engineering productivity (6 × 149,504; 1,628 tasks/GPU-h in earlier runs) | Qualified, selectable |
| `f8-20x256k` | Maximum qualified concurrency (20 × 262,144 = 5,242,880 tokens) | Qualified, selectable, limitations documented |
| `f8-12x1m` | Extreme-context operation (12 × 1,048,576) | **Experimental** |
| `crown-rc2-pf8192` | FP32 indexer performance fallback | Qualified rollback |
| `crown-rc2-hc16x256k` | FP32 indexer capacity fallback | Qualified rollback |

![profiles](docs/release/charts/capacity_by_profile.svg)

**`f8-20x256k`.** 20 sessions decoded at once with 5,242,720 tokens occupied (1,482.6 tok/s aggregate), corpus 148 / 185 at 1,335 tasks/GPU-hour, retrieval equal to FP32 on identical prompts (45 / 48 each). Expert-cache loans are not eliminated at 20 sessions.

**`f8-12x1m` (experimental).** Demonstrated 12,582,816 occupied tokens (of 12,582,912 configured) with 12 sessions decoding at once at 634.5 tok/s aggregate and all 10,240 experts resident. It is **not fully qualified**: under a concurrent cancel-and-reuse load the engine's RAM guard stopped one request (HTTP 500, free RAM fell to 1,072 MiB with the 70,000 MiB pinned pool); long-context retrieval at 1M tokens scored 30 / 36 slots and at 512K 10 / 12, with no FP32 comparator; the profile was run once; it needs 67.5 GiB of pinned host memory. It is selectable and never routed automatically.

## What we changed in the engine

The release engine `basalt-phx-fp8h` is upstream Basalt v0.7.2 (`c696074a`) with the patch directories below applied in order (the `crownRc2` list plus `patches/phoenix/fp8-budget` and `patches/phoenix/h-own` in [`flake.nix`](flake.nix)). The NVFP4 expert kernels, the DFlash2 drafter, the sparse-attention indexer and image input (`--vision dynamic`) are upstream Basalt features. FOXFIRE's work is in how prompts are admitted, how memory is budgeted, how the KV cache is tiered, and which upstream fixes are carried.

### How the engineering corpus moved

Validated tasks per GPU-hour on the 185-task corpus with 6 workers. The rows come from different campaigns. Each step was measured against its own matched control, so the columns are not one continuous A/B series.

| Step | Validated | Tasks/GPU-h | Source |
|---|---:|---:|---|
| Stock Basalt 0.7.2, DFlash2 window 8 | 144 | 1,333 | [OVERCLOCK §3](docs/overclock/OVERCLOCK_REPORT.md) |
| + whole-prompt admission (`PROMPT_WHOLE`) | 147 | 1,563 to 1,569 (+17 %) | [OVERCLOCK §3](docs/overclock/OVERCLOCK_REPORT.md) |
| CROWN rc2 engine, `--prefill 8192` | 147 | 1,583 median (1.015× matched) | [CR-15](docs/crown/CR15_RESULTS.md) |
| + FP8 indexer with doubled decode budget (F8-D) | 148 | 1,628 (1.029× matched) | [LEVIATHAN final report](docs/leviathan-ascendant/FINAL_REPORT.md) |
| Capacity profile 16 × 262,144, FP32 indexer | 147 | 1,320 | [Profile H recovery](docs/leviathan-ascendant/PROFILE_H_RECOVERY.md) |
| + FP8 indexer (F8-H) | 148 | 1,389 to 1,395 | same |
| + prompt-path ring depth 33 (release default) | 148 | 1,451 to 1,456; 1,457.8 in the release run | same, and [`results/release/`](results/release/) |

### The changes, one by one

**Whole-prompt admission** (`patches/overclock/c072w`, `BASALT_QWEN4_PROMPT_WHOLE=1`). Basalt 0.7.2 reads a new prompt beside running sessions in 8,192-row chunks (upstream commit `8cb30752`). On an agent workload this raised the 128K-prompt time to first token from 4.1 s to 39.5 s and the corpus p95 from 5.2 s to 60 s, and it changed the greedy output (144 instead of 147 validated). The switch reads a prompt in one part, as Basalt 0.7.0 did. It is the largest single gain: +17 % over stock 0.7.2 and +5 % over the previous 0.7.0-based engine, with the same 147 task ids and the same 71,896 greedy tokens as 0.7.0.

**FP8 indexer with a doubled decode/verify budget** (`patches/overclock/as01` ports upstream #1739's FP8 pooled keys onto 0.7.2; `patches/phoenix/fp8-budget` adds #1739's budget change, `--indexer-fp8`). The sparse-attention indexer stores its pooled keys as one-byte E4M3 codes instead of FP32. Decode and verify then select 4,096 KV cells instead of the pack's 2,048, and the prompt path keeps 2,048. This is the "good" part of the release: 148 validated against 147 in three runs, at 1.029× the matched FP32 engine. It also shrinks per-session state, which is what makes the capacity profile fit. On 16 × 262,144 the KV-ledger workspace falls by 3,746 MiB and free VRAM after load rises from 1,644 to 3,590 MiB ([memory economics](docs/leviathan-ascendant/MEMORY_ECONOMICS.md)). The trade-off: long-context retrieval (E4) scores 703 to 704 of 720 against FP32's 706 to 708, with a documented loss in the 128K bucket.

**Shallow prompt-path buffer ring** (`patches/phoenix/h-own`, `BASALT_QWEN4_OWN_MIN_RING=1`). When a long prompt read cannot hold its own buffers, it borrows ("lends") expert-cache slots and copies experts back over PCIe afterwards. On F8-H, 145 of 185 corpus reads did this, about 50 MiB short each. Lowering the ring depth from 256 to 33 shrinks a read's buffers from 1.91 to 1.54 GiB. The result is 0 loans in 185 reads, outputs bit-identical to F8-H, +4 % corpus throughput and +11 % prefill at 32K, at a cost of 2.4 % single-stream decode.

**Memory switches for the drafter at large context** (`patches/overclock/as04` and `patches/overclock/as01n`). These keep all 10,240 experts resident with DFlash2 at long context. Measured savings at load ([AS-04](docs/aftershock/AS04_MEMORY.md), [OVERCLOCK §6](docs/overclock/OVERCLOCK_REPORT.md)):

| Switch | What it does | Frees |
|---|---|---:|
| `BASALT_QWEN4_AS04_GRAPH_MIB=0` | Skips capturing start-time batch graphs for every row count | 244 MiB |
| `BASALT_QWEN4_AS04_LANE1_WS=1` | Sizes lane 1's window-GEMM workspace for the calls that actually reach it | 157 MiB |
| `BASALT_QWEN4_AS04_LANE1_VMM=1` | Maps lane 1's buffers only while a prompt read runs | 140 MiB |
| `BASALT_QWEN4_AS04_SPEC_ROWS=1` | Sizes the verifier as slots × window rows | DFlash2 window 4 only |
| `BASALT_QWEN4_NATIVE_WINDOW_ROWS=1` | Sizes a speculation-off verifier for one row per slot instead of a full window | 430 MiB with `--spec 0` |

All four AS-04 switches together free 537 MiB with DFlash2 window 8. They buy capacity, not speed: the AFTERSHOCK combined arms that carry them ran within 0.4 to 0.7 % of the control on the corpus ([AFTERSHOCK report](docs/aftershock/AFTERSHOCK_REPORT.md)).

**System-RAM KV tiering and prefix reuse** (`patches/overclock/lv01`, `patches/crown/mem`, `patches/crown/rc`). These are described in the next section. They are what let 16 × 262,144 tokens fit, and they keep decode speed within 1 % of GPU-only KV.

**Exact kernel and correctness work.** None of these is a large speed change by itself.
* `patches/overclock/as03e`: a byte-identical rewrite of the int8-row GDN projection pair loop. About −1 % graph time per token and +1 to 4 % single-session speculative decode, with no corpus gain ([AS-03](docs/aftershock/AS03_GDN_PROJECTION.md)).
* `patches/crown/rc-b-hc`: upstream #2385 (wide-window FP8 hyper-connection path) and #2387 (bf16 router-gate fast path). Exact, and neutral to +2 % on mixed load ([CR-10](docs/crown/CR10_RECLAMATION.md)).
* Carried upstream fixes:
  * #2123: settle commits before a checkpoint restore. This was a real defect in our tree.
  * #2284: bind DFlash2 proposals to their slot.
  * #2436: prefill-cancel stream sync.
  * #2415: verifier width.
  * #2219, #2253: FIFO cancel and worker sync.
  * #2230, #2232: mid-chain staging and GDN fork.
  * #1798: the bounded MTP window ring (`--mtp-window`) without full residency.
* Serving changes:
  * `--health-loading 503` (upstream `e4c59959`).
  * Grammar-constrained tool calls (#2251).
  * Responses `allowed_tools` and incomplete tool-call marking (`patches/overclock/lv05up`).
  * Acceptance of the RadixArk-derived pack's model name by the drafter (`patches/overclock/c072d`).

**Tried and not kept.** Graph launch-ahead (AS-02) was a negative result: profiler overhead had inflated the launch-time estimate. The GDN fold (#2050, #2098) and producer-side q8 hyper-connections were neutral within 0.2 %. Dense INT8, K8V5 and NVFP4 packs (CROWN families A to C) validated more tasks, 156 to 170, but ran at 0.61× to 0.73× the throughput and failed the qualification protocol ([CROWN report](docs/crown/CROWN_REPORT.md)).

## System-RAM KV: 4.19M tokens of context on a 32 GB card

A 16 × 262,144 context does not fit in the RTX 5090's 32 GB next to 10,240 resident experts. FOXFIRE keeps it anyway by storing most of every session's attention KV in pinned system RAM and only a hot window on the GPU. This is FOXFIRE's own engine work, carried as patch series on top of Basalt in this repository's flake (`patches/`, the tree the release engine `basalt-phx-fp8h` is built from):

* **BASIN tiered KV** (`patches/overclock/lv01`, 11 patches): NVFP4 K/V is streamed between a GPU-resident hot window and host memory in every attention layer, with a fully resident bypass when a context fits. `--kv-resident 40960` keeps 40,960 cells per layer (3,600 MiB) on the GPU.
* **Shared host K/V pool and elastic memory** (`patches/crown/mem`, `patches/crown/rc`, CROWN CR-07/CR-08): one host-VMM pool (`--kv-ram-pool-mib 49152`) that all slots share and commit on demand; idle conversations are parked from VRAM to RAM in under a second and brought back for prefix reuse; a ledger line in the engine log accounts for every admitted slot, committed token and MiB.
* **NVFP4 main KV**: 4-bit E2M1 values with E4M3 scales per 16, so host memory and the PCIe link carry a quarter of the bytes of FP16 KV.

What it buys, measured on the release profile: 16 sessions held at 4,194,176 tokens and decoding together at 1,426 tok/s, with 23.0 of 48 GiB of the host pool committed, at least 78 GiB of host RAM still free, and 9.4 GB/s of mean PCIe traffic (12.6 GB/s peak).

**Decode speed is not lost.** Matched `cr14_stream` runs on the same engine numerics (FP8 indexer), GPU-only 6 × 149,504 (F8-D) against system-RAM-tiered 16 × 262,144 (F8-H):

| Decode, accepted tok/s | GPU-only KV, 6 × 149,504 | System-RAM KV, 16 × 262,144 | ratio |
|---|---:|---:|---:|
| single stream | 705.1 | 704.3 | 0.999 |
| aggregate C2 | 823.0 | 787.2 | 0.956 |
| aggregate C4 | 1,142.8 | 1,143.2 | 1.000 |
| aggregate C6 | 1,305.3 | 1,293.3 | 0.991 |

The FP32-indexer pair shows the same: Profile H single stream 705.2 tok/s against the GPU-only default's 703.5 (1.002×). The release profile adds the shallow prompt-path buffer ring (depth 33), which costs another 2.4 % of single-stream decode (687.5 tok/s in the same probe) and in return removes the expert-cache loans on the corpus.

What does cost something is **prefill**, and the cause is VRAM rather than the host reads: the tiered profile has 3.6 GiB of VRAM free after load against 9.8 GiB, so long prompt reads sometimes borrow expert-cache slots. Cold 32K prefill is 0.85× of the GPU-only profile without the ring and 0.95× with it, and the prompt-heavy engineering corpus runs at 0.90× (1,458 against 1,628 validated tasks/GPU-hour). For agent workloads that hold long conversations, the 4.7× larger context per GPU and warm-prefix reuse from RAM outweigh that.

## Architecture

```mermaid
flowchart LR
  C[Clients via OmniRoute<br/>16 concurrent, 261,632 usable context] --> A[Session admission<br/>16 slots, extra requests queue]
  A --> P{Prefix reuse<br/>idle slot holds the prompt?}
  P -- yes --> D
  P -- no --> R[Prompt read<br/>PROMPT_WHOLE, chunk 8192]
  R --> D[Decode and verify]
  DR[DFlash2 drafter<br/>window 8] --> D
  D --> X[FP8 pooled indexer<br/>selects 2048 cells prefill, 4096 decode/verify]
  X --> ATT[Sparse attention over selected KV]
  HOT[GPU hot KV, NVFP4<br/>40,960 cells per layer] --> ATT
  COLD[Host-backed cold KV, NVFP4<br/>49,152 MiB pool, BASIN] --> ATT
  GDN[GDN recurrent state per session] --> D
  EXP[10,240 resident NVFP4 routed experts] --> D
  D --> O[Accepted tokens out]
```

The diagram shows where each component sits in a request. It is a summary of the measured configuration, not a specification of internals: the engine's own log lines and the repository's design documents (`docs/`) describe the mechanisms.

## What you need

Nothing in the model data is custom. FOXFIRE runs the community pack exactly as published; no converter or re-quantization was run.

| Input | Where it comes from | Identity |
|---|---|---|
| Model pack `Qwen4-35B-A3B-NVFP4.basalt` (NVFP4 experts, INT8/FP8 dense and hyper-connection sections, DFlash2 draft| Model pack `Qwen4-35B-A3B-NVFP4.basalt` (NVFP4 experts, INT8/FP8 dense and hyperco/kaushikvira/Qwen4-35B-A3B-nvfp4-basalt), revision `3d7ac37200e3fd38219cca163f1fd4c3261b807d`, Apache-2.0 | SHA-256 `713ac2fbcf8e6a97d252fa55feba7a2c21fd347e4c315ddcbc547cddcd8f646c` (34.4 GB, matches the repository's `SHA256SUMS`) |
| Expert profile `qwen4exp-40x256.prof` (`--expert-profile`; `basalt serve` refuses this model without one) | Shipped with every Basalt engine build at `<engine>/data/profiles/qwen4exp-40x256.prof` | SHA-256 `ac2ea85465dc54f66cd829cc1d9bbfb322978048c5c14a6d506136bb38c5a40b`. The pack repository ships a different profile (`8fdf6b5f…`); the measurements used the engine's copy |
| Engine `basalt-phx-fp8h` | `nix build .#basalt-phx-fp8h` from this flake (Basalt v0.7.2 plus `patches/`) | `bin/basalt` SHA-256 `14b9ff527b01aedc89ba93de775f85a227b3022d721e174355aa97bbd159f32b` on the measured build |
| Python environment for `basalt serve --python` (runs `serve.server`) | `nix build .#foxfire-serve-env` (numpy, jinja2, markupsafe, regex, pyyaml, tqdm, pillow, pypdf, psutil) | The measured interpreter was Python 3.14.10 |
| Hardware | NVIDIA Blackwell GPU (SM 120) with 32 GB, CUDA 13.5 driver stack; the 16 × 262,144 profile also needs 48 GiB of pinned host RAM for the KV pool | |

Only one engine patch is needed for the pack to work at all: `patches/overclock/c072d` lets the DFlash2 drafter accept the model name that RadixArk-derived packs carry (`qwen4-35b-a3b-nvfp4`). The other patches make the engine faster, fit more context or fix defects ([What we changed in the engine](#what-we-changed-in-the-engine)); stock Basalt 0.7.2 runs the pack without them at 144 validated tasks and 1,333 tasks/GPU-hour.

The NixOS module defaults `my.foxfire.serveEnv`, `my.foxfire.expertProfile` and `my.foxfire.pack` to the paths on the measurement host. On another machine, set them:

```nix
my.foxfire = {
  enable = true;
  serveEnv = "${foxfire.packages.x86_64-linux.foxfire-serve-env}";
  expertProfile = "${foxfire.packages.x86_64-linux.basalt-phx-fp8h}/data/profiles/qwen4exp-40x256.prof";
  pack = "/path/to/Qwen4-35B-A3B-NVFP4.basalt";
};
```

Each profile also pins `engine` (a store path) and `engineSha256`, and the launcher refuses a binary whose hash differs. Building `basalt-phx-fp8h` from this flake's pinned inputs gives the same store path; check the binary's SHA-256 against the value above. Overriding a single profile through `profiles` replaces the whole default set, so copy every profile you want to keep.

## December 14 reproduction

**Serving arguments (installed profile `f8h-hc16x256k`; `--host`, `--port`, `--alias`, `--python` omitted):**

```bash
BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 \
BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0 \
BASALT_QWEN4_OWN_MIN_RING=1 \
basalt serve Qwen4-35B-A3B-NVFP4.basalt --max-context 262144 --max-running 16 --slot-contexts 262144x16 \
  --kv nvfp4 --indexer-fp8 --kv-resident 40960 --kv-ram-pool-mib 49152 --vram-reserve-mib 128 --prefill 8192 \
  --drafter dflash2 --spec 8 --greedy --gpu 0 \
  --expert-profile qwen4exp-40x256.prof --vision dynamic --health-loading 503
```

The engine prints `indexer fp8: decode/verify selection budget 4096 cells (pack 2048), prompt 2048` and `slots 16 × up to 262144 ctx` at startup. The NixOS module is [`deploy/foxfire/nixos/foxfire.nix`](deploy/foxfire/nixos/foxfire.nix); select the profile with `my.foxfire.profile = "f8h-hc16x256k";`.

**Build the engine** (on a build host; the flake attribute is `basalt-phx-fp8h`): `.venv/bin/python tools/infra/sched.py build $PWD basalt-phx-fp8h` (or `nix build .#basalt-phx-fp8h` on an x86_64 Linux host with CUDA), then `tools/phoenix/find_import.sh` or `tools/phoenix/import_engine.sh` to import it into the serving host. Requires the pinned Basalt sources, CUDA 13.5 and a Blackwell GPU (SM 120).

**Re-run the benchmark** (GPU work goes through `gpuq`, which stops the serving engine for the job and restarts it afterwards; the job wrappers set the engine, its hash and the flags):

```bash
gpuq submit rel-native tools/release/jobs/rel_native.sh --cap 1500      # native decode C1..C16
gpuq submit rel-spec   tools/release/jobs/rel_spec.sh   --cap 2400      # speculative decode, prefill, warm prefix
gpuq submit rel-cap16  tools/release/jobs/rel_cap16.sh  --cap 2400      # 16 x 262,144 occupancy and decode
gpuq submit rel-corpus-c6  tools/release/jobs/rel_corpus_c6.sh  --cap 1500   # 185-task corpus, 6 workers
gpuq submit rel-corpus-c16 tools/release/jobs/rel_corpus_c16.sh --cap 1500   # 185-task corpus, 16 workers
gpuq submit rel-conc16 tools/release/jobs/rel_conc16.sh --cap 5400      # retrieval, isolation, cancel, admission, restore
.venv/bin/python tools/crown/t2_taskdiff.py <raw-dir> a2 <arm> ...      # grade a corpus run
.venv/bin/python tools/release/build_release.py && .venv/bin/python tools/release/assemble_docs.py   # regenerate results and tables
```

The wrappers expect the serving host's job environment (`/var/lib/foxfire/...`); copy `tools/release/job_rel.sh`, `job_corpus.sh` and `tools/phoenix/conc_probe.py` as described in [`docs/release/BENCHMARK_METHODOLOGY.md`](docs/release/BENCHMARK_METHODOLOGY.md). OmniRoute checks: `python3 tools/release/omniroute_release_validate.py --out result.json`.

## Limitations

* The historical corpus (185 tasks) is a fixed, repeatable engineering workload. It is not a universal measure of intelligence, and the same tasks validate in every FP8 run.
* The independent engineering suite is small (13 development and 27 frozen tasks) and was measured on F8-D.
* FP8 retrieval is not numerically equivalent to FP32 (E4 704 / 720 against 708; 128K bucket 261 / 270 against 267).
* Peak throughput depends on the workload and on how full the contexts are: 2,235 tok/s is 16 short requests; with all 16 sessions holding about 262K tokens the aggregate decode is 1,426 tok/s.
* Host-backed KV depends on host RAM and PCIe: the 16-session profile commits up to 23.0 GiB of the 48 GiB pinned pool at full occupancy, and it ran at PCIe Gen4 x16.
* **Zero expert-cache loans were observed on the six-worker and sixteen-worker corpus runs and in the 16-session occupancy run, not on every workload.** After the sixteen-way decode sweep, the same server lent cache slots on cold prefill reads (2.67 GiB free against 2.78 GiB needed), and across the 16-session retrieval, cancellation and admission probe 54 reads lent and 16 kept their buffers.
* In the occupied 16 × 247K retrieval probe 45 of 48 slots were correct (the FP32 profile also scored 45 of 48 on the same prompts in an earlier control).
* The experimental 12 × 1M profile has unresolved limitations: a RAM-guard request failure, 83 % slot accuracy at 0.5M and 1M without an FP32 comparator, one run only.
* OmniRoute returned two HTTP 429 responses to the first sixteen-way burst of one validation run, directly after an over-length rejection; the bursts that followed (four trials and a full rerun) were all 200. The cause was not established.
* Image input was verified on generated test images and a corpus rerun only (see Image input).
* Single hardware sample on one machine; no wall-socket or system power was measured, only GPU board power.

## Credits

* **Basalt** (https://github.com/jesdga95/basalt, MIT licence) is the inference engine this work builds on. FOXFIRE builds `basalt-phx-fp8h` from Basalt 0.7.2 sources with a local patch set.
* **Qwen4-35B-A3B** is the model, by the Qwen team (Apache-2.0 per its model card on Hugging Face).
* The **R0M-KV NVFP4 pack** is the Hugging Face repository [`kaushikvira/Qwen4-35B-A3B-nvfp4-basalt`](https://huggingface.co/kaushikvira/Qwen4-35B-A3B-nvfp4-basalt) (file `Qwen4-35B-A3B-NVFP4.basalt`), which is licensed Apache-2.0. Its model card states that it redistributes the Apache-2.0 base model (Qwen/Qwen4-35B-A3B) quantized under the same licence, and that it is quantization and packaging only, with no re-training. This repository still contains no weights; build the pack from that checkpoint.
* The **DFlash2 drafter** code is part of Basalt. The drafter weights, like the RadixArk checkpoint the pack is built on, come with that repository and are redistributed there under RadixArk's own Apache-2.0 terms.
* Upstream contributions referenced in the patch set keep their upstream attribution in `patches/` and `docs/`.
* **OmniRoute**, **NixOS** and the **NVIDIA** driver and CUDA toolchain are third-party.
* **Original FOXFIRE work:** the engine patch set (CROWN, PHOENIX and LEVIATHAN series, including the FP8 selection-budget and minimum-ring changes), the serving profiles and NixOS module, the `gpuq` experiment queue, the benchmark and qualification harnesses, and the evaluation records in `docs/`.

This repository is MIT licensed (see `LICENSE`). It contains no model weights or proprietary artifacts.

## Repository map

Start with [`docs/release/RELEASE_SUMMARY.md`](docs/release/RELEASE_SUMMARY.md). Release evidence: [`docs/release/`](docs/release/) and [`results/release/`](results/release/). Campaign history: `docs/phoenix/`, `docs/leviathan-ascendant/`, `docs/crown/`. The operating policy for this homelab is `docs/OPERATING_POLICY.md`; claims in `docs/` carry one of five tags (verified, measured, and so on), see `docs/PHASE00_REPORT.md`.
