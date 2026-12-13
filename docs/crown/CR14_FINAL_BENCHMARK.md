QUALIFIED: NO

# CR-14 final tuning and benchmark of the selected default (CROWN terminal directive sections 10 and 11)
Date 2026-12-13. Input: `docs/crown/CR13_SELECTION.md` (selected default = incumbent F `c072w-d8`, ranked fallback list `[F]`). Nothing is deployed or switched by this step.

## Verdict
- `QUALIFIED: NO` means: the selected default does **not** meet CROWN protocol v1 (corpus 147 of 185 against the 157 criterion, Gate v1 and v2 FAIL; CR13 and `QUALIFICATION_PROTOCOL.md`, unchanged). Nothing in this step changes that, and no criterion was weakened. F stays the live known-good endpoint (CR13: "qualified in the operating sense"); there is no second qualified entry, so no ranked candidate replaces it.
- No genuine correctness failure was found in F on the benchmarks run here. The one open correctness-adjacent finding is the cold-versus-warm prefix divergence below, which is identical on F and on the CROWN engine and is not caused by tuning.
- Tuning result: one change from the deployed flags, `--prefill 8192` (+1.5 % validated tasks/GPU-h, 1.2 GiB lower GPU peak, byte-identical outputs). Everything else stays as deployed. The change is recorded, not deployed.
- Stretch targets are missed: 1591 tasks/GPU-h (2,000+), 332 tok/s native single stream (400+), 1342 tok/s aggregate (2,000+). They do not extend CROWN.
- Finding for the selection owner: family D (CROWN engine, same R0M-KV pack) was rejected in CR13 on a single run (145 validated, 0.854x). Two more D runs validate the same 147 tasks as F at 0.995x and 0.999x of F's tasks/GPU-h. The CR13 decision is not edited here. See "Family D repeats".

## Identities and final exact configuration
| item | value |
|---|---|
| qwen repo base | main at `e2e5465dc53ad92328c12c9ce71cd7b33d8529b1` plus the CR-14 commit that adds this file (tools `tools/crown/cr14_*`, `prefix_*`, jobs `tools/crown/jobs/job_cr14_*`, results `results/crown/CR14/`) |
| basalt | no change (no engine build, no basalt commit; the `/tmp/wt-crown-rc` basalt worktree named in the hand-off does not exist on this Mac and was not needed) |
| engine | `/nix/store/gwhkwybh9kp07q4585b5fz79j5vg5lkg-basalt-qwen4-oc-c072w-0.7.2`, `bin/basalt` sha256 `9450ff8aceb5086230654e7d0724700e9d8cabdb9072bc9ac616744f052cd7e5` (hash gate passed in every job) |
| pack (R0M-KV) | `/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt` sha256 `713ac2fbcf8e6a97d252fa55feba7a2c21fd347e4c315ddcbc547cddcd8f646c` (gate passed in every job) |
| matched control engine (family D) | `/nix/store/zx54v6mkgpkqd7l0br640ni8989qxcnm-basalt-qwen4-crown-rc-k8v5-0.7.2`, sha256 `7ff2705fb42f298d84bdee155f89421a7b8f712403123a506ee8fc6a471c62c4`, same pack |

Final tuned configuration (nothing else differs from the deployed `foxfire-qwen4-run`):
```
BASALT_QWEN4_PROMPT_WHOLE=1 \
/nix/store/gwhkwybh9kp07q4585b5fz79j5vg5lkg-basalt-qwen4-oc-c072w-0.7.2/bin/basalt serve \
  /var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt \
  --python /nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env/bin/python3 --host 127.0.0.1 --port 18083 --alias qwen4-35b-a3b \
  --max-context 149504 --max-running 6 --spec 8 --kv nvfp4 --greedy --gpu 0 --vram-reserve-mib 1024 --drafter dflash2 \
  --prefill 8192 --health-loading 503
```
The deployed flags are the same without `--prefill 8192`. The benchmark harness also exports `BASALT_QSA_FP8_BUDGET_MULT=1` (inkbench) and the service does not; the corpus runs of the deployed and tuned arms use the same harness env. The server's own line for the tuned arm: `ctx=149504 kv=nvfp4 greedy reserve=1024MiB drafter=dflash2 prefill=8192 max-running=6 spec=8`.

