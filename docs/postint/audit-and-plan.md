# POSTINT: #1980 audit, #1981 and #1887 notes, matched GPU comparison plan

Status: prepared, nothing run on a GPU. Source audited on a scratch tree on gremlin-4 (`/tmp/pi-audit/t` = upstream `a8c99e07` + `patches/basalt/series.integrated`, GNU patch, no rejects). Line numbers below are that tree's. Upstream SHAs: `upstream-shas.md`. Candidate engines and store paths: `build-identities.md`.

**No GPU run starts until the owner or the orchestrator starts the comparison, and only after the integrated baseline has been measured.** Nothing in this document or in `tools/postint/` starts an engine. `tools/postint/submit.sh` refuses without the integrated baseline's positive completion marker (`AFTER`, default `.agents/tasks/foxfire-integrated/gpu-done.json`; that file does not exist yet) and without `tools/infra/gpu_gate.py` (only on branch `integrated`).

## Findings in one place

1. #1980's four mechanisms exist in our engine as the issue describes, but only the row-count graph set and the host-mediated draft handoff can matter, and only with speculation on. With `--spec 0` the verify window is always R = number of sessions, so exact-row capture, eviction and the draft handoff are all quiet. A decision cell must be speculative.
2. The DFlash2 draft pass in the integrated engine has no CUDA graph at all (`dflash2.cpp` contains zero `Graph` calls). #1850 (solo) and #1843 (batched) add one. That is the draft-launch cost the issue points at, and it is measured by the PI-DF2 on/off arms, not by the mechanisms above.
3. The existing scheduler events already answer most of #1980 without nsys: graph keys and capture windows (`graph`), tagged syncs (`sync`), graph MiB (`kpath`) and window start/end on the Nsight clock (`iter`). `tools/postint/mech_verdict.py` turns them into the four verdicts, with the nsys critical-path JSON as the optional fourth input.
4. Rows per expert: the `expert` category (patches 0017/0023, in the integrated engine) already records, per window, a histogram of rows per (layer, expert) with bins `1, 2, 3-4, 5-8, 9+` and the window maximum. That is enough to test the DP8 trigger (above 8). `tools/postint/rpe_analyze.py` aggregates it. The category is perturbing (40 extra graph nodes), so it is its own arm.
5. The integrated engine's MTP is R0M-KV's own older MTP, not MTP1207 (`.agents/tasks/foxfire-integrated/build.md`, "MTP1207 pack decision"). The directive's "integrated MTP1207" therefore cannot be matched on R0M-KV today. This plan compares against the integrated MTP actually shipped and says so in every table. The owner should confirm that substitution before the run.
6. #1843's batched graph is captured only when at least 450 MiB of VRAM is free (`--exp df_graph_min_mb`, default 450) and silently falls back to eager otherwise. An arm without the log line `captured batch draft graph` is invalid, not a null result.
7. #1981 is a four-line protocol change (two extra fields on the `CONV` line and `/metrics`). OmniRoute has no Basalt `/metrics` consumer today. Note in section (b).
8. #1887 is recorded as a future selective-compression option and nothing else. Section (c).

## (a) #1980: source audit and the cheap measurement

### Audit table

