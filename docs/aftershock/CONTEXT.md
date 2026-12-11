# AFTERSHOCK working context (for agents picking up AS work)
> **esnixi access: always `ssh root@192.168.133.3`** (key auth from this Mac). The `celes` login cannot read /var/lib/foxfire or use gpuq; never try to fix that with groups or sudo.


Repo (Mac): `/Users/celes/sources/celesrenata/qwen-4-35b-a3b-rtx-5090` (branch `main`, commit locally, never push).
Flake worktree: `.worktrees/overclock` (branch `overclock`). Engines are built from patch directories in `.worktrees/overclock/patches/overclock/<name>/` (git format-patch files) applied on upstream Basalt 0.7.2 via flake helpers `ocDirs`, `ocEngine`, `mkCandidate` (see `flake.nix`, attributes `basalt-as-hk`, `basalt-as-hk-tests`, `basalt-as03-bench`). The flake builder copies committed state: commit in the worktree before building.

Upstream Basalt clone: `/Users/celes/work/basalt-up`. Worktree `/tmp/wtc` holds branch `as01` (c072w commits + HAWKEYE port + narrow verifier) and `as03` (as01 + int8-row bench). Make new branches/worktrees off `as01` for new engine work; export with `git format-patch` into a new patch dir.

## Build and import
- Build on the Gremlin workers: `.venv/bin/python tools/infra/sched.py build $PWD/.worktrees/overclock ATTR...` (from the repo root; log shows the store path).
- Import to esnixi: `python3 /tmp/import_from_log.py LOG` (wraps `/tmp/imp.sh HOST OUT`). Gremlin gcroot cap 40 ("refusing: 40 roots already"): remove old `~/gcroots-foxfire-infra/loop-*@2026-12-1[01]` on the gremlins. esnixi engine roots: `/var/lib/foxfire/gcroots/`.
- Gate each job on the engine binary's sha256.

## esnixi (192.168.133.3, ssh root@)
- RTX 5090 (170 SMs, SM120a). GPU work only through gpuq: `/var/lib/foxfire/gpuq/bin/gpuq submit NAME SCRIPT --cap SECONDS` (also `status`, `log`, `wait`). Jobs write a verdict `pass`/`fail` to `$GPUQ_JOB_DIR/verdict`; the verdict must come from measured fields, never unconditional.
- Job prologue: `. /var/lib/foxfire/nw01/scripts/env_nw01.sh` (sets `SERVE_PY`, `PROF`, stops the primary), `export BASALT_QWEN4_PROMPT_WHOLE=1`.
- Pack: `/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt`. Serve python: `/nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env`.
- Shell quirk: complex heredocs over ssh are sometimes rejected; write scripts locally and scp them.

## Engines
| engine | store path | bin sha256 |
|---|---|---|
| c072w (control, deployed) | `/nix/store/gwhkwybh9kp07q4585b5fz79j5vg5lkg-basalt-qwen4-oc-c072w-0.7.2` | `9450ff8aceb5086230654e7d0724700e9d8cabdb9072bc9ac616744f052cd7e5` |
| INTEGRATED (0.7.0 + HAWKEYE) | `/nix/store/6inkjaawc0b8m87fh6s1w7ck49wjq5il-basalt-qwen4-integrated-0.7.0` | `430c86247ef03fe404245e8d183da8b896ad50b2216ab85f296717ed0ae1df9c` |
| as-hk (c072w + HAWKEYE port + `BASALT_QWEN4_NATIVE_WINDOW_ROWS`) | `/nix/store/axk3slkrb2bvh2pxaxbbbj04g67lmirb-basalt-qwen4-as-hk-0.7.2` | `3e3040f9a345fa469a0260ed82845e61fa6b62ce945cf9bc8b260fe68833c702` |

Deployed flags (c072w): `--max-context 149504 --max-running 6 --spec 8 --kv nvfp4 --greedy --gpu 0 --vram-reserve-mib 1024 --drafter dflash2 --health-loading 503`.

