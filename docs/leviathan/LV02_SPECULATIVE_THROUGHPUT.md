# LV-02 speculative verification and expert reuse: final report (2026-12-10)

Result: **no change is promoted.** Verification is already grouped by expert, fixed depth 8 is the best measured depth, and no candidate expert kernel beats the deployed tile experts. Three opt-in instruments stay in the engine (stats, adaptive depth A1, capture), all off by default.

**Engine diff base.** The LV-02 work is Basalt `59a09255..e7d42bac` on branch lv02 (the ten commits from `393cf5a5`; AS-06 arm F is `59a09255`, the control engine). `git diff as01..lv02` also carries AS-03/AS-04 commits (MID_I8_CAND, LANE1_VMM, AS-04 gates) that belong to AFTERSHOCK and are not LV-02 work. Review LV-02 against `59a09255`.
**Default-path criterion.** "No change with all LV02 envs unset" is verified by output hash equality against arm F and by measured overhead (`lv02a-eq`, `lv02i-eq`), not by a graph node count: the engine has no node-count counter and none was added. The stats, A1 and capture code is behind null host pointers and an empty union table, so the default path is unchanged by construction; that part is a code argument, not a measurement.
Detail documents: `LV02A_AUDIT.md` (window profile, scheduler audit, fixed-vs-adaptive table), `LV02C_RESULTS.md` and `LV02C_KERNEL_SOURCES.md` (kernels, licences).

## Engines and hashes (all imported to esnixi; every job gates on bin sha256)
| role | store path | bin/basalt or bench sha256 | Basalt commit / patches |
|---|---|---|---|
| control (AS-06 arm F) | `/nix/store/7yi0zzqvnbqyqcbnhn8z6hsjzn885gpq-basalt-qwen4-as06-f-0.7.2` | dcf154e8...3c619 | AS-06 |
| LV02A stats | `/nix/store/1ipxhb0grxjdlzrzk805pv7w4dwdq1v5-basalt-qwen4-lv02-0.7.2` | edd90dc16d08cdee2f97bd51a2678860d911e21a379c0bb1eb67e8473c1d9c03 | 34209021, patches 0001-0002 |
| A1 first (superseded) | `/nix/store/44vffbn83753zi1l2x24iiwad2hrl4kd-basalt-qwen4-lv02-0.7.2` | 528a1d4b4c216d808c6c81a7023730259a579ed2e52e7771ce36f94f71739381 | 88116a29, 0001-0003 |
| A1 final | `/nix/store/61mv98yab8qbvscz1qsx6grfv3sxp75n-basalt-qwen4-lv02-0.7.2` | 6cb7dc36d0415708790672ad6c9f43eb119dbe739c2a9db190cd53e1f912b6e3 | 3afe82f6, 0001-0004 |
| capture engine | `/nix/store/fsvfgvaxrakkz0ssw4l8i2d1rzbkpykd-basalt-qwen4-lv02-0.7.2` | 25ab2d13412b917a5aeefdf27c30fc21b74b61ee70d13ecd46a385b02ab255e6 | patches 0001-0006 |
| final `basalt-lv02` (integration jobs) | `/nix/store/n5hzdpm2k8a3pwmijm3isk94mn3k3i71-basalt-qwen4-lv02-0.7.2` | f07fa72359dc6e430e0f030c8d52b1fa8d19da35685f877583757b6d7861feb7 | e7d42bac, patches 0001-0010 |
| expert bench (tests attr) | `/nix/store/awc7incm5561al6a322rh9j1zj57pvjz-basalt-qwen4-lv02-tests-0.7.2/bin/lv02_expert_bench` | 0bd291cbec1bcede5cf92bfb5745e4ac4b15e762fb904eadedaec1a4a5542b8e | patches 0001-0010 |

The `basalt-lv02` attribute at the final head (patches 0001-0010) builds: sched.py build on gremlin-4, 479 s, imported to esnixi, bin sha256 above; the integration jobs of section 3 and 6 ran on it. ctest -L cpu passed 136/136 on the tests attribute (store `awc7incm...`).

