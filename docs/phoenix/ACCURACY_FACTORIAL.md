# PHOENIX B1: accuracy factorial (weights x KV)

Pre-registered 2026-12-13 before any P01 job. Results are appended below the line; nothing above it changes after the first job is submitted, except dated `## Amendment` sections.

## Question
Does K8V5 KV on the incumbent R0M-KV weights (P01) recover a meaningful part of the +23 tasks that dense Q8_0 + K8V5 (P03) showed over the incumbent, while keeping the incumbent's execution rate?

## Design: one engine, two factors

Engine for every arm: `basalt-crown-rc-k8v5`, `/nix/store/zx54v6mkgpkqd7l0br640ni8989qxcnm-basalt-qwen4-crown-rc-k8v5-0.7.2`, `bin/basalt` sha256 `7ff2705fb42f298d84bdee155f89421a7b8f712403123a506ee8fc6a471c62c4` (crown-rc + K8V5; supports both KV formats). Common flags (the CR-11 corpus line): `inkbench_d.py --passes 6:full --spec 8 --drafter dflash2`, server `--max-context 149504 --max-running 6 --spec 8 --kv <KV> --greedy --gpu 0 --vram-reserve-mib 1024 --drafter dflash2`, default prefill (auto), FP32 indexer, env of `env_nw01.sh` + `integ/env.sh` (`BASALT_QSA_FP8_BUDGET_MULT=1`), same corpus (185 tasks, `work-qwen4.jsonl.gz`, `plan.json`), same grader (`t2_taskdiff.py` -> `analyze.grade_one`, task validates at score 1.0).

| Arm | Weights (sha256) | KV | Evidence |
|---|---|---|---|
| P00 | R0M-KV `713ac2fb…f646c` (its own DFlash2 drafter) | nvfp4 | existing: `20261212-161813-cr11-corpus-D` (145), CR-14 `corpus-D-r2`, `-r3` (147, 147); plus two new matched runs here |
| **P01** | R0M-KV `713ac2fb…f646c` | **k8v5** | **new: three runs** |
| P02 | `R0-dense-q8-dflash2.basalt` `28e5f841…b509a` | nvfp4 | existing: `20261212-161813-cr11-corpus-C` (162) |
| P03 | `R0-dense-q8-dflash2.basalt` `28e5f841…b509a` | k8v5 | existing: `20261212-161813-cr11-corpus-B` (170) |

Reuse of P00, P02, P03 is by identity: the same engine hash, same harness and flags except `--pack` and `--kv`, read from each run's `cmd.json` / job `cmd`. The drafter differs between packs (each pack carries its own DFlash2 section: R0M-KV's production drafter; the dense pack's grafted drafter, CR-11), which is a pack property and is recorded, not equalised.

Screening set: the full 185-task corpus (one run is about 6 minutes, cheaper than building a subset). Order of new jobs: P01 r1, P00 n1, P01 r2, P00 n2, P01 r3 (interleaved). Every new job records telemetry once per second (`tools/phoenix/telemetry.sh`: SM and memory clock, temperature, power, throttle reasons, utilisation, VRAM, host MemAvailable).

## Measurements
Per run: validated count and task ids; tasks/GPU-hour = validated x 3600 / L6-full wall_s; generated tokens per task and per validated task; DFlash2 acceptance (engine lines); prefill and decode rates (engine lines); KV admission line.
Paired analysis: per task, P01 vs P00 (each P01 run against the P00 run set), and against P03 and P02; McNemar exact; which of P03's gained tasks P01 also gains; interaction = (P03 − P02) − (P01 − P00) in validated counts.

