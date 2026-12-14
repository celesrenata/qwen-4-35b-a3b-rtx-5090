# Final benchmarks: `f8h-hc16x256k`

Release profile: engine `basalt-phx-fp8h` (SHA-256 `14b9ff52…159f32b`), R0M-KV pack, 16 slots × 262,144, ring 33, FP8 indexer, DFlash2 window 8. Benchmark date 2026-12-14. Method: `BENCHMARK_METHODOLOGY.md`. Data: `results/release/*.json`. GPU time for this release phase: see `results/release/gpu_ledger.json`.

## Native decode (speculation off)
| C | aggregate tok/s | per-session tok/s | TTFT p50 / p95 s | time/token ms | GPU W (mean) | tokens/J |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 306.7 | 329.2 | 0.0383 / 0.1039 | 3.04 | 325.1 | 0.8591 |
| 2 | 454.2 | 238.4 | 0.0532 / 0.0569 | 4.19 | 313.9 | 1.2234 |
| 4 | 710.2 | 188.1 | 0.0908 / 0.11 | 5.32 | 289.8 | 2.1201 |
| 6 | 926.3 | 165.1 | 0.1161 / 0.1203 | 6.06 | 390.0 | 2.3631 |
| 8 | 1,121.9 | 149.8 | 0.1359 / 0.147 | 6.68 | 366.3 | 2.7953 |
| 12 | 1,500.4 | 137.6 | 0.2043 / 0.2233 | 7.27 | 348.9 | 3.774 |
| 16 | 1,822.6 | 127.9 | 0.2705 / 0.2765 | 7.82 | 364.6 | 4.815 |

## Speculative decode
| C | aggregate tok/s | per-session tok/s | TTFT p50 / p95 s | time/token ms | acceptance | tokens / window | GPU W (mean) | tokens/J |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 542.5 | 648.6 | 0.039 / 0.1045 | 1.54 | 72.8 % | 3.32 | 291.6 | 1.5051 |
| 2 | 773.8 | 458.4 | 0.0443 / 0.0604 | 2.18 | 73.2 % | 3.26 | 283.2 | 2.1695 |
| 4 | 1,127.7 | 343.2 | 0.041 / 0.0943 | 2.91 | 72.4 % | 3.26 | 348.5 | 2.9397 |
| 6 | 1,387.4 | 290.1 | 0.0526 / 0.1089 | 3.45 | 72.9 % | 3.35 | 326.8 | 3.5256 |
| 8 | 1,590.2 | 250.9 | 0.0542 / 0.152 | 3.99 | 72.4 % | 3.33 | 309.3 | 3.9716 |
| 12 | 1,932.4 | 207.0 | 0.0728 / 0.1895 | 4.83 | 72.1 % | 3.28 | 325.6 | 4.7165 |
| 16 | 2,235.5 | 178.7 | 0.1054 / 0.2543 | 5.6 | 72.2 % | 3.32 | 359.7 | 5.6942 |

At C1 the speculative per-session rate is 1.97× native (648.6 against 329.2 tok/s); at C16 the aggregate gain narrows to 1.23× (2,235.5 against 1,822.6 tok/s) because verification work grows with the batch. Acceptance is 72 to 73 % at every level.

## Prefill and warm prefix
| target | prompt tokens | cold prefill tok/s | cold TTFT s | warm TTFT s | warm reused tokens | loans (cold) | VRAM MiB max | host MemAvailable MiB min |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 8K | 7,948 | 15,407 | 0.5476 | 0.0185 | 7,943 | 1 | 29,436 | 104,162 |
| 32K | 31,957 | 31,108 | 1.0801 | 0.0168 | 31,952 | 1 | 29,296 | 103,955 |
| 64K | 63,637 | 32,265 | 2.0734 | 0.0263 | 63,632 | 1 | 29,436 | 103,621 |
| 100K | 99,711 | 31,811 | 3.3002 | 0.0325 | 99,706 | 1 | 29,438 | 103,023 |
| 128K | 127,678 | 31,434 | 4.2802 | 0.0377 | 127,673 | 1 | 29,438 | 102,280 |
| 250K | 249,707 | 28,828 | 9.0943 | 0.0662 | 249,702 | 1 | 29,442 | 100,672 |