## 1. Window profile (LV-02A data, job `20261210-124010-lv02a2-profile`)
**Correction (2026-12-10, after review 1).** The first profile (job `20261210-013906-lv02a-profile`, engine `edd90dc1...`) counted plan groups, not unique experts: the resident plan splits an expert with more than 8 entries (`kGroupMaxEntries`) into consecutive groups, and `lv02_plan_stats` counted each group. The GPU parity test, run for the first time in job `20261210-120631-lv02-parity` (unsuccessful: 548 of 1,000 windows mismatched, every one with an expert of 9+ entries, largest group capped at 8), found it; the engine's own invariant "histogram groups = unique" could not, because both sides came from the same count. Basalt `6137e78c` (patch 0011) merges runs of groups with one weight pointer. The numbers below are from the rerun on the fixed engine (job `20261210-124010-lv02a2-profile`, engine `7f9e617f...`, 185/185 ok, wall 337.7 s, all checks ok) and the parity rerun `20261210-130045-lv02-parity2`. Effect: at concurrency 6 the corpus union per layer is 85.9 (was 88.0), rows per expert 2.45 (2.39), MB per committed token 302 (309); the probe at concurrency 6 is 3.52 rows per expert (3.13). Experts with 9+ entries are 2.0% (corpus) and 2.3% (probe) of experts per layer, largest 34 and 48 entries. No conclusion changes: the ordering across concurrency and every negative stand.
185-task corpus at six workers, `--spec 8 --drafter dflash2`, control env Fbal, 4,343 windows, 100% carry engine counts; 185/185 tasks ok, wall 337.7 s (1,972 tasks/GPU-hour). Engine invariants held in every window: entries per layer = rows x k (top-8 of 256, 40 layers), histogram groups = unique experts, engine rows = scheduler rows.

| concurrency | windows | rows/window | rows per expert | unique experts per layer | measured / uniform model | idle block rows | MB unique weights per committed token | committed tokens per GPU ms |
|---|---|---|---|---|---|---|---|---|
| 1 | 482 | 4.66 | 1.67 | 22.3 | 0.64 | 0.40 | 412 | 0.72 |
| 2 | 181 | 9.69 | 1.86 | 41.7 | 0.63 | 0.46 | 388 | 1.14 |
| 3 | 366 | 13.18 | 2.04 | 51.7 | 0.60 | 0.51 | 357 | 1.33 |
| 4 | 63 | 14.84 | 2.14 | 55.5 | 0.59 | 0.53 | 344 | 1.31 |
| 5 | 392 | 21.73 | 2.29 | 76.0 | 0.60 | 0.56 | 319 | 1.57 |
| 6 | 2859 | 26.26 | 2.45 | 85.9 | 0.60 | 0.59 | 302 | 1.73 |

The five-kind probe at concurrency 6 gives 3.52 rows per expert and 2.30 tokens per GPU ms. Padded or trimmed rows: 0 (graphs are exact-R). Per-layer expert identities are not recorded, only counts. L2 hit rate comes from ncu on the expert bench (section 4), because ncu on the live server trips the 300 s engine-silence watchdog.

Instrumentation cost (job `20261210-013906-lv02a-eq`, 2 interleaved repeats, five kinds, concurrency 1, 2, 4, 6): stats on vs off median -0.41% and -0.87% aggregate tok/s (inside cell noise of about 2-4%); control vs lv02 with stats off -0.67%. Greedy hashes equal across control, off and on.

