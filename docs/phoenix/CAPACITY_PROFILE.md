# PHOENIX E4: the FP32 high-capacity profile H (prospective protocol, frozen at the commit that adds this file)

Date 2026-12-13. Directive capacity target: "Qualify the demonstrated 4.19M-token FP32-indexed tiered capacity." Governing directive: preserve and extend the monster without losing speed.

## Configuration H
Engine: deployed rc2 (`x0rs6pki…`, sha256 `54917840…`). Pack R0M-KV (`713ac2fb…`). FP32 indexer. Server line:
`--max-context 262144 --max-running 16 --slot-contexts 262144x16 --kv-resident 20480 --kv-ram-pool-mib 49152 --kv nvfp4 --spec 8 --drafter dflash2 --greedy --gpu 0 --vram-reserve-mib 128 --prefill 8192 --expert-profile <upstream-ref-0.6.2 qwen4exp-40x256.prof>`; env `BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0`.
This is the line of the passing capacity run `20261213-102126-cr15-cap-16x256k` (4,194,176 held tokens, 10,240 experts, peak 31,419 MiB) with `--prefill 8192` in place of 16384 (the deployed profile's value).

## Checks
| # | check | measurement | rule |
|---|---|---|---|
| H1 | capacity at the profile line | `basin_capacity.py` 16x262144 dflash8 at `--prefill 8192`, FP32 | pass (exact occupancy, all 16 decoding at once, 10,240 experts) |
| H2 | corpus | 185 tasks x 3 runs at line H (6 client workers, as every corpus run) | every run >= 147 and no task validated in all incumbent runs lost without a listed cause |
| H3 | greedy identity | CR-13 D3 probe at line H vs the incumbent | as CR-13 D3 (equal, or "differs, valid") |
| H4 | retrieval | E4 720 slots at line H (`job_e4_noise.sh` harness) | FP32-level (>= 705 and McNemar p >= 0.05 against the stored reference) |
| H5 | multi-turn | mtbench at line H | 22/22 |
| H6 | throughput | corpus tasks/GPU-h (H2), CR-14 stream probe (single, aggregate 2/4/6), prefill rates | reported against the deployed profile's matched runs (CR-15 Rp r1 to r3 and A2 r4; stream A2 `Rp-stream`) |
| H7 | isolation, rollback, cancellation | rc2 Tier 0 csuite (tiered, pool on and off) and CR-15 C1 cancel runs (tiered, loan path) on this engine identity | already pass; reused by engine identity |

## Decision
- **H as default** if H1 to H5 pass and H6 meets the governing directive's constraints against the deployed profile: corpus median tasks/GPU-h >= deployed median within measurement uncertainty (the deployed runs' spread), single-stream >= 0.95x, aggregate at every concurrency >= 0.95x. Then the default's live envelope rises from 897,024 to 4,194,304 logical tokens and from 6 to 16 sessions.
- **H as a separate high-capacity profile** (opt-in, not automatically routed) if H1 to H5 pass but H6 misses a constraint.
- **H not qualified** if any of H1 to H5 fails.
- Budget: about 2 GPU-hours.

## Results (jobs `20261213-131124` … `131132`, all succeeded/pass; `results/phoenix/H/`)

| # | check | result | rule |
|---|---|---|---|
| H1 | capacity 16x262144 at `--prefill 8192` | **pass**: 4,194,176 held tokens, 16 decoding at once, 10,240 experts, peak 31,400 MiB | pass |
| H2 | corpus x3 | **147, 147, 147**, the same task ids as the deployed profile (McNemar p 1.0 each) | pass |
| H3 | greedy identity vs incumbent | **70/70 equal**, DFlash2 acceptance 79.5 % | pass |
| H4 | E4 retrieval | **706/720**, reference-only 2 (both at 256K), p 0.25, FP32-level | pass |
| H5 | mtbench | **22/22**, decode 533.5 tok/s, TTFT p95 0.262 s, 56.8 % of prompt tokens avoided (deployed: 44.1 %) | pass |
| H6 | throughput vs deployed | corpus wall 400.0 / 402.0 / 400.8 s against 333 to 335 (tasks/GPU-h 1,320 median, **0.834 x**); single-stream 705.2 against 703.5 (1.002 x); aggregate 789 / 1,142 / 1,302 against 820 / 1,171 / 1,287 (0.962 / 0.975 / 1.011 x); prefill 32.6K against 37.8K (0.86 x) | corpus constraint missed |
| H7 | isolation, rollback, cancellation | rc2 Tier 0 csuite and CR-15 C1 (tiered) on this engine identity | pass (reused) |

Telemetry: SM clock 2,752 MHz busy median, peak VRAM 31,111 to 31,121 MiB during the corpus, host MemAvailable at least 90.7 GiB.
The two E4 slots H loses are the same two at 256K that the FP32 `--prefill 8193` noise-floor arm lost (`INDEXER_NOISE_FLOOR.md`): a prefill-partition effect, not tiering.

## Decision
**H is QUALIFIED AS THE HIGH-CAPACITY LONG-CONTEXT PROFILE** (directive section 10: profiles for genuinely different workloads are qualified individually). It is **not the default**: on the prompt-heavy corpus its tiered prefill costs 17 % of validated productivity (0.834 x), which the governing directive does not allow for the primary engine. Single-stream decode, aggregate decode, correctness, retrieval and expert residency are all preserved. Capacity categories after this result:
- deployed (default): 6 x 149,504 = 897,024 logical tokens;
- **qualified (profile H): 16 x 262,144 = 4,194,304 logical tokens, FP32 indexer, all experts resident**;
- experimental: 8.39M to 12.58M (FP8 indexer, CR-07), not qualified.