## Tools (repo)
- `tools/overclock/`: `mkjob.py` (corpus arm jobs: `--extra=`, `--env`, `--out`), `spec_probe2.py` (throughput + greedy equivalence), `prefill_probe.py`, `telemetry.py`, `deploy_smoke.py`, `graph_gaps.py`, `idle_attrib.py`.
- `tools/ascend/`: `nsys_decode.py` (`--graph-trace graph|node`, `--spec`, `--drafter`), `a02_attrib.py`, `capacity_exact.py` (six-session capacity; `--eos-ids 248319` forces full occupancy).
- `tools/aftershock/state_probe.py` (isolation, reuse/parking, cancel, retrieval), `tools/aftershock/jobs/`.
- Corpus collection: `RAWDIR=.agents/tasks/overclock/raw BASE=/var/lib/foxfire/aftershock/a01 tools/ascend/a01_collect.sh r1 TAG`.
- argparse quirk: pass engine flags as `--extra=--flag` / `--server-extra=--flag` (with `=`), never `--extra "--flag"`.

## Source landmarks (Basalt 0.7.2)
- Solo verify: `src/models/qwen4exp/decode/verify/execution.cpp` (`Verifier::run_begin` ... `cudaGraphLaunch(ar_off_ ? exec_nr_[T] : exec_[T], cs_)`, `run_end` = `cudaStreamSynchronize`), batch: `batch_execution.cpp`. Serve loop: `src/program/serve/decode_loop.hpp`, `session_engine.cpp`. T == 1 windows run the GDN state in place (`in_place_run_`).
- GDN mid chain: `src/models/qwen4exp/kernels/mid_chain.cu` built for A3B via `mid_chain_a3b.cu` (`mkmid_a3b`), geometry in `attn_chain_kernel.cuh` (`make_geo`, `P_SLOTS=4`, `OFF_PRED=87040`, `SMEM_MAX=101376`, CT=512). Int8-row weights are type `kNativeI8Row` = 1001: codes `[n_out][n_in]` then one FP32 scale per row. Per GDN layer on R0M-KV: `attn_qkv` 8192x2048 + `attn_gate` 4096x2048 + `ssm_out` 2048x4096 INT8, about 33.6 MB; measured ~30.1 us/call, about 66% of DRAM peak.
- Bench: `tests/models/qwen4exp/kernels/mid_chain_parity.cpp`: `--a3b-bench` (Q6_K), `--a3b-bench-i8` (int8-row, branch `as03`), `--a3b-parity`.
- Memory: `cache_size.cpp`, prompt-read loan (3.02-3.28 GiB, "a read keeps its buffers in X GiB of memory of its own"), `window_graph_bytes`.

## AS-01 measured so far (2026-12-09)
`/var/lib/foxfire/aftershock/cap/*/capacity_exact.json` (EOS enabled, so some sessions ended early):
- as-hk FP8 + narrow verifier, native: six decoding at once, min_expert_slots 10240, no pool waits; peak 31,040 MiB.
- as-hk FP8 + narrow verifier, DFlash2 depth 8: six at once but experts evicted to 9,743 slots (497 short); depth 4: 9,668.
- as-hk FP8 without narrow verifier, native: 10240 resident, six at once.
Rerun with `--eos-ids 248319` queued as `as01-cap2` (output `/var/lib/foxfire/aftershock/cap2/`).

## Updates for LEVIATHAN agents (2026-12-10)
- Full AFTERSHOCK results: `docs/aftershock/AFTERSHOCK_REPORT.md` (+ per-item docs). AS-06 combined evaluation jobs are running in gpuq
  (`a06-*`, outputs `/var/lib/foxfire/aftershock/a06/{r1,r2,r3,eq,state,cap,qual}`); the orchestrator collects them. Do not cancel them.