## Tuning (one variable at a time around deployed F; bounded, measured)
Corpus = 185 tasks, six workers, `inkbench_d.py`, one run per arm (jobs `cr14-tune-corpus`), graded by `analyze.grade_one` through `tools/crown/cr14_report.py` (a task validates only when every item scores 1.0). tasks/GPU-h = validated / (wall / 3600). Baseline = the three deployed-config repeats (below): 1563.4, 1569.2, 1567.4, so the repeat spread is 0.4 %. An arm counts only if the server's own line carried its `spec=`, `max-running=` and `prefill=` (checked by the job, `arm.verdict ok`). mtbench = 22 tasks, `tools/crown/mtbench`, seed 1212 (job `cr14-tune-mt`).

| variable | arm | validated | wall s | tasks/GPU-h | accept % / tok per window | TTFT p50 / p95 s | GPU peak MiB | decision |
|---|---|---:|---:|---:|---|---|---:|---|
| baseline | deployed (spec 8, mr 6, default prefill), 3 runs | 147 x3 | 337.2 to 338.5 | 1563.4 / 1569.2 / 1567.4 | 66.9 to 67.0 / 3.50 to 3.51 | 1.1 / 5.0 to 5.9 | 29631 to 29890 | reference |
| depth / width | `--spec 6` | 147 | 337.8 | 1566.8 | 67.0 / 3.50 | 1.1 / 5.0 | 29572 | tie: no gain, keep 8 |
| depth / width | `--spec 4` | 147 | 339.4 | 1559.0 | 71.9 / 3.34 | 1.1 / 5.0 | 29562 | -0.5 %, keep 8 |
| concurrency / admission | `--max-running 4` | 147 | 349.3 | 1515.2 | 67.2 / 3.53 | 5.1 / 9.2 | 28712 | -3.3 %, TTFT p50 x4.6: keep 6 |
| concurrency / admission | `--max-running 8` | 147 | 339.2 | 1560.2 | 67.0 / 3.51 | 1.1 / 5.0 | 30046 | tie, +0.16 GiB peak: keep 6 |
| prefill budget | `--prefill 16384` | 147 | 337.6 | 1567.5 | 67.1 / 3.25 | 1.1 / 5.0 | 30002 | indistinguishable from the default (1567.5 against 1563 to 1569) |
| prefill budget | `--prefill 32768` | 147 | 361.0 | 1465.8 | 67.2 / 3.50 | 1.2 / 5.5 | 30066 | -6.4 %: no |
| prefill budget | **`--prefill 8192`**, 3 runs | 147 x3 | 334.3 / 331.6 / 332.2 | **1583.1 / 1596.1 / 1593.2** | 66.9 to 67.2 / 3.26 to 3.51 | 1.0 to 1.1 / 4.9 to 5.3 | 28480 / 28476 / 29004 | **adopted**, see below |
| hot cells (`--kv-resident 40960`) | BASIN streaming on | 148 | 714.3 | 745.9 | 65.8 / 3.48 | 1.3 / 5.3 | 28816 | -52 %: rejected. It halves throughput by streaming experts, which trades expert residency for nothing; the +1 task (`codeedit-32-014`) is one task, not a signal |
| draft vocabulary | not applicable | | | | | | | the c072w engine has no runtime `--draft-vocab` (the flag text is only in a convert-time hint); the pack's list is fixed. rc line result (24K list neutral on the corpus) is in `step3_state.md` and not reused for F |
| host pool | not applicable | | | | | | | the c072w binary has no `--kv-ram-pool-mib`; all experts and KV are GPU resident (`placed cuda0 19.1GiB`, `kv ... elastic slots=6 ceiling=897024`). The KV host-pool settings exist only in the CROWN engine (D) |
| prefix cache | `--prompt-cache 2 --conversation-cache-mib 8192` (mtbench) | | | | | | 26472 | 22/22, avoided prefill 44.11 % with and without the flags (reuse is on by default), decode 552 vs 586 tok/s: no gain, not adopted |