## Decision rules
- **Advance P01** (to the critical-tool, retrieval, mtbench and throughput checks of a qualification) only if: its median validated count is at least 152 (incumbent 147 + 5, above the observed spread 145 to 147), its paired gain over P00 is significant (McNemar exact p < 0.05 pooling its three runs against P00's matched runs, or every P01 run strictly above every P00 run), and its median tasks/GPU-hour is at least 0.95 x the matched P00 median.
- **Close the hypothesis** if the median validated count is at most 149, or the median tasks/GPU-hour is below 0.90 x P00 (K8V5 would cost too much on the fast weights).
- Between those: report as inconclusive with the numbers; no further runs are added except to settle a single run disturbed by a host event (disturbance rule: a run whose telemetry shows a throttle reason other than idle or power cap, or an SM clock median more than 5 % below the other runs, gets one replacement run; both are reported).
- Budget: 5 corpus runs (about 40 GPU-minutes). Hard cap for B1: 1.5 GPU-hours.

## Amendment 1, 2026-12-13 11:51 (environment finding, after the jobs; no rule changed)
`BASALT_QWEN4_PROMPT_WHOLE=1` (local patch c072w: a prompt read beside running slots in one part; set in the production profile and exported by the CR-14/CR-15 runners) is **absent** from every factorial run: the CR-11 jobs (`env_nw01.sh` and `integ/env.sh` do not set it, job `cmd` files checked) and these B1 jobs (`env.txt` of each run). The factorial is therefore matched within itself (all four arms without it), but its P00 is not the CR-14/CR-15 incumbent measurement (147, ~339 s, with it). Engine lines "read gives way": 92 in P00-n1 against 32 in CR-14 D r2. The P00 baseline for every decision below is the matched one (without the flag): CR-11 D and B1 P00-n1, -n2.

## Results (jobs `20261213-110322` … `110327`, all succeeded/pass; telemetry `results/phoenix/B1/telemetry_*.json`; grading `results/phoenix/B1/b1_taskdiff.*`)

| arm | runs: validated (wall s) | median validated | tasks/GPU-h per run | median | vs P00 |
|---|---|---:|---|---:|---:|
| P00 R0M-KV / nvfp4 | CR-11 D 145 (389.8), n1 145 (397.9), n2 143 (402.4) | 145 | 1339.1, 1311.9, 1279.3 | 1311.9 | 1.000 |
| **P01 R0M-KV / k8v5** | r1 151 (555.7), r2 152 (562.5), r3 155 (561.6) | **152** | 978.2, 972.8, 993.6 | 978.2 | **0.746** |
| P02 dense / nvfp4 | CR-11 C 162 (508.2) | 162 | 1147.6 | 1147.6 | 0.875 |
| P03 dense / k8v5 | CR-11 B 170 (635.9) | 170 | 962.4 | 962.4 | 0.734 |
| (CR-14 D with PROMPT_WHOLE, reference only) | 147 (339.5), 147 (338.1) | 147 | 1558.8, 1565.1 | | |

Effects on the matched medians: KV (P01 − P00) **+7**; weights (P02 − P00) +17; both (P03 − P00) +25; interaction (P03 − P02) − (P01 − P00) = +1: close to additive.
Paired: every P01 run is above every P00 run (151 to 155 against 143 to 145). Single-run McNemar against P00-n1: r1 p 0.38, r2 0.30, r3 0.11 (not significant run by run). P01 recovers about 7 of P03's 25-task gain over matched P00 (28 %).
Cost: generated tokens 74,208 (P01 r1) vs 71,896 (P00 with the flag); DFlash2 acceptance 67.8 % vs 66.8 %; **prefill 18.2K tok/s vs 33.7K**: K8V5's cost is the prompt path. In v0.7.2 and upstream main, K8V5 prompt attention runs the older gather kernel (`qsa_prompt_attn_body_gather.inc`, KV_MODE 7: Q8_0 K as int8, Q5_1 V dequantised to FP16 tiles at gather); NVFP4 runs the v3 warp kernel (`KV3_NVFP4`, codes decoded into the MMA fragments at use) and its gated fusion (`qsa_prompt_attn_gated`, which returns false for K8V5), and the union kernels exclude K8V5 (`prefill/layout.cpp`). (Correction 2026-12-13 11:53: an earlier line here said "no tensor-core kernel"; the gather kernel does use MMA.)
Telemetry: busy-sample SM clock median 2,752 to 2,797 MHz on every run (within 2 %); max temperature 82 to 84 C; throttle reasons only `0x4` (software power cap) and `0x400`; no run meets the disturbance rule.

## Decision (rules above)
- Advance condition (median >= 152 and every P01 run above every P00 run) is met on accuracy; the throughput condition (>= 0.95 x P00) is not (0.746), and 0.746 is below the closing threshold 0.90. **P01 as implemented is CLOSED.**
- Follow-up with a concrete bottleneck (directive E2): a K8V5 kind for the v3 warp prompt kernel (Q8_0 K as int8 fragments with per-32 scales, Q5_1 V decoded at use, q rotation as NVFP4's ROT path), and its gated fusion, is a new engine candidate, qualified separately. Its value bound: if prefill reached NVFP4's rate, P01's throughput would approach P00's while keeping the +7 (to be re-measured, since the tensor kernel's numerics differ from the decode kernel's).
- The CR-13 family D "r1 outlier" (145, 389.8 s) is explained: that run lacked `PROMPT_WHOLE=1` while CR-14 D r2/r3 had it; B1 P00-n1/-n2 reproduce it (145, 143; 398, 402 s). CR-13's verdict text is not edited; this note is the correction of its "cause not established".

## Amendment 2, 2026-12-13 11:52 (follow-up measurement, declared before its jobs)
Question: what do K8V5 on R0M-KV and its cost look like under the production environment (`PROMPT_WHOLE=1`), and how much of K8V5's cost is decode rather than prefill? Jobs on the same engine `basalt-crown-rc-k8v5` (`7ff2705f…`) through `tools/phoenix/jobs/job_phx_run.sh` (exports `PROMPT_WHOLE=1`; default prefill): corpus P01w r1, r2 (`--kv k8v5`); CR-14 stream probe (single-stream 5 kinds x 3, aggregate at concurrency 2/4/6, spec 8) for P01w and P00w (`--kv nvfp4`). Reference for P00w corpus: CR-14 D r2/r3 (147, 147; 1558.8, 1565.1; same engine, same runner family, flag set). This measures; it does not reopen the closed P01 decision. It sets the value bound of the K8V5 prompt-attention kernel (proceed with that kernel only if P01w's median validated count is at least 151 and its decode-side single-stream and aggregate tok/s are at least 0.95 x P00w, so that prefill is the only gap).

## Results of amendment 2 (jobs `20261213-115216` … `115219`, succeeded/pass)

| measure | P00w (nvfp4) | P01w (k8v5) | ratio |
|---|---:|---:|---:|
| corpus validated (runs) | 147, 147 (CR-14 D r2, r3) | 151, 151 | +4 |
| corpus wall s | 339.5, 338.1 | 460.0, 459.5 | 1.36 |
| tasks/GPU-h (median) | 1,558.8 | 1,181.7 | 0.758 |
| single-stream accepted tok/s (15 requests, spec 8) | 713.0 | 653.5 | **0.917** |
| aggregate accepted tok/s at concurrency 2 / 4 / 6 | 831.3 / 1,162.8 / 1,308.6 | 783.2 / 1,114.2 / 1,252.2 | 0.942 / 0.958 / 0.957 |
| prefill tok/s at 32K | prefill tok/s at 32K | prefill tok/s at 32K | prefill tok/s at 32K | prefill toke, single stream (accepted / proposed) | 4,055 / 5,483 (74.0 %) | 3,994 / 5,561 (71.8 %) | |

Paired against CR-14 D r2: P01w r1 and r2 each gain 16 tasks and lose 12 (identical sets in both runs; McNemar p 0.57).
**Gate of amendment 2 not met**: single-stream decode is 0.917 x (gate 0.95), so prefill is not K8V5's only cost. The governing directive makes 95 % single-stream a promotion constraint, so even a K8V5 prefill kernel at NVFP4's rate would leave a non-promotable candidate. **The K8V5-on-R0M-KV track is closed**; the v3 warp K8V5 kernel is not built. K8V5's +4 to +7 tasks are recorded as recoverable intelligence that does not fit the performance envelope on this hardware.