Short and long decode after the prefill (engine rate for the 256 generated tokens): 1,067 tok/s after an 8K prompt, 1,055 after 32K, 1,025 after 64K, 1,014 after 100K, 963 after 128K and 882 after 250K (`results/release/prefill.json`).

A Nsight Systems trace of a cold 32K read on a fresh server shows 82 host-to-device copies and 549,266,496 bytes in total (60 of them in three sizes, 2.4, 4.7 and 7.1 MB, 20 each; the earlier F8-H analysis of the same read, 80 copies and 550 MB, classified none as expert-sized); earlier FP32 Profile H on the same read: 6,145 expert-sized copies, 10.9 GB.

## Fully occupied capacity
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

Admission failures: none. Protective guard events (RAM, VRAM, pool wait): none. Source: job `20261214-031843-lv-rel_cap16`.

## Engineering productivity
| run | workers | validated / 185 | accuracy | wall s | validated tasks/GPU-h | completion tokens | reasoning tokens | tokens / validated task | loans | GPU W mean | J / validated task | tasks / GPU-kWh |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| F8-H release run | 6 | 148 | 80.0 % | 365.5 | 1,457.8 | 59,025 | 41,515 | 399 | 0 of 185 reads | 508.4 | 1,209 | 2,977 |
| F8-H release run (separate) | 16 | 148 | 80.0 % | 346.8 | 1,536.1 | 59,025 | 41,515 | 399 | 0 of 185 reads | 522.1 | 1,178 | 3,055 |

Exact successful task identities are in `results/release/engineering.json` (`validated_task_ids`), identical in both runs, and identical to F8-D's 148. Against the RC2 incumbent run 1 (147), the release profile gains `codeedit-32-014` and 12 tool-call tasks and loses `codeedit-128-004`, `needle-32-000` and 10 tool-call tasks (McNemar p = 1.0). Tool-call failures: 34 of 145 tasks are not validated (the incumbent's are 36). Request failures and timeouts: 0.

Completion tokens are 59,025 in both runs, 41,515 of them reasoning tokens (399 tokens per validated task); greedy decoding repeats exactly. Code edits validated: 29 / 30.

## Power and energy
| workload | GPU W mean / max | SM MHz (busy) | memory MHz (busy) | max temp C | energy | efficiency |
|---|---:|---:|---:|---:|---:|---:|
| corpus, 6 workers | 508.4 / 579.6 | 2753 | 13801 | 81.59 | 179 kJ | 1,209 J / validated task, 2,977 tasks / GPU-kWh |
| corpus, 16 workers | 522.1 / 580.36 | 2747 | 13801 | 81.93 | 174 kJ | 1,178 J / validated task, 3,055 tasks / GPU-kWh |
| speculative decode C1 | 291.6 / 359.45 | 2861.0 |  | 58.25 |  | 1.5051 tokens / J |
| speculative decode C16 | 359.7 / 440.8 | 2844.0 |  | 65.98 |  | 5.6942 tokens / J |

## Outgoing reference: `f8d-pf8192` (F8-D), reused with provenance

| Measurement | Value | Source |
|---|---|---|
| corpus, 6 workers | 148 / 185 in three runs, wall 326.1 / 327.2 / 330.6 s, median **1,628.4 validated tasks/GPU-h** | `docs/leviathan-ascendant/FP8_DEFAULT_QUALIFICATION.md` |
| speculative single stream / C6 | 705.1 tok/s / 1,305.3 tok/s (matched `cr14_stream` probe) | `results/foxfire/stream_F8D.json` |
| native single stream | 334.7 tok/s | `results/foxfire/stream_native_F8N.json` |
| prefill 32K | 37.7 to 38.1K tok/s | same |
| service state | engine `basalt-phx-fp8b` `db185cb2…`, 6 × 149,504, captured live before the switch | `results/release/local/f8d_outgoing_service.txt` |

The F8-D profile is faster on this prompt-heavy corpus (1,628 against 1,458 tasks/GPU-h, 0.90×); its 6 × 149,504 shape leaves 10.0 GiB of VRAM free after load, the release profile 3.6 GiB; the release profile trades that for 16 × 262,144 and, with 16 workers, recovers part of the difference (1,536).