mtbench tuning arms (22/22 validated in every arm; wall 140.9 to 142.6 s, which the 1.5 s settle after each of 97 steps dominates, so tasks/GPU-h ~ 560 cannot rank arms): control (job_mtbench_control, 2 runs) decode 585.9 / 585.1 tok/s, TTFT p50 0.099, p95 0.209, GPU peak 26474 / 26454 MiB; `--max-running 2` 600.0, 25672 MiB; `--prompt-cache 2 ...` 551.8, 26472 MiB; both 581.1, 25684 MiB; `--prefill 8192` 572.3 (second run 564.4), 25316 / 25324 MiB, TTFT p50 0.0994 / 0.0979. mtbench decode tok/s on 97 short requests spreads 551 to 600 across arms, which is the noise scale; no arm changed a validated count or a TTFT percentile by more than 0.01 s.

### Why `--prefill 8192` is adopted (and its cost)
- Validated set identical to the baseline on all three runs (147 tasks, same ids), total generated tokens identical (71,896), 489.1 generated tokens per validated task unchanged.
- tasks/GPU-h 1583.1 / 1596.1 / 1593.2 (mean 1590.8) against 1563.4 / 1569.2 / 1567.4 (mean 1566.7): +1.5 %, and the two ranges do not overlap.
- GPU peak 28.5 GiB against 29.6 to 29.9 GiB; minimum free 3166 to 3694 MiB against 2281 to 2540 MiB.
- Greedy outputs byte-identical to the default prefill: 15 of 15 single-stream replies (5 kinds x 3 repeats) and 10 of 10 prefix-workload steps in both cache modes.
- Cost: the 100K-token prompt prefills at 36.9K tok/s against 38.4K (TTFT 2.81 s against 2.70 s, +4 %); prompts of 8K and 32K are unchanged within 1 %. mtbench decode reads 564 to 572 against 585 tok/s (within the arm spread above).
- Not requalified: E4, tool and held-out gates were run on the default prefill (CR11/CR13) and were not rerun with `--prefill 8192`. Chunk size is not a numerics knob and every output compared here is byte-identical, but a deploy of this flag needs its own post-deploy check. F has no CROWN qualification either way.

## Benchmarks (selected default and matched controls only)
Controls: **F-native** = same engine and pack, `--spec 0` (the oc-c072w-A arm); **D** = CROWN engine `basalt-crown-rc-k8v5` with the same pack, `--spec 8 --drafter dflash2` (CR13 family D, the compatibility configuration); **D-native** `--spec 0`. All use `--kv nvfp4 --greedy --max-context 149504 --max-running 6 --vram-reserve-mib 1024` unless stated. The dense-pack families A, B, C are not controls here: CR13 rejected them and measured 0.61x to 0.73x of F.

