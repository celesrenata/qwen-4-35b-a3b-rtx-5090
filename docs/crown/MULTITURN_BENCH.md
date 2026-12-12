# CROWN multi-turn productivity benchmark (mtbench)

Amendment II section 2 (and DIRECTIVE section 11): a compact, deterministic, automatically graded benchmark of Menagerie/Kiro style agent work. It sits beside the 185-task corpus and does not replace it. **The 185-task corpus, its tools and its results are unchanged.** Nothing under `tools/integrated/inkcmp`, `tools/ascend` or `tools/overclock` was touched, and no engine was changed.

Code: `tools/crown/mtbench/`. Jobs: `tools/crown/jobs/job_mtbench_{control,crown}.sh`, `submit_mtbench.sh`.

## What it measures

Per run and per scenario, all in `result.json`:

| Metric | Source |
|---|---|
| validated tasks, pass rate with Wilson 95% interval, per-scenario counts | graders (below) |
| validated tasks per GPU-hour | `validated / (run wall s / 3600)`. Run wall is the first request sent to the last response plus the 1.5 s read-back settle after each step, so it counts the time the GPU was held. Server boot is excluded; `..._incl_boot` adds it. |
| prompt tokens, reused tokens, read tokens, avoided prefill %, prefill s, decode s, decode tok/s | the engine's own `basalt serve: prompt N tokens = R reused + X read in T ms ..., G generated in D ms ...` lines. Totals sum every line in the run's log window, so they do not depend on request pairing. |
| client prompt tokens | `usage.prompt_tokens` from the stream, kept only as a cross-check (`client_vs_engine_prompt_mismatches`) |
| reuse by request class (short, long, fork, resume, tool, other) | engine lines paired to requests: first by equal prompt length, then by order (`paired_by_order` counts those) |
| TTFT p50, p95, max, sum, n, overall and by class | client: time to the first content or tool-call event of the stream |
| wall time | run wall above, plus boot seconds |
| VRAM | `nvidia-smi` at 1 Hz: peak and mean `memory.used`, minimum free, power mean and max, energy in Wh (trapezoid), mean utilization |
| host memory | `/proc/<pid>/status` summed over the server's process tree at 1 Hz: peak `VmRSS`, `VmHWM`, `VmLck` (pinned). From the engine lines: the last `KV ledger ... host X MiB committed|pinned`, the last `pool X of Y MiB committed`, and the counts of `host K/V share` and respell lines. |

Engine-line patterns are copied from the crown-mem track's `prefix_log.py` (`/var/lib/foxfire/crown/mem/jobs/` on esnixi, not in this repository) into `enginelog.py`. The same `prompt N tokens = R reused + X read` format string is in the c072w and crown-mem binaries, so one parser serves both engines.

## Repository and task set

`repogen.py` generates a synthetic Python-style project from a seed (default 1212): 90 modules, constants, 3 to 6 functions each (the function returns a unique tag string), one or two classes, cross-module imports. No public or private source is used. The answer to every question is recorded while the text is written and recomputed independently in the tests. The tree digest is pinned (`ea9b920d...` for seed 1212).

Tools over the repository (`read_file`, `read_many`, `grep`, `list_dir`) are pure functions with a defined error string for a bad path. Scripted turns carry the tool call and its real result in the history. Live loops run the same functions when the model makes a call.

Scenarios:

| Scenario | What it exercises |
|---|---|
| S1 `repeat_context` | 4 conversations share one 12-file system message and ask two different questions each |
| S2 `sequential_tools` | 3 scripted sessions of 4 turns (assistant tool call, tool result, a question about it) and 3 live loops: the model must emit a `read_file` or `grep` call (at most 4 rounds); the call's tool and path or pattern are graded |
| S3 `forks` | 2 parents with 2 turns, then 3 concurrent forks off the parent's first turn, then the parent's third turn, which must still be right (copy-on-write integrity) |
| S4 `park_resume` | 4 sessions of 6 files each, parked behind 8 and then 12 unrelated short sessions, resumed twice |
| S5 `compaction` | 2 sessions of 6 questions, a compaction request (the model writes 6 `FACT n:` lines), then a fresh session that has only the model's own summary and is asked 3 of the questions |
| S6 `mixed_long_short` | one request of about 48k estimated tokens (a `read_many` result) with 6 short questions sent while it prefills |

