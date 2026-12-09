# Operation ASCEND status (2026-12-09)

| item | result | doc |
|---|---|---|
| ASCEND-01 | DFlash 2 depth 8 on R0M-KV: **1,481 validated tasks per GPU-hour** (3 runs: 1,481 / 1,484 / 1,478) against 1,364 native (3 runs) and 1,352 recorded; MTP arms about 1,090; R0 arms 1,011 to 1,052. Same validated task ids and tokens in every R0M-KV arm. No replayable live traffic exists locally (documented). | ASCEND01_AGENT_PRODUCTIVITY.md |
| ASCEND-02 | R0M-KV costs +208 us per token over R0 (2,947 against 2,739). Single factors: INT8 dense +226, INT8 head +125, IQ4_NL PLE +61, FP8 HC +39; they sum to +451, the combination is +208 (interaction -243). Kernel timeline: GDN 633 us exclusive, quantize launches +187 fair share, GPU idle 249. No replacement kernel built. | ASCEND02_DECODE_ATTRIBUTION.md |
| ASCEND-03 | Single-card MTP has no relay or relay sync; host overhead is 5 percent of a DFlash 2 window. PI-DF2 solo within noise, PI-DF2 batched -47 percent at two sessions. Closed negative. | ASCEND03_SYNC_AND_PI_DF2.md |
| ASCEND-04 | DFlash 2 dominates, so stage 1 (process-level DFlash 2) first; request-level interface specified; selector prototype and tests; both-drafters residency sized, not built. | ASCEND04_SPECULATION_CONTROL.md |
| ASCEND-05 | Indexer NVFP4 closed. HC: FP8 2.6 percent error, every NVFP4 variant 8.2 to 9.3 percent (3.2 to 3.6 times worse), saves 143 MiB. Keep FP8 HC. | ASCEND05_HC_PRECISION.md |
| ASCEND-06 | 262,144 is refused (8 cells reserved); 262,136 is accepted and exact. Six sessions complete but **five run at once**, the sixth queues; six-at-once up to about 230,000 to 240,000 native, less with DFlash 2. NW-05 corrected. Allocation audit and reclaim estimate. | ASCEND06_EXACT_OCCUPANCY.md |
| ASCEND-07 | `/ready` + `BASALT_HEALTH_STRICT` patch (unit-tested, not deployed); readiness-aware qlib deployed. Execution-boundary guard, replay and live runs: ask-011 no longer executes (effective unauthorized 0), fabricated execution untouched. Gate v1/v2 FAIL unchanged. | ASCEND07_READINESS_AND_PERMISSIONS.md |

Commits are local on `main`. Raw ASCEND-01 passes are in `.agents/tasks/ascend/raw/` (git-ignored); aggregates, attribution and probe outputs are in `results/ascend/`.