## 2. Scheduler audit (LV-02A): closed negative
- Verification already groups rows by expert (resident `DmPlan`); no duplicate routing or sorting stage is needed or added.
- `GroupPolicy` split no round: 0 of 4,343 corpus rounds and 0 of 5,226 probe rounds (rerun; 0 of 4,339 and 0 of 5,145 in the first profile). The what-if finds 0 bytes to merge.
- Removing slots from a round raises unique weight bytes per committed token (412 MB at one slot, 302 MB at six) and lowers committed tokens per GPU ms (0.72 vs 1.73), so any skip-based admission policy moves away from the measured optimum. The fairness bound N never applies because no slot is skipped.
- Admission is not the limiter: concurrency 6 held in 2,859 of 4,343 windows.
- Open, not attributed: the gap between windows. In the corpus at concurrency 6, `gap_ms` is 0.89 of each slot's time.

## 3. Adaptive depth (LV-02B): fixed depth 8 stays
Implemented as opt-in `BASALT_QWEN4_LV02_ADAPT=1` (A1): DraftCost calibration, optionally with the measured union table (`BASALT_QWEN4_LV02_ADAPT_UNION=<file>`), best prefix of drafts, and a no-starvation bound of 8 skipped rounds. It chooses which drafts are verified and never changes routing.

Committed tokens per GPU ms, mean over concurrency 1, 2, 4, 6, five spec_probe2 kinds, stats on. Noise is the spread between the two control repeats (C0a, C0b). Winner rule: mean > control x (1 + 2 x noise) and no cell below -2 x noise.

| arm | screen1 (job `20261210-045405-lv02b-screen`, engine 44vffbn8) | screen2 (job `20261210-060843-lv02b2-screen`, engine 61mv98ya) |
|---|---|---|
| C0 control `--spec 8` | 1.611 (C0a 1.630, C0b 1.593; noise 2.3%) | 1.571 (C0a 1.550, C0b 1.591; noise 2.6%) |
| C1 `BASALT_EXP_DRAFT_COST=1` | 1.615 (+0.25%) | 1.602 (+2.0%) |
| S6 `--spec 6` | 1.600 (-0.7%) | 1.598 (+1.75%) |
| S4 `--spec 4` | 1.557 (-3.4%) | 1.521 (-3.2%) |
| A1 | 1.470 (-8.8%, greedy-stop defect, fixed in 3afe82f6) | 1.591 (+1.3%, worst cell -2.3%) |

Aggregate tok/s (mean of 20 cells, screen2): C0a 704.2, C0b 708.1, C1 705.3, S6 704.2, A1 709.3, S4 679.4. No arm qualifies, so the corpus-repeat jobs (`...-lv02b-corpus`, `...-lv02b2-corpus`) took the "nothing to run" branch. The integration job `20261210-100652-lv02i-corpus` therefore forced A1 on the final engine (hash-gated) for the repeats the screen skipped: 185-task corpus, six workers, three alternating repeats, all 185/185 ok.

| repeat | control (AS-06 arm F, Fbal env) | A1 (final engine, union table) |
|---|---|---|
| 1 | 339.4 s = 1,962 tasks/GPU-hour | 342.4 s = 1,945 |
| 2 | 339.2 s = 1,964 | 340.3 s = 1,957 |
| 3 | 338.4 s = 1,968 | 350.0 s = 1,903 |
| mean | 1,965 | 1,935 (-1.5%) |

A1 does not beat the control on tasks per GPU-hour (never better in any repeat), consistent with the screen. AS-06 wall times for the same 185-task corpus (three repeats each, wall_s) show no engine arm beyond noise: A 341.7/341.6/342.2, B 341.4/338.0/337.8, D 341.4/342.1/345.4, Fbal 344.0/343.0/343.6 (1,939 tasks/GPU-hour at the mean), Fmax 339.9/339.5/339.2, E700 344.9/343.4/343.8, E128 342.7/344.0/344.9. Those AS-06 numbers include no LV-02 change.