Every question ends "Reply with one line `ANSWER: <value>`". Requests are greedy and streamed with `max_tokens` of at most 160 (64 for short ones, 300 for compaction) and `reasoning_effort: "none"`. Tool schemas are sent on live turns only. Replies are resubmitted into later turns as the model wrote them.

`python3 tools/crown/mtbench/tasks.py --describe` (token counts are the planner's chars/3 estimate over the oracle replies; the engine's counts are what runs report):

```
scenario            task           turns  reqs  est prompt tok
S1 repeat_context   S1.c1              2     2           16812
S1 repeat_context   S1.c2              2     2           16809
S1 repeat_context   S1.c3              2     2           16810
S1 repeat_context   S1.c4              2     2           16809
S2 sequential_tools S2.s1              4     4            5514
S2 sequential_tools S2.s2              4     4            5287
S2 sequential_tools S2.s3              4     4            5695
S2 sequential_tools S2.live1           1     2              96
S2 sequential_tools S2.live2           1     2              77
S2 sequential_tools S2.live3           1     2              94
S3 forks            S3.p1              6     6            6189
S3 forks            S3.p2              6     6            6270
S4 park_resume      S4.gapA            8     8            5803
S4 park_resume      S4.gapB           12    12            8671
S4 park_resume      S4.s1              3     3           12542
S4 park_resume      S4.s2              3     3           12370
S4 park_resume      S4.s3              3     3           11438
S4 park_resume      S4.s4              3     3           12655
S5 compaction       S5.k1             10    10           19725
S5 compaction       S5.k2             10    10           18233
S6 mixed_long_short S6.long            1     1           49652
S6 mixed_long_short S6.short           6     6            4075
total               22 tasks       94    97          251626
plan sha256 6736e1d461870a626ef264f9c43043a2f754a27ddd3dddd64d768c4a8ba2dea5  repo digest ea9b920de9737bf5483f78ffe638032484d4a4424f155bd17eebf0250fb68608  seed 1212  plan v1 repo v1
```

## Grading

`graders.py`: each graded turn gets per-item scores in [0,1]; the turn score is the minimum; a task is validated only when every graded turn scores 1.0 (the corpus convention in `analyze.py`). For an answer turn the last line that starts with `ANSWER:` is extracted and compared exactly (paths, tags, names and integers are case-sensitive). The placeholder `<value>`, an echoed question, an empty reply, a right value inside prose and a truncated reply all score 0. A compaction turn has one item per required fact: the `FACT n:` line must contain the fact's value as a whole token. A live turn adds `call_tool` and `call_arg` items. For S3 the parent's third turn is part of the task.

Negative controls (`test_graders.py`): for every turn of the real plan the oracle reply scores 1.0, and five corruptions score below 1.0 (empty, echo, prose, neighbouring value, truncated); wrong or missing tool calls and a wrong fork parent fail. The runner repeats a self-check before it trusts a run (`grader_self_check`).

## Verdict

The job verdict is `pass` when the harness worked: the server booted and exited cleanly, every planned turn ran, at least one request succeeded, no crash or `ERR` line in the log, engine lines were found for all successful requests, and the grader self-check passed. It does not require every task to validate, since the run is a characterization. Whether prefix reuse happened is reported (`reused_tokens`, `reuse_by_class`) and judged in the comparison.

## Determinism and comparison

The workload is a pure function of `(seed, generator version)`. `result.json` records the workload sha256, the repo digest, the seed, the engine and pack sha256, the full server command line and a sha256 of every reply. A later prompt depends on the replies before it, so two runs agree only while the engine is deterministic.

