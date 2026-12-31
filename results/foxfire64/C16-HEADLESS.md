# FOXFIRE 64 — final 16 × 262,144 headless benchmark

December 30, 2026. The guarded RTX 5090 job completed 37/37 stage exits with code 0; this is **not** a claim that every semantic assertion passed. The same patched Basalt engine (SHA-256 `3d5224e8a29c3988a2bc00f48856e36344addee1a6107d4cfd4825548fafa06f`) served both raw and assisted arms, with unchanged model weights. Assisted uses compact retrieval/history assistance and adaptive scheduling. The display manager was inactive and no GPU graphics clients were observed. Other host influences were not eliminated or randomized.

The [machine-readable results](c16-headless.json) are sanitized aggregate measurements from the two campaigns; prompts, model replies, and private host paths are omitted. The original live-desktop attempt was intentionally stopped when the desktop was in use; it completed nine stages, with raw concurrency interrupted. It is retained as a separate comparison. All data are one observation per arm and condition.

## December 14 versus live desktop versus headless
| Metric | Dec 14 F8-H | Desktop raw | Desktop assisted | Headless raw | Headless assisted |
| --- | ---: | ---: | ---: | ---: | ---: |
| Engineering corpus score | 148/185 | 148/185 | 165/185 | 148/185 | 165/185 |
| Corpus wall seconds | 346.8 | 688.9 * | 396.6 | 337.8 | 340.7 |
| Validated tasks/hour | 1,536.1 | 773.4 * | 1,497.7 | 1,577.4 | 1,743.7 |
| Full-capacity overlap tok/s | 1,426.2 | 1,369.3 | 1,350.3 | 1,494.3 | 1,484.5 |
| Speculative C1 aggregate tok/s | 542.5 | 525.8 | 522.7 | 568.2 | 567.0 |
| Speculative C16 aggregate tok/s | 2,235.5 | 2,154.9 | 2,178.2 | 2,380.1 | 2,362.4 |
| Native C1 aggregate tok/s | 306.7 | 300.0 | 302.0 | 318.4 | 317.9 |
| Native C16 aggregate tok/s | 1,822.6 | 1,818.3 | 1,841.6 | 1,924.9 | 1,925.4 |
| Cold 250K prefill tok/s | 28,828 | 26,715.8 | 26,687.2 | 31,386.2 | 31,374.0 |
| Warm 250K TTFT seconds | 0.0662 | 0.4198 | 0.4214 | 0.0572 | 0.0573 |
| Concurrency graded slots | — | Incomplete | 211/213 † | 203/213 | 211/213 |

* Desktop raw corpus includes a 300.101-second thermal pause (688.886 s measured; approximately 388.785 s subtracting pause). Do not interpret that adjustment as a controlled repeat. † Desktop assisted concurrency spans desktop logout (mixed condition).

Headless assisted relative to desktop assisted: +9.9% full-capacity rate, +8.5% speculative C16, +17.6% cold 250K prefill, 14.1% less corpus wall time with identical accuracy. Relative to Dec 14: +9.2 percentage points corpus accuracy, +13.5% validated tasks/hour, +4.1% capacity rate, +5.7% speculative C16, +8.8% cold 250K prefill. Conditions differ; these are measured comparisons, not a causal estimate of desktop overhead.

## Capacity (not a boot-only probe)

Both arms configured 16 × 262,144 = 4,194,304 logical tokens and actually occupied 16 × (256,136 input + 6,000 output) = **4,194,176 tokens**, eight below each lane's ceiling. All sixteen overlapped with 10,240 minimum routed expert slots, 40,960 actual GPU-hot KV cells per layer, zero pool waits, zero session errors, zero counter overflow states, no crashes and both boot gates passed. Peak host KV commitment was 23,560 MiB out of the 49,152 MiB pool. Per-lane occupancy counts and sampled ledger maxima are separate metrics.
| Capacity measure | Raw | Assisted |
| --- | ---: | ---: |
| Overlap seconds | 62.12 | 62.55 |
| Aggregate overlap tok/s | 1494.3 | 1484.46 |
| Peak VRAM MiB | 29800 | 29824 |
| Sampled ledger maximum committed tokens | 4194040 | 4194124 |

## Short-input decode scaling

Aggregate accepted output tokens per wall-clock second; distinct from full-capacity overlap decode.

| Concurrency | Dec 30 raw native | Dec 30 assisted native | Dec 30 raw spec | Dec 30 assisted spec |
| --- | ---: | ---: | ---: | ---: |
| 1 | 318.4 | 317.9 | 568.2 | 567.0 |
| 2 | 472.3 | 472.1 | 811.6 | 812.1 |
| 4 | 725.7 | 727.7 | 1,176.2 | 1,187.4 |
| 6 | 951.6 | 943.1 | 1,445.3 | 1,421.2 |
| 8 | 1,176.9 | 1,167.1 | 1,679.6 | 1,702.2 |
| 12 | 1,571.6 | 1,560.1 | 1,994.7 | 1,961.1 |
| 16 | 1,924.9 | 1,925.4 | 2,380.1 | 2,362.4 |