- More engines: as03e (c072w + AS-03 PAD+HALF) `/nix/store/fg0jwpvbc6bccfgvd0zpmlla176s4sws-basalt-qwen4-as03-eng-0.7.2` sha `e2e03f19f2bcea38f5964f0b6eb6d347983122c64f07bb4918d1a0b408d6c73e`;
  as04 (as-hk + memory switches) `/nix/store/a28a987wqbh3s6m609a4cnnxlkcwak1d-basalt-qwen4-as04-0.7.2` sha `102da19f…63eb`;
  as-up1 (as-hk + #2123 + #2118) `/nix/store/1nga9c5nk3f0bm9qiyl9q83nrl9jc6jb-basalt-qwen4-as-up1-0.7.2` sha `f6667d8f…6049`;
  as-trace (as-up1 + `BASALT_QWEN4_QSA_TRACE`) `/nix/store/f5lc09fb6qpcnah718r8c1h7d8jd3ihs-basalt-qwen4-as-trace-0.7.2` sha `6c49ee43…6a65`;
  **arm F (current best combined candidate)** = as-hk + as04 + as03e + #2123: flake attr `basalt-as06-f`, patch list `asF` in
  `.worktrees/overclock/flake.nix`, `/nix/store/7yi0zzqvnbqyqcbnhn8z6hsjzn885gpq-basalt-qwen4-as06-f-0.7.2` sha `dcf154e893d83193d1327252237d97392bad4ccd2055e0b9dd3a441086f3c619`.
  Env for F: `BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0`.
- Basalt branches in /Users/celes/work/basalt-up: `as01` (HAWKEYE + nwr), `as-up1` (worktree /tmp/wt-up1: + #2123, #2118, QSA trace),
  `as03k` (AS-03 kernel), `as02` (launch-ahead, closed negative), as04 branch (memory switches). New work: own worktree + own branch.
- The flake worktree `.worktrees/overclock` (branch `overclock`) is shared: other agents commit there too. Prefer your own qwen worktree
  off `overclock` and fast-forward at the end; if you commit in `.worktrees/overclock` directly, re-read flake.nix first and add only
  your own attribute lines.
- QSA selection trace: engine env `BASALT_QWEN4_QSA_TRACE=FILE` (format in `qsa_trace.cpp`, patch dir `astrace`); runner
  `tools/aftershock/trace_run.py`; analyser `tools/aftershock/qsa_trace_analyze.py` (numpy; run on esnixi with
  `/nix/store/4dr4iyc0j48m4f899afvjrdg39fld7sp-python3-3.12.16-env/bin/python3`); raw traces `/var/lib/foxfire/aftershock/trace/*/qsa.trace`;
  real source corpus `/var/lib/foxfire/aftershock/tracecorpus`. PCIe bench `tools/aftershock/pcie_bench.cu` (build command in its job file).
- BF16 reference (read-only): `/var/lib/foxfire/quality/qwen4-35b-a3b/` (+ `SHA256SUMS`), job pattern `tools/aftershock/jobs/job_qref.sh`, `docs/aftershock/NUMERICAL_REFERENCE.md`.
- gpuq: `gpuq submit` prepends `export GPUQ_JOB=… GPUQ_JOB_DIR=…` to the copied script; never overwrite a queued job's `cmd` file wholesale.
  A verdict file that is not exactly `pass` counts as unsuccessful. NixOS changes: switch only at a job boundary with
  `tools/aftershock/switch_at_boundary.sh` (holds the GPU lock).
- Corpus arms: `tools/overclock/mkjob.py` (`--extra=` with `=`; harness adds `--vram-reserve-mib 1024`, extra flags appended override it);
  collect with `RAWDIR=… BASE=… tools/ascend/a01_collect.sh RUN TAG`.
- Capacity: the serve layer ends replies on chat-template stop tokens regardless of `--eos-ids` and refuses `logit_bias` beside other
  slots; capacity jobs retry attempts until six exact (see `tools/aftershock/jobs/job_a06_cap.sh`).
- Hardware: see `docs/leviathan/DIRECTIVE.md` (hardware amendment). PCIe Gen4 x16; host DRAM ~32 GB/s STREAM triad at 4 threads.