`python3 tools/crown/mtbench/compare.py A/result.json B/result.json` reports: workload hash equal, per-task validated vector equal, reply sha agreement rate, token totals equal or diverging, and the first diverging request. It exits 0 when the workload hashes and the validated vectors are equal. `python3 tools/crown/mtbench/report.py [LABEL=]result.json ...` prints one markdown table across runs.

## Engine configurations

The runner has no engine logic. Only the job scripts carry configuration, and speculation follows each engine's own configuration.

| Run | Engine | sha256 of `bin/basalt` | Flags |
|---|---|---|---|
| control | `/nix/store/gwhkwybh9kp07q4585b5fz79j5vg5lkg-basalt-qwen4-oc-c072w-0.7.2` | `9450ff8aceb5086230654e7d0724700e9d8cabdb9072bc9ac616744f052cd7e5` | `--max-context 149504 --max-running 6 --spec 8 --drafter dflash2 --kv nvfp4 --greedy --gpu 0 --vram-reserve-mib 1024`, `BASALT_QWEN4_PROMPT_WHOLE=1`, pack `$KVP` |
| crown-mem | `/nix/store/ni50hbaq2a5wlk2jm3g1yb0fil0x3fp9-basalt-qwen4-crown-mem-0.7.2` | `1f210cba261d365725b9ee5c25655953072023a7b02a903377351a0b652da063` | `--max-context 262144 --max-running 2 --kv nvfp4 --greedy --gpu 0 --vram-reserve-mib 1024 --eos-ids 248046,248044 --prefill 16384 --kv-resident 40960 --expert-profile $PROF --prompt-cache 2 --conversation-cache-mib 8192 --kv-ram-pool-mib 24576 --spec 0`, plus the CR-08 environment (`BASALT_QWEN4_BASIN_STATS=1`, `BASALT_QWEN4_BASIN_FORCE_TIER=1`, `BASALT_QWEN4_PROMPT_WHOLE=1`, `BASALT_QWEN4_NATIVE_WINDOW_ROWS=1`, `BASALT_QWEN4_AS04_LANE1_WS=1`, `BASALT_QWEN4_AS04_LANE1_VMM=1`, `BASALT_QWEN4_AS04_SPEC_ROWS=1`, `BASALT_QWEN4_AS04_GRAPH_MIB=0`) |

The crown-mem row is from `docs/crown/CR08_PREFIX_REUSE.md` on branch `crown-mem` (the R9 engine, `prefix_bench.py` mode `on_pool_on`). Setting `CROWN_ENV=<env file>` makes the crown job use another pinned engine (`crown-final.env` pins `3d0d664d`). Both hashes were re-read on esnixi when the jobs were written, and the flags `--prompt-cache`, `--kv-resident` and `--kv-ram-pool-mib` appear in the crown binary. The c072w binary has no `--kv-ram-pool-mib`, so the control job does not pass it. The control job runs without `--prompt-cache` or `--expert-profile`, as deployed.

## Running it

On the Mac (CPU only): `python3 -m unittest discover -s tools/crown/mtbench -p 'test_*.py'`. The tests run the whole runner against a stdlib mock server and a fake `bin/basalt`.

On esnixi: `tools/crown/jobs/submit_mtbench.sh` rsyncs the tools and jobs to `/var/lib/foxfire/crown/mtbench/` (no `--delete`) and prints four `gpuq submit` commands (control r1, r2, crown r1, r2, each `--cap 3600`). It runs none of them. Each job writes `/var/lib/foxfire/crown/mtbench/runs/<control|crown>/<gpuq job dir>/` with `result.json`, `responses.jsonl`, `graded.json`, `server.out`, `cmd.txt`, `hash.txt`, `pack.sha256`, `engine.path`, `vram_after.txt`. Read job states with `gpuq status`. The expected size is about 100 requests and 250k to 400k prompt tokens, a few minutes of GPU time per run.

## Limits