### 185-task corpus (3 repeats each; `results/crown/CR14/corpus_f_fnat_d.json`, `corpus_f_prefill8192.json`)
Request lines: every run has 185 `sN done pp=.. tg=..` lines from the engine (`done_lines_ok`); a completed request is not a validated task.
| arm | validated (3 runs) | wall s | tasks/GPU-h | gen tokens / validated | accepted output tok/s | accept % | tok / window | TTFT p50 / p95 s | prefill tok/s | GPU peak MiB |
|---|---|---|---|---:|---:|---:|---:|---|---:|---:|
| **F tuned (`--prefill 8192`)** | 147, 147, 147 | 334.3, 331.6, 332.2 | **1583.1, 1596.1, 1593.2** | 489.1 | 215.1 to 216.8 | 66.9 to 67.2 | 3.26 to 3.51 | 1.0 to 1.1 / 4.9 to 5.3 | 34.6K to 34.8K | 28480 to 29004 |
| F deployed | 147, 147, 147 | 338.5, 337.2, 337.6 | 1563.4, 1569.2, 1567.4 | 489.1 | 212.4 to 213.2 | 66.9 to 67.0 | 3.50 to 3.51 | 1.1 / 5.0 to 5.9 | 33.8K to 34.0K | 29631 to 29890 |
| F-native (`--spec 0`) | 147, 147, 147 | 371.0, 371.3, 370.7 | 1426.3, 1425.4, 1427.7 | 489.1 | 193.7 to 194.0 | n/a | n/a | 1.1 / 4.9 | 33.8K to 33.9K | 29240 to 29303 |
| D (CROWN engine) | 145, 147, 147 | 389.8, 339.5, 338.1 | 1339.2, 1558.8, 1565.1 | 466.0, 489.1, 489.1 | 173.3, 211.8, 212.6 | 67.0 to 67.1 | 3.26 to 3.52 | r1 3.4 / 62.7; r2, r3 1.1 / 5.0 | r1 25.7K; r2, r3 33.9K | 29572 to 30046 |
Spec versus native on the same engine and pack: +9.8 % tasks/GPU-h on the corpus (1566.7 against 1426.5) at identical validated tasks. Every non-BASIN arm validates the same 147 tasks and generates the same 71,896 tokens. Draft tokens are not counted as output: "gen tokens" is the sum of the engine's `tg=` (accepted output) over 185 requests; draft acceptance is reported separately. Prefix reuse on the corpus is 0 % (9.76M prompt tokens, none reused: each task has a unique prompt). Peak and minimum free memory come from 1 Hz `nvidia-smi` in the pass (`pass.json gpu`). No `hit=` or `pcie=` field is printed in any of the 1,665 request lines of the nine F, F-native and D runs: all experts are VRAM resident, so there is no expert hit or miss and no routed-expert PCIe traffic to report.

### Family D repeats (finding, CR13 not edited)
CR13 rejected D on r1: 145 validated, wall 389.8 s, 0.854x of F (D1 and D2 of its frozen protocol). That run has TTFT p95 62.7 s and 25.7K prefill tok/s against 5.0 s and 33.9K in every other run, and differs from F in 8 ids: 5 that F validates and D did not (needle-128-002, toolcall-32-029, -051, -100, -123) and 3 that D validated and F did not (codeedit-32-014, toolcall-32-005, -093), the CR13 lists. Runs r2 and r3 (gpuq `20261213-041615-cr14-corpus-D-r2`, `-r3`, succeeded/pass) validate exactly F's 147 ids at 1558.8 and 1565.1 tasks/GPU-h (0.995x and 0.999x of F's mean). Cause of r1 not established (consistent with a cold first run of a new engine; not investigated further). D on the same pack does not improve accuracy (147), so it would not meet the accuracy objectives either; what it adds is the elastic and prefix machinery, which these workloads do not stress. Under the frozen protocol D1 and D2 now read 147 >= 147 and 1562 >= 1536 on r2 and r3; whether D enters the fallback chain is the selection step's call.

### Multi-turn benchmark (mtbench, `docs/crown/MULTITURN_BENCH.md`, 22 tasks, 97 requests, seed 1212; `results/crown/CR14/mt/`)
| arm | runs | validated | run wall s | decode tok/s | avoided prefill % | TTFT p50 / p95 / max s | GPU peak MiB | host HWM peak MiB |
|---|---|---|---|---|---|---|---:|---:|
| F deployed (control r1, r2) | 2 | 22/22, 22/22 | 141.4, 141.3 | 585.9, 585.1 | 44.11 | 0.099 / 0.209 / 1.15 | 26474, 26454 | 332 |
| F tuned (`--prefill 8192`) | 2 | 22/22, 22/22 | 141.6, 141.5 | 572.3, 564.4 | 44.11 | 0.099 / 0.208 / 1.19 | 25316, 25324 | 331 |
| D | 2 | 22/22, 22/22 | 141.5, 141.6 | 569.0, 570.8 | 44.11 | 0.099 / 0.211 / 1.17 | 26456 | 331 |
| F-native | 1 | 22/22 | 144.0 | 243.7 | 44.11 | 0.098 / 0.445 / 1.15 | 25722 | 332 |
| D-native | 1 | 22/22 | 143.9 | 246.9 | 44.11 | 0.098 / 0.479 / 1.15 | 25726 | 332 |
mtbench is saturated at 22/22 on every arm (as in CR13) and separates nothing but speculative from native decode (2.3x). Prefix reuse by request class (D run, engine lines): forks 94.1 % of prompt tokens avoided, tool turns 60.5 %, repeated context ("other") 74.6 %, the 44.6K-token long request 0 %, resume 0 %, short 0 %. The mtbench F and D engine lines pair 97 of 97 requests (`client_vs_engine_prompt_mismatches` 0).