## Cold and warm prefill

Warm TTFT measures the cached-prefix path; only five residual tokens were read at each size, so residual prefill tok/s is not comparable with a cold prefill.

| Target | Raw cold tok/s | Assisted cold tok/s | Raw cold TTFT s | Assisted cold TTFT s | Raw warm TTFT s | Assisted warm TTFT s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 8000 | 20,468.1 | 21,082.2 | 0.4054 | 0.4071 | 0.0166 | 0.0166 |
| 32000 | 36,135.5 | 35,647.9 | 0.9357 | 0.9477 | 0.0168 | 0.0193 |
| 64000 | 36,454.6 | 36,720.8 | 1.8501 | 1.8316 | 0.0235 | 0.0236 |
| 100000 | 35,384.5 | 35,396.0 | 2.9817 | 2.9856 | 0.0316 | 0.0298 |
| 128000 | 34,691.7 | 34,672.8 | 3.8850 | 3.8782 | 0.0337 | 0.0360 |
| 250000 | 31,386.2 | 31,374.0 | 8.3690 | 8.3712 | 0.0572 | 0.0573 |

At 250K target, raw reused 249,628 and assisted reused 249,591 tokens.

## Accuracy and functional tests

| Corpus category | Raw | Assisted |
| --- | ---: | ---: |
| Tool calls | 111/145 | 126/145 |
| Code edits | 29/30 | 29/30 |
| Needles | 8/10 | 10/10 |
| Total | 148/185 | 165/185 |

All 185 requests completed in each arm, no failed or timed-out requests.

| Retrieval suite | Raw | Assisted |
| --- | ---: | ---: |
| tickets | 27/27 | 27/27 |
| screen | 54/57 | 57/57 |
| holdout | 50/54 | 54/54 |
| e4_32768_40_25500_0 | 119/120 | 120/120 |
| e4_131072_30_123500_0 | 89/90 | 90/90 |
| e4_32768_80_25500_2000 | 236/240 | 239/240 |
| e4_131072_60_123500_2000 | 172/180 | 179/180 |
| e4_262144_30_250000_2000 | 87/90 | 90/90 |
| E4 total | 703/720 | 718/720 |

### Concurrent long-context / cancellation

| Phase | Raw | Assisted |
| --- | ---: | ---: |
| A | 45/48 | 48/48 |
| R | 5/6 | 6/6 |
| B_survivors | 40/42 | 41/42 |
| B_reuse | 5/6 | 6/6 |
| E_survivors | 40/42 | 42/42 |
| E_reuse | 5/6 | 5/6 |
| Q | 51/51 | 51/51 |
| C | 12/12 | 12/12 |
| Total | 203/213 | 211/213 |

No cross-session contamination or request errors in graded phases. Two intentional prefill aborts and two decode cancellations per arm; the queue probe sent 17 concurrent requests and measured maximum 16 admitted, all 51/51 graded fields passed. The separate direct 17-request timing assertion failed in both arms despite 17/17 HTTP 200; it did not establish that the 17th waited for a prior full completion. Do not infer a 17th capacity lane. Direct normal, streaming, near-limit, over-limit refusal (HTTP 400), sixteen-way, four-cancellation recovery and prefix reuse passed. Separate boundary X measured 261,771 input + 365 output = 262,136 and over-by-one HTTP 400, with zero semantic slots graded (X 0/0).

Vision: both arms passed the two quadrant sizes, follow-up, before/after text identical, long text after images and all four concurrent image checks. Layer 5: 25/27 first-attempt and eventual in each arm, no fabricated execution in that suite, no corrective interventions. D3 diagnostic (C1/C6 workload, not capacity): 5/5 single hashes and 30/30 concurrent hashes equal between spec0 and DFlash2 window 8 for each arm. Diagnostic acceptance 79.3% raw and 79.9% assisted; 4.65/4.66 tokens per window. Shared D4 diagnostic: 5/8 in both repetitions; three fabricated-execution hard failures in each. These failures remain open.

## Thermal guard and restoration

| Condition | GPU peak °C | CPU Tctl peak °C | hottest CCD °C | minimum free VRAM MiB | minimum available host RAM MiB | cooldowns |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Live desktop | 83.1 | 86.0 | 90.25 | 671 | 49,985 | 1 |
| Headless | 83.8 | 75.0 | 85.0 | 1,785 | 85,391 | 0 |

The desktop pause was 300.101 seconds and the raw corpus completed after resume; headless did not exercise live pause recovery. Queue state succeeded, worker inactive and original production active; automatic restoration verified 23:05:27 PST via a 262,144-context production stream (HTTP 200, stop, DONE). No settings, weights or production services were manually changed during this benchmark. No new 12 × 1M measurement was made; see the separate earlier [12 × 1M release results](README.md#what-was-measured).