- A later prompt depends on the replies before it, so different engines (or a non-deterministic one) see different later prompts. Compare validated counts and reuse, not prompt identity.
- Live tool loops depend on the model's tool-call format and are the most fragile tasks.
- S4 and S6 token counts depend on the tokenizer; the plan's estimate is chars/3.
- Warm and cold runs can differ numerically (CR-08 documents this); the benchmark reports task validity, not byte identity.
- GPU numbers on one machine from one or two runs. This is a characterization, not a promotion decision, and it does not replace the 185-task corpus.

## Validation runs

Four runs, one seed (1212), one pack (`Qwen4-35B-A3B-NVFP4.basalt`, sha256 `713ac2fb...`), workload sha256 `6736e1d4...`, repo digest `ea9b920d...`. Submitted through `gpuq` after `submit_mtbench.sh`; all four jobs succeeded on attempt 1 with no harness defect, so nothing was fixed or resubmitted. Control is c072w (`9450ff8a`, deployed flags). Crown is the crown-mem engine with prefix reuse (`1f210cba`, flags from CR08_PREFIX_REUSE.md: `--prompt-cache 2 --conversation-cache-mib 8192 --kv-ram-pool-mib 24576 --kv-resident 40960 --spec 0`). A characterization, not a promotion decision.

| Run | gpuq job | State | Verdict | Validated | Tasks/GPU-h | Prompt | Reused | Read | Avoided % |
|---|---|---|---|---|---|---|---|---|---|
| control r1 | 20261212-004740-mtbench-control-r1 | succeeded | pass | 22/22 | 559.96 | 231385 | 102058 | 129327 | 44.11 |
| control r2 | 20261212-004740-mtbench-control-r2 | succeeded | pass | 22/22 | 560.37 | 231385 | 102058 | 129327 | 44.11 |
| crown-mem r1 | 20261212-004740-mtbench-crown-r1 | succeeded | pass | 22/22 | 539.79 | 231385 | 102058 | 129327 | 44.11 |
| crown-mem r2 | 20261212-004741-mtbench-crown-r2 | succeeded | pass | 22/22 | 540.41 | 231385 | 102058 | 129327 | 44.11 |

| Run | TTFT p50 s | TTFT p95 s | Wall s | VRAM peak MiB | Host RSS peak MiB | Host locked MiB | Energy Wh |
|---|---|---|---|---|---|---|---|
| control r1 | 0.099 | 0.209 | 141.44 | 26474 | 280.8 | 0.0 | 3.92 |
| control r2 | 0.098 | 0.208 | 141.34 | 26454 | 281.5 | 0.0 | 3.911 |
| crown-mem r1 | 0.112 | 0.398 | 146.73 | 25802 | 281.5 | 0.0 | 4.58 |
| crown-mem r2 | 0.112 | 0.398 | 146.55 | 25802 | 280.7 | 0.0 | 4.537 |

Determinism (`compare.py`, 97 requests each): control r1 vs r2 and crown r1 vs r2 have equal workload hash, equal per-task validated vectors, reply sha agreement 1.0, equal token totals and no divergence. Control r1 vs crown r1 also agree on all 97 reply shas.

Findings:
- Both engines validate 22/22 tasks, with identical prompt, reused and read token counts (44.11 % of prompt tokens avoided). On this workload crown-mem's prefix reuse does not avoid more prefill than c072w.
- crown-mem is about 3.6 % slower in tasks per GPU-hour (540 vs 560), with a higher TTFT p95 (0.40 vs 0.21 s), 0.7 GiB less peak VRAM and about 0.6 Wh more energy per run.
- Host memory: RSS peak is about 281 MiB on both and locked (pinned) host memory reads 0.0 MiB on both, including crown-mem with `--kv-ram-pool-mib 24576`. The server logs of crown r1 hold no `host K/V share` line, so this workload never exercised the shared host-chunk path and the pinned figure does not characterize it.
- No run failed or was incomplete.
