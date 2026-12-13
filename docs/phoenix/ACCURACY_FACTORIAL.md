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

## Results
(appended after the jobs)