### Single stream, aggregate, prefill (tool `tools/crown/cr14_stream.py`; jobs `-b`; `results/crown/CR14/stream/`)
Greedy, streamed, `reasoning_effort none`. Single = 5 prompt kinds x 3 repeats, `max_tokens` 384, one at a time. Aggregate = 12 mixed requests of `max_tokens` 256 at concurrency 2, 4, 6, accepted output tok/s = completion tokens / wall (checked against the engine's `generated` totals). Prefill = unique text prompts with a nonce first line, `max_tokens` 8, 2 repeats each.
| arm | single tok/s mean (min) | prose / code / json / reason / tool | draft accept % | agg 2 / 4 / 6 tok/s | TTFT single p50 / p95 s | prefill tok/s 8K / 32K / 100K | TTFT 32K / 100K s |
|---|---|---|---|---|---|---|---|
| **F tuned (`--prefill 8192`)** | 703.0 | 498 / 761 / 928 / 779 / 549 | 74.0 | 820 / 1155 / **1342** | 0.036 / 0.108 | 21.0K to 30.0K / 38.2K to 38.7K / 36.7K to 37.0K | 0.86 / 2.81 |
| F deployed | 720.1 (490.8) | 506 / 777 / 951 / 808 / 560 | 74.0 | 834 / 1169 / 1331 | 0.035 / 0.103 | 20.6K to 33.0K / 38.8K to 39.6K / 38.2K to 38.4K | 0.84 / 2.70 |
| F-native | 332.4 (322.5) | 332 / 333 / 333 / 331 / 333 | n/a | 474 / 740 / 901 | 0.034 / 0.101 | 21.6K to 32.9K / 38.4K to 39.9K / 38.3K | 0.84 / 2.67 |
| D | 719.5 (491.5) | 505 / 775 / 949 / 806 / 562 | 74.0 | 839 / 1176 / 1330 | 0.036 / 0.104 | 21.4K to 31.4K / 38.5K to 39.7K / 38.3K to 38.6K | 0.85 / 2.69 |
| D-native | 336.7 (326.1) | 336 / 336 / 338 / 337 / 337 | n/a | 474 / 664 / 873 | 0.036 / 0.102 | 20.6K to 32.4K / 38.3K to 39.5K / 38.4K | 0.84 / 2.66 |
Notes: the 8K prompt has a lower first-repeat rate (kernel warm-up; the second repeat is the steady rate). Draft acceptance 4055 of 5483 proposed in the single runs, the same count on all three speculative arms. Speculative output equals native output byte for byte on all 5 kinds (F spec vs F-native), and F equals D on all 15 replies in both modes. Native single stream is 332 tok/s (stretch 400), aggregate 1342 tok/s at six streams (stretch 2,000), so both stretch targets are missed. Server boot 15.1 to 15.6 s.
Memory and capacity: GPU peak 27.9 GiB (spec) and 27.1 GiB (native) with 1 Hz `nvidia-smi` over boot, decode and a 100K prefill; mean power 205 to 238 W, utilization 35 to 49 % (single streams do not fill the card; the corpus holds 91 % utilization and 517 W). Capacity from the server's own `[server] kv 0.1/6.3GiB cuda0 elastic slots=6 ceiling=897024` line: 6 slots of 149,504 tokens, a logical ceiling of 897,024 tokens, equal on F and D (the CROWN engine's 8.39M elastic mixed capacity needs BASIN flags, which this configuration does not use). Long-context admission: 147,186-token prompts and a 101.7K-token prefill complete on F and D.
PCIe: `nvidia-smi dmon -s t` over the whole run shows a 11.5 to 12.1 GB/s rx peak from the model load and a run mean of 0.3 to 0.7 GB/s rx and 0.07 to 0.15 GB/s tx. The tool does not separate load from decode. Decode-time expert PCIe is zero by construction (no expert is outside VRAM; the engine prints no `pcie=` on any request line), and I did not measure it separately.