Equality: A1 and C1 greedy hashes equal control at concurrency 1 (5 kinds) and for fixed prompts sent 2, 4, 6 at a time (60/60 cells graded) in jobs `20261210-045405-lv02b-eq` and `20261210-060843-lv02b2-eq`. The same checks were repeated on the final engine (patches 0001-0010) in `20261210-100652-lv02i-eq`, with a fourth arm that has the capture on (`BASALT_QWEN4_LV02_CAP`, every 50th window): A1, C1 and capture hashes equal control at concurrency 1 (5 kinds, 2 repeats) and at 2, 4, 6 (60/60 cells each); stats checks on both A1 runs ok (6,324 and 6,281 windows, all engine counts).

Why nothing moves: the measured union is 0.50-0.65 of the uniform model, so DraftCost's U(R) overprices draft rows, but at the observed acceptance the best prefix is already near-full. A better union model does not change throughput.

## 4. Kernel comparison (LV-02C): reject
Correction to the plan: the deployed expert call at NVFP4 2048 x 512 on the zero-doorbell path is the TMA-fed tensor-core tile experts (`moe::gate_up_tile` + `down_tile`; `Verifier::tile_type` returns 40), not the dp4a multi kernels. `native_expert_grouped` (dp4a) is a reference only; its q8_1 activations give 1.2e-2 to 1.8e-2 relative error against FP64 versus 2.7e-4 to 4.6e-4 for the tiles.

Rule: integrate only if the best numerically acceptable candidate cuts window-mix-weighted expert time by at least 5%. Job `20261210-094311-lv02c5-bench`, two repeats: candidate time over control, sampled plans 1.157x and 1.197x (fused_f16_m2), captured plans 1.170x and 1.189x; gain 0.0% in all four. Tile control reaches 73-90% of the read roofline at R >= 6 (1.16-1.39 TB/s) and 57-74% at R = 1, 2. FP4 activation candidates (one or two terms) fail parity at every geometry (0.14-0.19 and 1.2e-2 to 1.9e-2 against FP64). Remaining headroom is at most 10-27% of the expert call, about 4-11% of a wide window (derived from the bench, not measured in place), and needs a kernel that beats a TMA-fed persistent design.

L2 (ncu on the bench, job `20261210-094311-lv02c-ncu4`; `dram__bytes_read.sum` is n/a on this card, so a read miss counts as 32 bytes): tile gate_up 47.6% L2 hit, tile down 43.4%, dp4a gu_multi 19.3%, down_sub8 36.4%. Mixes R = 2 and R = 24 plans. Limits: synthetic random NVFP4 weights with real plans and activations; idle-card graph of 12 plans, not an in-place window measurement. Full tables: `LV02C_RESULTS.md`.

## 5. LV-06 telemetry findings
Source: read-only run on esnixi (`/var/lib/foxfire/telemetry/`), aggregates only; no text, hashes of text or client identity exist in these files and nothing was copied off the host except the numbers below. Tools: `tools/overclock/telemetry.py summary` (requests.jsonl) and `tools/leviathan/lv06_telemetry.py summary` (http.jsonl), with `tests/leviathan/test_lv06_telemetry.py`.

**Sample size.** requests.jsonl has 39 finished-request rows (31 at planning time); http.jsonl has 1,916 rows of which 1,854 are `/health` polls and 46 are `POST /v1/chat/completions`. This is a small sample from a development period, not a steady workload. Metadata is not replayable or gradable: it cannot say whether an output was right, and it cannot reproduce a prompt.

| measure | value |
|---|---|
| prompt tokens p50 / p90 / max | 3,526 / 9,032 / 12,217 (no request above 32K) |
| output tokens p50 / p90 / max | 147 / 4,474 / 5,380 |
| prefix reuse | 0.0002 of prompt tokens; 1 of 39 requests reused any |
| active sessions at finish (14 rows with the field) | all 1 |
| TTFT p50 / p95 | 0.2 s / 0.4 s |
| decode tok/s p50 / p10 | 548 / 460 |
| spec acceptance (weighted by tokens, 37 requests) | 66.8%, 2.67 committed tokens per window |
| dl (committed tokens per window) per class: min / median / max | short-answer (9) 1.0 / 2.0 / 3.4; generation (27) 2.3 / 2.7 / 7.4 |
| acc per class: min / median / max | short-answer 29 / 64 / 100; generation 65 / 69 / 100 |
| classes | 27 generation, 10 short-answer, 1 error, 1 cancelled; 0 tool, 0 long-prompt |
| end reasons | 34 stop, 3 length, 1 error, 1 cancelled |
| HTTP: stream share / requests with tools | 13% / 13% (n_tools max 1) |
| HTTP: bytes_in p50 / p90 | 395 / 29,811 |
| HTTP: ttfb p50 / p90 / max | 0.81 / 8.8 / 10.7 s |
| HTTP statuses (46 POSTs) | 41 x 200, 3 x 400, 2 x 403 |

