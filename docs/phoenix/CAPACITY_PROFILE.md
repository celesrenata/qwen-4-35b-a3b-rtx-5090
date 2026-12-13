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