### Long-context cross-fork prefix workload (`tools/crown/cr14_prefix_bench.py --plain`, from the CR-08 `prefix_bench.py` with the BASIN flags removed; jobs `cr14-prefix-*`)
Seeded repository context from the public Basalt tree (tree hash from `plan.json`), tool calls, two concurrent forks, compaction, repeated context, a history past 131,072 tokens (A2 147,038 tokens, A4 147,186), cache off against `--prompt-cache 2 --conversation-cache-mib 8192`, `--max-running 2`, `--spec 8 --drafter dflash2`, ctx 149,504. Reuse comes from the engine's `prompt N tokens = R reused + X read` lines.
| run | cache off: prompt tokens read, prefill s, TTFT sum s | cache on: tokens reused / read, avoided %, prefill s, TTFT sum s | long history A2 TTFT s (off / on) | A3 TTFT s (off / on) | verdict |
|---|---|---|---|---|---|
| F deployed prefill | 916,619 read, 26.22, 30.61 | 634,647 / 281,973, 69.24 %, 10.98, 19.43 | 4.211 / 0.201 | 4.097 / 0.043 | fail (guard) |
| F tuned (`--prefill 8192`) | 916,619 read, 26.28, 30.85 | 634,647 / 281,973, 69.24 %, 10.74, 19.34 | 4.250 / 0.193 | 4.181 / 0.042 | fail (guard) |
| D | 913,980 read, 26.02, 30.50 | 634,647 / 281,973, 69.24 %, 10.51, 19.44 | 4.175 / 0.198 | 4.059 / 0.042 | fail (guard) |
The job verdict is `fail` on all three, from one check, `guard_every_divergence_near_tie_or_pre_cr08`, and it is reported as failed: nine of ten steps differ between the cache-off and cache-on replies; six are near-ties under the cold logits (gap < 0.5 nats) and three are not: A2 (1.97 nats at the first token), B0 (0.79) and B1 (0.68). Every other check passes (all steps answered, control reuses nothing, forks and parent resumes reuse, repeat context reused, history past 131,072). What the evidence settles: the cache-on and cache-off replies of F and of D are **byte identical to each other for all 10 steps in both modes**, and F tuned equals F deployed for 10 of 10 in both modes. So the divergence is a property shared by both engines and independent of tuning, not a defect introduced by the CROWN engine or by `--prefill 8192`. CR-08 (`CR08_PREFIX_REUSE.md`) records the same property (a resumed prompt runs its last rows through the decode path, a cold read through the prompt path) and accepts it through a second clause that needs a pre-CR-08 reference run; no such reference exists for F (F is that class of engine), so the formal guard stays failed. What it does not settle: a 1.97-nat first-token gap is larger than rounding alone usually explains; I did not diagnose it. Treat it as an open limitation of cache reuse on both engines.
The totals' `decode_tok_s` in `bench.json` (98 to 481) are not decode speeds: the decode windows are 1 to 5 s of sequential single requests with idle time; use the stream table.

## Graders and evidence
- Corpus validation: `analyze.grade_one` (1.0 on every item); the same code reproduces the CR13 counts (F 147 on r1, r2, r3; D r1 145) before being used on new runs. A run counts only with 185 responses and 185 engine request lines.
- Tuning arms: the job compares the server's `spec=`, `max-running=` and (when given) `prefill=` with the arm's flags and records `line_mismatch` otherwise; the `kvres` arm and every other arm printed `ok`.
- Stream tool verdict fails on: boot failure, crash text, a missing `spec=`/`drafter=` in the server line, any error response, a request without an engine line, client versus engine generated-token disagreement (> 2 per request, totals for the aggregate), zero accepted drafts on a speculative arm, nonzero drafts on a native arm, a missing prefill line.
- Defects found and fixed in the first stream and prefix runs (jobs `20261213-052607-cr14-stream-*` and `cr14-prefix-*`, state unsuccessful, kept): the prefill prompts held 2 tokens per 4 characters (the 100K target was 200K tokens, HTTP 400), the log window mixed two files by byte offset (aggregate pairing), and `dmon` columns were read off by one (PCIe None). Fixed, resubmitted as `-b`; those results are the ones above. The prefix jobs' `fail` is the real guard result, not a harness defect (reproduced on three runs and two engines).