| Mechanism | What the integrated engine does | Where | Can it matter at six agents? |
|---|---|---|---|
| Exact-row graph capture | The verify window is captured per exact packed-row count R, key `bkey(R)` (R in the high word, `ar_off_` bit 63). A first window of a new R captures the verify graph and a commit graph; no bucketing or padding. | `verify.hpp:540` (`bkey`), `:527` (`exec_bm_`); `batch_capture.cpp:16-70` (`capture_batch`); `batch_execution.cpp:62-70` | Only with speculation. R = sum of the serviced sessions' window widths, so six sessions at `--spec 8` can visit many R values (cap `kVerifyMaxT` = 256 rows, `verify_kernels.hpp:24`). Each new R costs a device sync, a capture, an instantiate, an upload sync (`batch_capture.cpp:24`, `:79`, tagged `graph_capture`). Nominal room per R: 28 MiB (`kBatchGraphBytes`, `batch_execution.cpp:32`); the real figure is `graph_mib` in the `kpath` record. |
| Graph eviction | Only on pressure: when `graph_room(28 MiB)` fails or instantiate hits out-of-memory, the least recently used R (not the current, not `last_t_`) loses its verify and commit graphs after a `cudaDeviceSynchronize`; the log line is "the device is full: the N-row batch window's graphs are given up for the M-row one's". | `batch_capture.cpp:157-175` (`evict_batch_graph`), `batch_execution.cpp:65-70`; recency `bm_used_` (`verify.hpp:529`) | Only if VRAM is tight. At 16K context with all experts resident it should not fire; at the 256K cells of the integrated qualification it might. An eviction followed by a later recapture of the same R is the thrash case. |
| Per-round host synchronization | Per verify window: `window_result` sync (`batch_execution.cpp:271`) because the host needs the sampled rows to decide acceptance and the next tokens (a real data dependency). `state_commit` sync (`:331`; with batch speculation it lands in the next window's `commit_settle`). `accept_readback` only for sampled requests (`:373`). Tagged sites and their correctness role are in `docs/FOXFIRE_SCHEDULER_INSTRUMENTATION.md`. | as listed | The window_result sync is unavoidable without a device-resident accept loop (that is the fourth mechanism). The question is how much GPU idle sits behind these syncs: the critical-path class `extension_upper`. |
| Draft-to-verify handoff | Host-mediated. `draft_batch` runs the draft pass (no graph, per-kernel launches) and copies ids and confidence to pinned host buffers with `cudaMemcpyAsync` D2H (`dflash2.cpp:823-975`). `take_batch` does one `cudaStreamSynchronize` on the first read (`dflash2.cpp:977-986`), called from `QfnSession::draft_end` (`qfn_session.cpp:277`), after which the host builds the next window's tokens and the verify window uploads them H2D. The first read is deferred so the host's per-slot work overlaps the drafter, and the previous window's commit settles right after it (`:277-281`). The caller is `batch_round.cpp:658,815,1174`. The tokens are not consumed on the device. | files as listed | Yes in principle: one host round trip per speculative round that a device-resident handoff would remove. Its size is bounded by the gap between consecutive windows. |

Not in scope of the issue but visible in the audit: #1850 and #1843 change the draft pass only (a per-session graph for solo, a per-slot-set graph for batched). Neither changes the handoff or the syncs above. They are independent of the four mechanisms and are judged by their own on/off arms.

### Cheap measurement

Inputs come from the integrated six-agent cells. The integrated workflow captures nsys for them (`profiling_plan.py` recipe: `--trace=cuda`, `--cuda-graph-trace=graph`, `--kill=none`, bounded interval after warmup, clean shutdown, overhead ratio at least 0.80). Ask that cell to also set, in the same run:

```
BASALT_QWEN4_SCHED_EVENTS=<cell>/events.jsonl
BASALT_QWEN4_SCHED_CATEGORIES=iter,rows,graph,sync,kpath     # host only, no graph change
```

and to be speculative (`--spec` above 1 with a drafter). If the integrated nsys cell is `--spec 0`, M1, M2 and M4 cannot be decided from it (the verdict prints `NO_SPECULATION_IN_CELL`). Every arm that `tools/postint/run_arm.sh` runs already writes these events, so the baseline arms `int-mtp-n6` and `int-df2-n6` in session PI1b give M1, M2 and M4 verdicts even without nsys.

Commands, all CPU-only, after the run:

```
python tools/wildfire/sched_events.py summarize CELL/events.jsonl --json CELL/sum.json
python tools/wildfire/gridlock_critical_path.py --sqlite CELL/trace.sqlite --events CELL/events.jsonl --cell CELL --workers 16 --json CELL/cp.json   # nsys cell only
python tools/postint/mech_verdict.py --events CELL/events.jsonl --engine-log CELL/engine.log [--critical-path CELL/cp.json] --json CELL/mech.json
```

Thresholds, fixed here before any run (`tools/postint/mech_verdict.py`; tests in `tests/postint/test_mech_verdict.py`):

| Id | Question | Measured from | Material if | Otherwise |
|---|---|---|---|---|
| M1 | Exact-row capture | `graph_mode == capture` windows, `graph_capture` sync ns, `kpath.graph_mib` | capture windows at least 1% of windows, or `graph_capture` sync at least 1% of window wall, or summed `graph_mib` at least 1024 | not material |
| M2 | Graph eviction | engine log lines containing "given up for" | at least one | not material (UNKNOWN without the log) |
| M3 | Per-round host sync | `gridlock_critical_path` classes: `extension_upper` share, `blocked` share (its own `CP_THRESHOLDS`: 0.05 and 0.02, unchanged) | `extension_upper` at least 0.05 or `blocked` at least 0.02: candidate for a causal on/off test, never a removal recommendation | not material (UNKNOWN without nsys) |
| M4 | Draft-to-verify handoff | `between_window_share` = idle between consecutive windows (gaps under 50 ms) / (gaps + window time), from `iter` records | below 0.05 not material; 0.05 to 0.15 candidate (read M3 and the PI-DF2 on/off arms); at least 0.15 material likely | |

`between_window_share` is an upper bound: it also contains the draft pass's real GPU work and the commit. A value under 0.05 therefore closes the question for both a device-resident handoff and a draft graph. Implementing any of the four mechanisms needs M-verdicts of "material" or "candidate" in the integrated speculative six-agent cell **and** a matched gain from the PI-DF2 arms. Otherwise the answer is no change, which is the directive's default.

### Rows-per-expert capture cell (DFlash2, for the archived DP8 conditional)

Trigger (from branch `tensorfire:tools/tensorfire/archive/README.md`): DP8 is conditional above about 8 rows per expert; measured gain over BASE 7.5% at 16 rows/expert and 17% at 32; crossover between 8 and 16; earlier observed routes never exceeded 4 rows/expert (MTP-shaped windows).

- Cell: session `tools/postint/sessions/PI0-rpe.cmds`: `rpe-df2-n6` (the run to read), `rpe-mtp-n6` (reference), `rpe-df2-n2`. Each is `run_arm.sh` with categories `expert,iter,rows` on the INTEGRATED engine, six or two agents of the F-06 mix, `--drafter dflash2`. Arm outputs `events.jsonl` and `rpe.json`.
- Analysis: `python tools/postint/rpe_analyze.py events.jsonl [more.jsonl] --json rpe.json`. It sums the bins over windows, reports the maximum, the share of windows whose maximum exceeds 8, and a lower bound on the share of routed entries that sit on experts with more than 8 rows (`9 x pairs in bin 9+ / entries`, a floor because the bin is open ended). Per window row count too.
- Verdict, fixed before the run: `NOT_REACHED` (max at most 8 in every window, DP8 stays archived), `RARE` (some window above 8, entry share floor below 0.10, stays archived), `REACHED` (floor at least 0.10 over at least 200 windows: run the DP8 microbench at the observed occupancy and read the expert kernels' share of the verify window in the nsys cell before any dispatch change), `INSUFFICIENT` (fewer than 200 windows).
- Limits stated up front: the `expert` category adds a counting kernel per MoE layer and one extra copy and sync per window, so no throughput or nsys timing from this arm is ever reported. The histogram has one open bin (9+), so it cannot say whether the 9+ experts sit at 9 or at 30 rows; the per-window maximum bounds that. If the verdict is `REACHED`, a finer histogram would be an engine change and needs its own decision.
- Expectation (not a result): at six sessions the packed rows per window are a few dozen at most and the routing is spread over 256 experts per layer, so a long tail above 8 would need strongly skewed routing. Treat this as a hypothesis the cell tests.
- Verified here: `tests/postint/test_rpe_analyze.py` (synthetic records). No real record has been read.

## (b) #1981 idle-slot cache metrics for OmniRoute (note only)

What it is (PR #1981, head `814db9adf4261869bd485170719bcc98d26a50ee`, one commit, 7 files, no CUDA): the engine's `CONV` protocol line gains `slot_parked=N slot_bytes=N`, and the server's `GET /metrics` JSON object `conversation` carries them next to the existing `parked`, `bytes`, `evictions`, `refused`, `restored`, `restored_ms`. `slot_*` are subsets of `parked` and `bytes` (conversations held by idle batch slots, which sit in RAM outside `conversation-cache-mib`). Parked RAM is bounded by `conversation-cache-mib` plus the larger of that budget and `max-running` x the largest image. The integrated engine does not have it; it merges cleanly onto upstream main and touches no kernel, so it is independent of every other candidate.

How OmniRoute would consume it (OmniRoute fabric at `http://127.0.0.1:20128`, `/api/health` ok and `/v1/models` 200 when checked; no change made):
- Basalt `/metrics` is JSON, not Prometheus text. OmniRoute's telemetry layer (`src/shared/topology/telemetry/providers/`: prometheus, grafana, influxdb2 adapters with a fixed metric allowlist in `metricMapping.ts`) has no Basalt adapter and no field for conversation-cache or RAM-parking state. The allowlist today covers GPU utilisation, VRAM, temperature, power and `runtime_output_tokens_total`.
- Using it needs a small new poller for `/metrics` (GET, fixed path, SSRF-guarded like `fleetMetricsHttp.ts`) plus allowlist entries. Gauges: `parked`, `bytes`, `slot_parked`, `slot_bytes`. Counters: `evictions`, `refused`, `restored`. `restored_ms` is the last restore latency, not a rate.
- Useful signals: `bytes` and `slot_bytes` against the host's RAM budget (a node close to its parked-RAM bound will refuse new parkings: `refused` rising); `slot_parked` as the count of idle sessions whose KV could be restored without re-prefill, which supports sticky routing of a conversation back to the node that holds it; `restored_ms` as the cost of that choice.
- Cost and risk: low. Not worth doing before there is more than one Basalt node behind the fabric or a measured RAM-pressure problem on the single card host. Recommendation: stage C-1981 later as a no-risk observability candidate, and do the OmniRoute adapter only when a routing decision needs it.

## (c) #1887 STQ-Trellis (record only)

PR #1887 (draft, head `f9eb62fc339eb354711e619c63b78a44f59f8268`, 6 commits, 34 files) adds variable-rate expert support (an EXL3-style trellis path: `exl3_kernels`, `expert_source`, loader and verify-window changes). Recorded as a future selective-compression opportunity, nothing more.
- No pack replacement. The existing 2-bit packs are reported by upstream to diverge substantially in numerics; R0M-KV stays. Not a candidate in this campaign.
- It is broad (loader, `verify/lifecycle.cpp`, `record_moe.cpp`, `serve/tiers.cpp`, `kv.cpp`, `memory.cpp`), so it overlaps the integrated series in the places BATCH-A and bounded MTP touch. It would need a hand port, not a rebase.
- Revisit only if (1) a memory need appears that R0M-KV cannot meet (for example more resident experts at the pooled-capacity limit), (2) selective use is possible, meaning a subset of tensors or layers at lower rate, and (3) it passes the R0M-KV fidelity gate (`tools/integrated/compare_r0mkv.py`, KLD and flip thresholds) per tensor group on our corpus. Its decode kernels are a different expert path from the NVFP4 grouped kernels, so speed is unknown and TENSORFIRE W4A4 expert work is not reopened by it.

## (d) Matched GPU comparison plan (prepared, not run)

### Gate and prerequisites (owner or orchestrator, in this order)

1. The integrated baseline has been measured and its completion marker exists (`AFTER`).
2. Merge branch `integrated` into `postint` (brings `tools/integrated`, `tools/infra/gpu_gate.py`, and the 47d614f drivers). `git merge-tree` shows one textual conflict, in `flake.nix` (both branches add attributes); resolve it by keeping both sets. The series and patch files merge cleanly.
3. Import the five engine closures to esnixi (`nix-store --export OUT | ssh root@esnixi nix-store --import`, owner's step per `build-identities.md`): INTEGRATED `6inkjaaw...` (already there), PI-UNITY `4iw0fxsj...`, PI-DF2 solo `d6vav58s...`, PI-DF2 batched `108yyhb7...`, PI-I8HEAD `n0i5fsh6...`. `tools/postint/env.sh` fails fast if one is missing.
4. Set `SM` (the MTP `--spec` the integrated baseline's MTP cell used; placeholder 4) and `SD` (DFlash2 `--spec`, 8) and `MTPW` (the baseline's `--mtp-window`, 0 = unbounded) in the environment before submitting. They are read from `tools/postint/env.sh` defaults otherwise.
5. Build the identity bench without a GPU on a gremlin (`tools/postint/unity/build.sh`, CUDA 13.5) and place `mma_unity_bench` at `/root/integ/bin/` on esnixi.
6. Confirm the substitution in finding 5 (integrated MTP in place of MTP1207).
7. Submit one session at a time: `tools/postint/submit.sh NAME tools/postint/sessions/FILE.cmds [CAP]` (default cap 9000 s). It reuses `session_remote.sh`: `flock /run/foxfire-gpu.lock`, deadman timer, `inkling2-rtx` stopped, restored and verified (unit identity `d1d79869788401f4`, `/v1/models`, 575 W), at least 1024 MiB free VRAM before each command. Exclusive GPU ownership is preserved; no two sessions overlap.

### Common settings (every arm unless a row says otherwise)

Pack R0M-KV (`$KVP`), `--kv nvfp4 --greedy --gpu 0 --max-context 16384 --max-running 6 --vram-reserve-mib 1024`, FP32 indexer, `BASALT_QSA_FP8_BUDGET_MULT=1`. Workload: `tools/wildfire/agent_load.py` sustained loop, the F-06 mix (graded 8K coding, tool-selection and structured tasks plus `novel_code`), `--seed 20260101 --warmup 30 --measure 240 --drain 30`, agents 1, 2, 4, 6, same workload files in every arm. One fresh server per arm. Per arm `run_arm.sh` also writes `events.jsonl` (host categories `iter,rows,graph,sync,kpath`), `proposals.jsonl`, `smi.csv` (every 0.5 s), `engine.log`, `ctpvms.json`, `mech.json`, `report.json`. Command shape (printed without running by `DRY_RUN=1 OUT=/tmp/x bash tools/postint/run_arm.sh TAG ENGINE AGENTS SPEC DRAFTER EXTRA`):

```
agent_load.py --base-url http://127.0.0.1:18190 --out $OUT/TAG --agents N --seed 20260101 --warmup 30 --measure 240 --drain 30 \
  -- $ENGINE/bin/basalt serve $KVP --python $PY --port 18190 --max-context 16384 --max-running 6 --spec S --kv nvfp4 --greedy --gpu 0 --vram-reserve-mib 1024 [--drafter D] [EXTRA]
```

Candidate and control engines differ only in the store path and the `--exp` switch.

### Sessions

| Session | File | Arms (one boot each) | Purpose |
|---|---|---|---|
| PI0 | `PI0-rpe.cmds` | INTEGRATED, DFlash2 n=6 and n=2, MTP n=6, category `expert` | rows-per-expert (section a). Own arm, no throughput claim. Can run before or after the others. |
| PI1a | `PI1a-df2-vs-mtp.cmds` | n=1: INT MTP, INT DFlash2, PI-DF2 batched on, batched off (`--exp df_batch_graph=0`), PI-DF2 solo on, solo off (`--exp dflash2_graph=0`); n=2: the first four; INT MTP repeat last | DF2 vs MTP, graph on/off, solo graph at one session |
| PI1b | `PI1b-df2-vs-mtp.cmds` | n=4 and n=6: INT MTP, INT DFlash2, PI-DF2 batched on, batched off; INT MTP repeat last | same at 4 and 6 sessions |
| PI2 | `PI2-i8head.cmds` | n=1 and 6: INT MTP, PI-I8HEAD screen on, same binary `--exp mtp_i8screen=0`, screen on again | full-request benefit of the screened INT8 head |
| PI3 | `PI3-unity.cmds` | `mma_unity_bench --identity`; `run_tf.py` rows for INTEGRATED, PI-UNITY, INTEGRATED again; spec 0 decode at n=1 and 6 for INT, PI-UNITY, INT | numerical identity and decode delta |
| PI4 | `PI4-rollback.cmds` | `correct.py` speculative boot and `--spec 0` boot of the same binary for PI-DF2 batched (six slots), PI-DF2 solo (one slot), PI-I8HEAD, and INTEGRATED DFlash2 | rollback, isolation, snapshot restore |

Estimated GPU time is not measured: PI1a about 11 boots, PI1b about 9, PI2 8, PI3 6 plus two `run_tf`, PI4 8 boots of a few minutes each, PI0 3 boots. Cap each session by `CAP`; the wrapper aborts cleanly on the cap.

Run order if the owner wants the cheapest decisive path: PI4 (a failing rollback ends a candidate), PI1b, PI2, PI1a, PI3, PI0.

### Metrics and how each is computed

| Metric | Source |
|---|---|
| Decode at 1/2/4/6 sessions | `report.json` `aggregate_tok_s`, `per_agent_tok_s`, `window_s`; arms differ only in engine and switch |
| Committed tokens per verification ms | `python tools/postint/ctpvms.py --events E --proposals P`: sum of `committed` ids over proposal records / sum of (`t_end_ns` - `t_ns`) over `iter` windows. Whole run; arms use the same prompts; `capture_windows` shows graph first-use cost |
| Acceptance | same tool: sum `accepted` / sum (`T` - 1) over windows with `T` > 1; also the server `acc=` in done lines |
| Output throughput, full request | `report.json` `aggregate_tok_s`, `validated_tasks_per_gpu_hour`, `ttft_ms` and `latency_ms` p50/p95. Graded tasks must pass the same checkers in every arm |
| Memory | `smi.csv` minimum free and peak used; engine-log VRAM-after-load line; `kpath.graph_mib`; for PI-I8HEAD the load-time delta against INTEGRATED (upstream states 25 MiB) |
| Rollback correctness | PI4, then `python tools/integrated/correct_compare.py $OUT/a-<name>` on the Mac: speculative output equals the `--spec 0` output of the same binary for every canary prompt, six-session isolation (own canary only, equal to the solo answer), snapshot restore (second answer equals first). Any first-diff is a failed candidate |
| Graph really captured | engine log has `captured batch draft graph` (PI-DF2 batched) or `captured the solo draft graph` (solo); the on/off pairs must differ in that line, otherwise the arm is invalid |
| Screen really on | PI-I8HEAD on arms: `kpath.head_screened` true and the engine-log line "draft head: its ... leading rows screened through a 2-bit copy"; off arm absent |

### Decision rules (fixed before any run)

- Noise band: the repeat arm (INT MTP at the end of PI1a/PI1b; the second screen-on arm in PI2; INT again in PI3). A difference counts only if it exceeds both 2% and twice the repeat's spread. Anything else is "no measured effect".
- A candidate earns its place only with a matched gain at the sessions where it is meant to work, no regression at other session counts beyond the noise band, acceptance not lower by more than 1 point (except where the candidate changes drafts by design, then it is reported), a passing PI4 verdict, and `min free VRAM` still at least 1024 MiB.
- PI-DF2 batched: at least +3% aggregate tok/s at one or more of n = 2, 4, 6 against both INTEGRATED DFlash2 and its own off arm, graph confirmed captured. PI-DF2 solo: same rule at n = 1 only; it does not apply to batched windows. The two are alternatives and are never run in one binary.
- DFlash2 vs MTP: report both at each n on the same prompts and pick per n by aggregate tok/s and validated tasks per GPU-hour; DFlash2 replaces MTP at a session count only with a gain beyond the noise band. The community claim that DFlash2 loses to MTP at long context is not tested here (16K context).
- PI-I8HEAD: gain is judged on the full request, same binary, screen on against off, at n = 1 and 6. Upper bound to compute from the baseline events before reading the result: gain at most (draft steps per round x 42 us) / mean window plus gap time (the upstream warm-head figure is 82.4 to 39.8 us; `mech.json` gives mean window and gap). Acceptance may move because the screen changes which drafts are made; the target still verifies every draft. Adopt only if the full-request gain exceeds the noise band and acceptance does not fall by more than 1 point.
- PI-UNITY: prefill-only change (`gr_up_mix_q` F8, `unity-findings.md`); no decode or verify kernel is eligible. Adopt only if (1) `mma_unity_bench --identity` reports bit identity of plain and unity-scale MMA, (2) `tools/postint/xident.py tf/int-a tf/pu` reports every score row byte-identical and the INTEGRATED-vs-INTEGRATED control `xident.py tf/int-a tf/int-b` does too (if INTEGRATED differs from itself, bitwise identity is not usable and the KLD of PI-UNITY against INTEGRATED must sit inside the INTEGRATED-vs-INTEGRATED spread), (3) decode at n = 1 and 6 with `--spec 0` is inside the noise band (expected delta zero), and (4) prefill throughput from the cold bursts' `pp=... t/s` done lines does not regress. The instruction-rate claim (plain QMMA at half the unity rate) is read from the same bench JSON; the SASS evidence is compile-level only so far.
- #1980 mechanisms and the DP8 question are decided by the section (a) thresholds, not by this table.

### What stays unsettled until data exists

The baseline's MTP spec and bounded window; whether R0M-KV's int8 MTP head is eligible for the screen (needs the pack's draft vocabulary: R0M-KV carries `mtp/draft_vocab`, to be confirmed by the `head_screened` field); whether INTEGRATED reproduces itself bitwise run to run; and whether the 450 MiB batched-graph gate is met at six sessions with the integrated pooled allocation.

## Files added (branch `postint`)

`tools/postint/rpe_analyze.py`, `mech_verdict.py`, `ctpvms.py`, `xident.py`, `run_arm.sh`, `submit.sh`, `env.sh`, `sessions/PI0..PI4*.cmds`; tests in `tests/postint/` (11 passed). No engine change, no patch change, no GPU run.
