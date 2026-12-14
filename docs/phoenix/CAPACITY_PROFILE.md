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
## Tranche II section 5: where H's prompt-read rate goes (2026-12-13)
Jobs `20261213-173429-phx-h-prefill-f1` (one-factor arms), `20261213-181148-phx-h-nsys1` (Nsight Systems, one cold 32K prompt), `20261213-185154-phx-h-var1` and `20261213-190920-phx-h-var2` (knob arms); rc2 engine, R0M-KV, rates from the engine's own `prompt ... read in` lines.
- **One factor at a time** on the deployed line: H's env gates, `--kv-resident 20480 --kv-ram-pool-mib 49152`, the 40x256 expert profile and `--vram-reserve-mib 128` each leave the rate unchanged (8K: 20.7 to 21.2K; 32K: 36.3 to 37.3K; 100K: 37.1 to 37.7K tok/s against Rp's 21.0K / 36.3K / 37.1K). The capacity flags alone (`262144x16`, tiered KV, Rp's reserve, no profile or gates: arm Hcap) reproduce the loss: 16.6K at 8K, 30.4K at 32K.
- **Mechanism** (Nsight, 32K prompt): kernel time differs little (870.9 vs 825.6 ms; `kv_append_q4_batch` +46.5 ms for the host copy of the streamed KV), but H issues **6,145 host-to-device copies of 1,769,488 bytes (one NVFP4 expert each), 10.9 GB in 400 ms**, against 4 large copies on Rp. The engine log says why: on Rp "a read keeps its buffers in 1.86 GiB of memory of its own and lends no cache slot"; on H "a read lends cache slots ...: its buffers need 2.02 GiB, 1.44 GiB is free and 1.12 GiB of it stays free", so the prompt path borrows **1,229 expert-cache slots (2.03 GiB)** and streams those experts from pinned RAM for every 8,192-row chunk (1,229 x 5 rounds = 6,145 copies). The VRAM goes to the 16 sessions' state: "16 slots: 0.49 GiB of KV cache and state per slot, 7.80 GiB in all; the slots beyond the solo one take 7.31 GiB of VRAM". Decode is unaffected (all 10,240 experts stay in the cache between prompt reads).
- **Knobs that do not help**: `--prefill 16384` (28.5K) and `32768` (25.4K) lend more slots (2,090 / 3,555); `--kv-resident` 4096 / 8192 / 12288 / 40960 leave the per-slot figure and the loan unchanged (the ledger keeps "hot 20480 cells per layer"; 29.7 to 30.4K at 32K).
- **Conclusion**: the loss is the price of 16 resident sessions on one 32 GB card: their state leaves no room for the prompt buffers, which then displace 2 GiB of experts per chunk. No flag recovers it without giving up slots or residency, which the directive forbids. Engine-side options for a later tranche, not attempted here: a smaller safety margin than the fixed 1.12 GiB, or prompt buffers sized to the free VRAM with the chunk width following it. H stays as qualified, selectable, not default. GPU time for this item: about 0.3 h of the 1 h budget.
## Tranche III: profile H2, prompt reads without expert-cache loans (pre-registered 2026-12-13 before its qualification jobs)
**Allocation inventory** (engine `basalt-phx-hinv`, env-gated log of `Prefill::bytes_needed`, job `20261213-203004-phx3-h-inv1`; MiB at chunk 8192, H's session): cuBLAS scratch + workspace 96; FP32 residual and row buffers 416; int8 activation plane 64; shared region 773 (its largest member the QSA set 773; MoE 450, GDN 360, HC 64); dequant ring 48; **expert staging ring 459 (256 slots of 1.77 MB)**; tail rows 64; BASIN staging pool 144. Total 2,073 MiB (2.02 GiB). Free at a read: 1.46 GiB; floor kept free: 1.12 GiB = the 128 MiB reserve + `kOwnHeadroom` 1 GiB.
**Lifetimes.** The expert ring only holds streamed experts. With nothing lent and every expert in the cache nothing streams (Rp's trace: no expert-sized copie**Lifetimes.** The expert ring only holds streamed experts. With nothing lent and fused path accepts (33 slots, 82 MiB; with nothing streamed the fused batches are `kMaxBatch` experts whatever the ring). The 1 GiB `kOwnHeadroom` is documented for "the cells the slots back while it runs" beside decoding slots; in rc2 every read owns the card (`beside_ = false`: the slots wait), and H's KV is tiered with a fixed hot set, so its VRAM does not grow during a read. Measured: across H's whole qualification corpus peak VRAM was 31,121 MiB of 32,607, so free memory never fell below about 1.45 GiB, the free memory at a read's start: the headroom was never used. At chunk 8192 even the minimal ring needs 1.66 GiB, more than the 1.33 GiB above the reserve, so 8192 cannot fit without a loan; at chunk 4096 with the minimal ring the buffers need 1.05 GiB.
**Engine** `basalt-phx-hown` = rc2 + `patches/phoenix/h-own` (`/nix/store/1fclszwdsdiz4r6v6822smbl37nqcdh0-basalt-qwen4-phx-hown-0.7.2`, `bin/basalt` `ba63a5d5323d98e82851668055b311544f8740fcddf6dacac045bdb3e3c42e5d`): two opt-in knobs, both off by default (the engine is rc2 otherwise): `BASALT_QWEN4_OWN_MIN_RING=1` lays a read's own buffers out at ring depth 33 when the read owns the card on one prompt path and the cache holds every expert (if they still do not fit, the full ring and the loan path are used as before); `BASALT_QWEN4_OWN_HEADROOM_MIB=N` sets the headroom above the reserve for a read that owns the card (beside reads keep 1 GiB).
**Screen** (`job 20261213-205230-phx3-h-own1`): with both knobs (256 MiB headroom) and `--prefill 4096` the read "keeps its buffers in 1.05 GiB of memory of its own and lends no cache slot"; the Nsight trace of a 32K prompt has **no expert-sized host-to-device copy** (176 small copies, 0.93 GB, against 6,145 expert copies, 10.9 GB, on H). 8K prompt 21.4K tok/s against H's 16.8K; 32K prompt 30.9K under the profiler, equal to H's unprofiled rate. At `--prefill 8192` the read still lends (1.66 GiB > 1.08 GiB).
**Candidate H2** = profile H's line with `--prefill 4096` and env `BASALT_QWEN4_OWN_MIN_RING=1 BASALT_QWEN4_OWN_HEADROOM_MIB=256` on `basalt-phx-hown`. Checks, as H's (same harnesses, same rules): H1 capacity 16 x 262,144 at the H2 line (all 16 decoding at once, 10,240 experts, exact occupancy: this is also the test that the 256 MiB headroom holds with the own buffers kept after reads); H2 corpus x3 (every run >= 147 and no listed loss); H3 D3 greedy identity vs the incumbent (equal or "differs, valid"); H4 E4 >= 705 FP32-level; H5 mtbench 22/22; H6 throughput (corpus tasks/GPU-h against H's 1,320 and Rp's 1,582.6; stream single and aggregate). **H2 replaces H as the qualified high-capacity profile** if H1 to H5 pass and its corpus tasks/GPU-h median exceeds H's 1,320 by more than H's run spread, with single-stream and aggregate >= 0.95 x H's. **H2 becomes the default** only if it also meets the default's constraints against Rp (tasks/GPU-h >= 1,582.6 within spread, stream >= 0.95 x Rp). Otherwise H stays. Order: H1 first, then corpus r1; a failure of either stops the rest.