## gpuq jobs (state and verdict read from `gpuq status` and each job's `verdict` file)
| job | state | verdict | what it ran |
|---|---|---|---|
| 20261213-041422-cr14-tune-corpus | succeeded | pass | 8 corpus arms (s6, s4, mr4, mr8, pf8192, pf16384, pf32768, kvres) |
| 20261213-041422-cr14-tune-mt | succeeded | pass | 4 mtbench arms (pc2, mr2, pf8192, pc2mr2) |
| 20261213-041615-cr14-corpus-D-r2, -D-r3 | succeeded | pass | D corpus repeats |
| 20261213-041615-cr14-corpus-Fnat-r2, -Fnat-r3 | succeeded | pass | F-native corpus repeats |
| 20261213-052607-cr14-mt-D-spec, -mt-D-spec2 | succeeded | pass | D mtbench |
| 20261213-052607-cr14-mt-Fnat, -mt-Dnat | succeeded | pass | native mtbench |
| 20261213-052607-cr14-prefix-F-spec, -prefix-D-spec | unsuccessful | fail | prefix workload, guard fails (result above, not a defect) |
| 20261213-052607-cr14-stream-F-spec, -F-nat, -D-spec, -D-nat | unsuccessful | fail | first stream runs, tool defects above, superseded |
| 20261213-062645-cr14-stream-F-spec-b, -F-nat-b, -D-spec-b, -D-nat-b | succeeded | pass | stream, aggregate, prefill (used) |
| 20261213-063713-cr14-corpus-Fpf-r2, -Fpf-r3 | succeeded | pass | F tuned corpus repeats |
| 20261213-063713-cr14-mt-Fpf | succeeded | pass | F tuned mtbench |
| 20261213-063713-cr14-stream-Fpf | succeeded | pass | F tuned stream |
| 20261213-063713-cr14-prefix-Fpf | unsuccessful | fail | F tuned prefix workload, same guard result |
Reused, not rerun: corpus runs F r1 to r3 (`/var/lib/foxfire/overclock/a01/r1..r3/oc-c072w-D8`), F-native r1 (`oc-c072w-A`), D r1 (`crown-D`) from CR11/CR13; mtbench control r1 and r2 (`20261212-004740-mtbench-control-r1`, `-r2`, succeeded earlier). Raw run directories: `/var/lib/foxfire/crown/cr14/{tune,runs}/` on esnixi.

## Limitations
- Not CROWN-protocol qualified (accuracy 147 of 185 against 157; Gate v1 and v2 FAIL). Not changed by tuning.
- Stretch targets missed: tasks/GPU-h 1591 (2,000), native single stream 332 tok/s (400), aggregate 1342 tok/s (2,000).
- Prefix reuse changes greedy output against a cold read at 9 of 10 steps, 3 of them beyond a near-tie, identically on F and D. Open.
- `--prefill 8192` is a measured +1.5 % and not deployed or requalified (E4, tools, held-out use the default prefill).
- Decode-time PCIe, hit and miss are not measured separately (nothing is outside VRAM in this configuration); capacity beyond 897,024 logical tokens needs the CROWN engine's BASIN flags and was not benchmarked here.
- D r1 was an outlier of unknown cause; one outlier in three D runs and three F runs.

## Reproduction
`tools/crown/jobs/job_cr14_*.sh` (wrappers generated by `tools/crown/cr14_mkjobs.sh`, sourcing `job_cr14_run.sh` and `job_cr14_tune.sh`) are rsynced to `/var/lib/foxfire/crown/cr14/jobs/`, tools to `.../tools/`; submit with `gpuq submit NAME SCRIPT --cap SECONDS`. Reports: `python3 tools/crown/cr14_report.py RAW LABEL=DIR ...` (RAW holds `work/cases-qwen4.pkl`). Result files: `results/crown/CR14/` (`tune_corpus.json`, `corpus_*.json`, `mt/`, `stream/`, `prefix/`).
