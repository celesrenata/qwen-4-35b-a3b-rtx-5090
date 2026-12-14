# Generated tables (tools/release/build_release.py)

Every table in README.md and docs/release/ is produced here from results/release/. Do not edit by hand.

### native decode (spec off)

<!-- table:native decode (spec off) -->
| C | aggregate tok/s | per-session tok/s | TTFT p50 / p95 s | time/token ms | GPU W (mean) | tokens/J |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 306.7 | 329.2 | 0.0383 / 0.1039 | 3.04 | 325.1 | 0.8591 |
| 2 | 454.2 | 238.4 | 0.0532 / 0.0569 | 4.19 | 313.9 | 1.2234 |
| 4 | 710.2 | 188.1 | 0.0908 / 0.11 | 5.32 | 289.8 | 2.1201 |
| 6 | 926.3 | 165.1 | 0.1161 / 0.1203 | 6.06 | 390.0 | 2.3631 |
| 8 | 1,121.9 | 149.8 | 0.1359 / 0.147 | 6.68 | 366.3 | 2.7953 |
| 12 | 1,500.4 | 137.6 | 0.2043 / 0.2233 | 7.27 | 348.9 | 3.774 |
| 16 | 1,822.6 | 127.9 | 0.2705 / 0.2765 | 7.82 | 364.6 | 4.815 |

### speculative decode (DFlash2, window 8)

<!-- table:speculative decode (DFlash2, window 8) -->
| C | aggregate tok/s | per-session tok/s | TTFT p50 / p95 s | time/token ms | acceptance | tokens / window | GPU W (mean) | tokens/J |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 542.5 | 648.6 | 0.039 / 0.1045 | 1.54 | 72.8 % | 3.32 | 291.6 | 1.5051 |
| 2 | 773.8 | 458.4 | 0.0443 / 0.0604 | 2.18 | 73.2 % | 3.26 | 283.2 | 2.1695 |
| 4 | 1,127.7 | 343.2 | 0.041 / 0.0943 | 2.91 | 72.4 % | 3.26 | 348.5 | 2.9397 |
| 6 | 1,387.4 | 290.1 | 0.0526 / 0.1089 | 3.45 | 72.9 % | 3.35 | 326.8 | 3.5256 |
| 8 | 1,590.2 | 250.9 | 0.0542 / 0.152 | 3.99 | 72.4 % | 3.33 | 309.3 | 3.9716 |
| 12 | 1,932.4 | 207.0 | 0.0728 / 0.1895 | 4.83 | 72.1 % | 3.28 | 325.6 | 4.7165 |
| 16 | 2,235.5 | 178.7 | 0.1054 / 0.2543 | 5.6 | 72.2 % | 3.32 | 359.7 | 5.6942 |

### prefill

<!-- table:prefill -->
| target | prompt tokens | cold prefill tok/s | cold TTFT s | warm TTFT s | warm reused tokens | loans (cold) | VRAM MiB max | host MemAvailable MiB min |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 8K | 7,948 | 15,407 | 0.5476 | 0.0185 | 7,943 | 1 | 29,436 | 104,162 |
| 32K | 31,957 | 31,108 | 1.0801 | 0.0168 | 31,952 | 1 | 29,296 | 103,955 |
| 64K | 63,637 | 32,265 | 2.0734 | 0.0263 | 63,632 | 1 | 29,436 | 103,621 |
| 100K | 99,711 | 31,811 | 3.3002 | 0.0325 | 99,706 | 1 | 29,438 | 103,023 |
| 128K | 127,678 | 31,434 | 4.2802 | 0.0377 | 127,673 | 1 | 29,438 | 102,280 |
| 250K | 249,707 | 28,828 | 9.0943 | 0.0662 | 249,702 | 1 | 29,442 | 100,672 |

### occupied capacity

<!-- table:occupied capacity -->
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

### engineering corpus

<!-- table:engineering corpus -->
| run | workers | validated / 185 | accuracy | wall s | validated tasks/GPU-h | completion tokens | reasoning tokens | tokens / validated task | loans | GPU W mean | J / validated task | tasks / GPU-kWh |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| F8-H release run | 6 | 148 | 80.0 % | 365.5 | 1,457.8 | 59,025 | 41,515 | 399 | 0 of 185 reads | 508.4 | 1,209 | 2,977 |
| F8-H release run (separate) | 16 | 148 | 80.0 % | 346.8 | 1,536.1 | 59,025 | 41,515 | 399 | 0 of 185 reads | 522.1 | 1,178 | 3,055 |

The sixteen-worker run is a separate measurement and does not replace the six-worker historical comparison.

### release-critical checks

<!-- table:release-critical checks -->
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

### power and energy

<!-- table:power and energy -->
| workload | GPU W mean / max | SM MHz (busy) | memory MHz (busy) | max temp C | energy | efficiency |
|---|---:|---:|---:|---:|---:|---:|
| corpus, 6 workers | 508.4 / 579.6 | 2753 | 13801 | 81.59 | 179 kJ | 1,209 J / validated task, 2,977 tasks / GPU-kWh |
| corpus, 16 workers | 522.1 / 580.36 | 2747 | 13801 | 81.93 | 174 kJ | 1,178 J / validated task, 3,055 tasks / GPU-kWh |
| speculative decode C1 | 291.6 / 359.45 | 2861.0 |  | 58.25 |  | 1.5051 tokens / J |
| speculative decode C16 | 359.7 / 440.8 | 2844.0 |  | 65.98 |  | 5.6942 tokens / J |

GPU board power only. Wall-socket and total-system energy were not measured.

### inkling comparison

<!-- table:inkling comparison -->
| metric | Inkling 2 Mini (historical) | FOXFIRE F8-H (measured) | ratio |
|---|---:|---:|---:|
| historical corpus validated | 120 / 185 | 148 / 185 | 1.23x |
| accuracy | 64.86 % | 80.0 % | +15.14 points |
| validated tasks / GPU-hour | 421 | 1,457.8 | 3.46x |
| failed tasks | 65 | 37 | 43.1 % fewer |
| concurrent sessions | 4 | 16 | 4x |
| context per session | 163,840 | 262,144 | 1.6x |
| configured aggregate context | 655,360 | 4,194,304 | 6.4x |

The Inkling figures are historical references and were not re-measured; no historical Inkling throughput, power or latency is compared.