Mapping to the LV-02 decisions (all low confidence at this sample size):
- **Adaptive depth.** Short answers have low dl (median 2.0, acc 29-100) and generation higher (median 2.7, up to 7.4), so a per-class spread exists. The synthetic screens (section 3) show no depth beats depth 8 at concurrency 1-6, and the live log has no concurrency above 1. No evidence to enable A1 or to build a per-class depth.
- **Per-request native execution.** 9 of the 36 requests with a dl value were short answers under 64 tokens, where acc can be 29%. Whether native execution wins for them is untested; the engine has no per-request switch under `--spec`. Not supported by data.
- **Context-aware scheduling.** Prompts are at most 12K and there are no long-prompt requests, so no evidence for scheduling by context length.
- **More than six agents.** The live log never shows more than one active session. The telemetry cannot support or refute the six-session design.
- **Resident vs tiered KV.** Every request fits resident KV by a wide margin (max 12K tokens). This telemetry offers no demand for tiering; that case rests on the synthetic capacity goals of LV-01.
- **Prefix reuse.** 1 of 39 requests reused a prefix; the cache has nothing to show at this sample. Agent workloads with long shared system prompts are not represented.

**Capture proposal (written only, not implemented).** To answer the open questions (concurrency, class mix under real agents, repeated prefixes) extend the existing per-request line parser with: count of concurrent sessions at request start, number of tool calls per request, and a keyed-but-salted prefix-length bucket (no hash of text). Scope: local file on esnixi, mode 0600, rotation at 10 MB, off unless enabled by an env flag, no prompt or response content, no export; summaries leave the host as aggregates only. If any text capture is ever wanted for replay or grading, it needs the owner's explicit choice because it would hold sensitive content.

## 6. gpuq jobs and read states (read with `gpuq status | grep lv02`, verdict.why in `/var/lib/foxfire/gpuq/jobs/<id>/`)
| job | state | note |
|---|---|---|
| 20261210-013906-lv02a-eq | succeeded | hashes equal, overhead measured |
| 20261210-013906-lv02a-profile | unsuccessful | only failing check was the harness floor of 5,000 corpus windows (a 185-task corpus yields 4,339). Re-graded read-only on the same file with the floor at 4,000: all 10 checks ok. Generator and job script now use 4,000. Superseded: its engine counted plan groups as experts; rerun as 20261210-124010-lv02a2-profile on the fixed engine |
| 20261210-013906-lv02a-ncu, 20261210-070250-lv02a-ncu2, 20261210-085332-lv02a-ncu3 | unsuccessful | ncu on the live server hits the server's 300 s engine-silence watchdog (HTTP 503); superseded by ncu on the bench (lv02c-ncu2-4). Not used for any number |
| 20261210-020039-lv02b-{eq,screen,corpus} | blocked | ran `--after` the unsuccessful profile job; resubmitted as 20261210-045405 |
| 20261210-045405-lv02b-{eq,screen} | succeeded | screen1, pass, winner none |
| 20261210-060843-lv02b2-{eq,screen} | succeeded | screen2 with fixed A1, pass, winner none |
| 20261210-045405-lv02b-corpus, 20261210-060843-lv02b2-corpus | **skipped, no measurement** | the screens found no winner, so these jobs ran nothing. They wrote verdict `pass` on that branch, so gpuq shows `succeeded`; that state says nothing about performance. Their verdict.why reads "no winner ... nothing to run". The generator and job scripts now write verdict `skipped` (gpuq: `unsuccessful`) and verdict.why `SKIPPED: ...`. The repeats these jobs would have run were done by `lv02i-corpus` |
| 20261210-100652-lv02i-eq | succeeded | final engine: A1, C1, capture hashes equal control, stats invariants ok |
| 20261210-100652-lv02i-corpus | succeeded | A1 vs control x3, 185/185 ok each; A1 1,935 vs 1,965 tasks/GPU-hour |
| 20261210-085257-lv02c-smoke | succeeded | kernels v1 |
| 20261210-085523-lv02c-bench, 090902-lv02c2-bench, 092615-lv02c3-bench | succeeded | superseded (dp4a control; c3 had a stale verdict tool) |
| 20261210-092917-lv02c4-bench | succeeded | tile control, reject |
| 20261210-094311-lv02c5-bench | succeeded | final, two repeats, reject |
| 20261210-090455-lv02c-ncu | unsuccessful | `dram__bytes_read.sum` n/a, fixed |
| 20261210-090946-lv02c-ncu2, 092615-lv02c-ncu3, 094311-lv02c-ncu4 | succeeded | counters on bench; ncu4 is the one quoted |
| a06-* (A, B, D, E128, E700, Fbal, Fmax x r1-r3; cap, eqstate, qual) | succeeded | read only, not modified |

