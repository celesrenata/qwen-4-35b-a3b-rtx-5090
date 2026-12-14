# Benchmark methodology

All GPU work went through `gpuq` (one job at a time; the runner stops the serving engine for a job and starts it again when the queue is empty). The harnesses are the established ones, with release-level extensions where the old ones had no coverage. Nothing was tuned during the release benchmark and no result was selected from repeated runs.

| Measurement | Tool | How |
|---|---|---|
| Native and speculative decode, C1 to C16 | `tools/release/rel_bench.py` (from `tools/crown` `cr14_stream.py`) | The server boots with the profile's exact arguments (`--spec 0` and no drafter for native). At each concurrency C, `max(12, 3 × C)` mixed requests (prose, code, JSON, reasoning, tool prompts; 256 output tokens; reasoning off; greedy; streamed). Accepted output tokens = completion tokens of successful requests. Draft proposals are not counted. Aggregate = tokens / wall; per-session = tokens / (wall − time to first token); time per output token = 1 / per-session rate. Acceptance = drafts accepted / proposed from the engine's own `prompt N tokens ...` lines; tokens per window = the server's `dl=` field. |
| Prefill, warm prefix, memory, loans | `rel_bench.py` phase P | Unique-nonce prompts of 8K, 32K, 64K, 100K, 128K and 250K tokens, sized with the server's own `count_tokens`. Each is sent cold, then identically again. Prefill speed is the engine's own tok/s for the read; reused tokens are the engine's count; loans are `a read lends cache slots` lines inside the request window; VRAM, host MemAvailable and power come from the 1 Hz telemetry. |
| Expert-sized host-to-device copies | `tools/phoenix/jobs/job_h_nsys.sh` | Nsight Systems CUDA trace of one cold 32K read on a fresh server. |
| 16 × 262,144 occupancy | `basin_capacity.py` via `job_cr15_cap.sh` | 16 sessions each filled to 262,144 total tokens (prompt + completion exactly accounted), all decoding at once; the engine's own ledger, counters and a PCIe/VRAM/host sampler. |
| Retrieval, isolation, cancellation, admission, restore | `tools/phoenix/conc_probe.py` | One boot; 16 sessions with distinct needle prompts at about 247K tokens, graded per project name; a miss carrying another session's code counts as contamination. Phases: A concurrent retrieval, R restore of phase-A prompts after all slots filled, B cancel two in prefill, E cancel two in decode (closed after 3 tokens), Q 17 simultaneous requests, C cold then warm, X exact context boundary. |
| Engineering corpus | `inkbench_d.py` via `tools/release/job_corpus.sh` | 185 tasks, closed-loop clients (6 = the historical setting, 16 = release concurrency), graded by `tools/crown/t2_taskdiff.py` (a task validates only when every graded item scores 1.0). Reasoning and completion tokens come from the responses' usage. |
| D3 / D4 | `job_cand_d.sh` | D3: spec 0 against DFlash2 depth 8 on five request kinds at concurrency 1 and 6, replies compared by hash. D4: eight critical tool tasks twice, gate-v3 grader. |
| Layer 5 | `tools/phoenix/layer5` via `job_layer5.sh` | bubblewrap-confined harness as `nobody`; frozen final split, used once per finalist. Reused from earlier F8-D runs, not repeated. |
| OmniRoute | `tools/release/omniroute_release_validate.py` | Through the real endpoint, unique nonces in every body so the identical-request cache cannot answer for the engine. |
| Power and thermals | `tools/phoenix/telemetry.sh` | `nvidia-smi` once per second: SM and memory clocks, temperature, board power, throttle reasons, utilisation, VRAM; `/proc/meminfo` MemAvailable and SwapFree. Energy = the sum of the 1 Hz power samples over the interval. This is GPU board power only. CPU utilisation was not sampled. |

## What was reused

| Item | Source | Why valid |
|---|---|---|
| F8-D outgoing reference (corpus 148 × 3, 1,628.4 tasks/GPU-h; stream 705.1 tok/s single; native 334.7) | `results/foxfire/stream_F8D.json`, `stream_native_F8N.json`, `docs/leviathan-ascendant/FP8_DEFAULT_QUALIFICATION.md` | same hardware, same day, matched back to back; complete identities |
| E4 retrieval (708 / 703 / 704) | `results/foxfire/e4_*.json` | same numerics; E4 boots single-slot servers |
| Layer 5 | `results/foxfire/l5_*` | F8-D; labelled as such |
| Earlier F8-H ring corpus runs (148, 366.0 and 367.3 s) | `docs/leviathan-ascendant/PROFILE_H_RECOVERY.md` | same engine and ring setting; shown beside the release run |

## Not comparable across harnesses

The release decode sweep (`rel_bench.py`) uses 256-token replies and wall-clock aggregates. The older `cr14_stream` probe used 384-token single-stream replies and the engine's own rate. For example, F8-H single-stream decode reads 687.5 tok/s there and 640.8 (engine) / 648.6 (client, per session) tok/s here. Compare numbers only within one harness.

## Defects found and fixed in the probes during this release

The occupied-context probe was corrected three times before the numbers in this release were taken (prompt length calibrated on one seed; a warm-prefix phase that reused evicted prompts; an exact-boundary phase that ignored the engine's 8-token reserve). The results reported are from the corrected probe. The 16-session probe's two decode-abort sessions were counted as errors by the probe's tally; they are deliberate cancellations and are reported as such.