Other-workflow jobs in the same queue (lv00eq, lv01-*, lv04-*, lv05-*) are not used here.

## 7. Closed negatives
- Expert grouping or admission changes: already grouped, no splits, skipping slots costs throughput.
- Fixed depth 4 (-3.4%, -3.2%) and depth 6 (within noise).
- DraftCost C1 and measured-union A1 (within noise after the fix).
- Candidate expert kernels (f16 m1/m2, fused, FP4 one and two terms) against the tile experts: 16-53% slower or numerically worse.
- Mixing the dp4a path into the NVFP4 2048 x 512 call: changes greedy outputs.

Open: the inter-window gap (0.90 of slot time at concurrency 6 in the corpus), the R = 1-2 launch/dependency latency of the two-kernel expert call (15-17 us vs a 10 us floor, native windows), and L2 behaviour in place rather than on the bench.

## Iteration-2 jobs (read by the orchestrator after the network outage, 2026-12-10)

Engine `/nix/store/xdvpjn8cijcmdrlsdr3w3xfzr54mzny7-basalt-qwen4-lv02-0.7.2`, sha256 `7f9e617fe298bebc2074845c61af9ea955c26479161c21b1c67d10f7854d382c` (patches 0001-0011, base AS-06 arm F); control arm F `dcf154e8…c619`, both with the F balanced environment.

| job | state / verdict | result |
|---|---|---|
| `20261210-130045-lv02-parity2` | succeeded / pass | `lv02_stats_parity: 1000 windows (548 with a group of 9+), 0 mismatches`; counting kernel 2.15-2.19 us a call |
| `20261210-124010-lv02i2-eq` | succeeded / pass | screen winner A1 (`BASALT_QWEN4_LV02_ADAPT=1`): greedy hashes equal the control in all 5 kinds, two repeats each |
| `20261210-124010-lv02i2-corpus` | succeeded / pass | 185-task corpus, three alternating pairs, control vs A1, all 185/185 requests completed: 1,969 / 1,916 / 1,963 vs 1,961 / 1,959 / 1,960 completed requests per GPU-hour (wall-time rate of completed requests, not the graded validated-task metric of AFTERSHOCK; the two are not comparable) |

A1 is within the control's spread (control r2 is the outlier at 347.5 s wall). Nothing is promoted; LV-02 closes negative on A (scheduler), B (adaptive depth) and C (expert kernels). The opt-in code stays in `basalt-lv02` for reference.
