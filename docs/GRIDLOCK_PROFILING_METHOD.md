# GRIDLOCK lower-overhead profiling method

Code: `tools/wildfire/profiling_plan.py` (recipe, overhead gate, clean-shutdown check), `tools/wildfire/gen_gridlock_cells.py --lowoverhead-out FILE` (the control and profiled cells), `tools/wildfire/gridlock_trace.py analyze --workers N` and `tools/wildfire/gridlock_critical_path.py` (analysis). `tools/wildfire/campaign.py` is unchanged.

## Why
The Campaign G Nsight Systems traces (`gl-trace-s0-up`, `gl-trace-mtp2-up`) ran about 3x slower than the untraced arms (L6 aggregate decode 54 and 104 tok/s against 161 and 225), used node-level graph tracing with `--trace=cuda,nvtx,osrt`, started 75 s after launch for 150 s, and both servers were killed after the stop grace (`returncode -9`). Under the rule below they are `diagnostic_only`. They say which path ran. They are not a performance reference.

## Recipe (decisions table, `profiling_plan.RECIPE`)
| Decision | Rule | Reason |
|---|---|---|
| Warm before collection | `--delay` is at least the time from server start to the end of the warm burst, read from the unprofiled control's timeline | Cold initialization (weight load, graph capture) is not decode |
| Bounded interval | `--duration` covers one representative decode interval, default 30 s, at most 60 s | Overhead and trace size grow with the interval; decode is stationary |
| Domains | `--trace=cuda` only. No osrt, no nvtx. `--sample=none --cpuctxsw=none --cuda-memory-usage=false` | The critical-path classes need CUDA API, kernel and copy activity only |
| Graph tracing | `--cuda-graph-trace=graph` for the reference-candidate pass. Node level only in a separate pass labelled `diagnostic_only` before it runs | Node tracing multiplies activity records on a decode path that is 100 % CUDA graph |
| Scheduler events | The engine's event log is collected in the same interval on CLOCK_MONOTONIC. Iterations come from it, not from GPU busy periods | A busy-period split cannot tell one iteration from two |
| Matched control | The unprofiled arm runs the identical workload: prompts, output budget, seed, concurrency, precision, residency, flags. Same decode-active accounting (`gridlock_accounting.py`) | A profiled rate is only comparable with a rate measured the same way |
| Slowdown reported | Profiled / unprofiled rate and its inverse are reported with every trace | The overhead is a result |
| Clean shutdown | SIGINT stop, `[server] stopped` in `server.stdout`, `server_stop.returncode` 0, `killed_after_grace` false, profiler report finalized | A killed server leaves an unflushed trace and no shutdown evidence |
| Overhead gate | ratio >= 0.80 (slowdown at most 1.25x): `quantitative`. Otherwise, or with no control, or without clean shutdown: `diagnostic_only` | Diagnostic evidence is never a production-performance reference |
| Native counters first | Each question below is answered from the scheduler-event field when it exists. The trace answers only what no counter does | A counter costs microseconds per iteration; a trace multiplies run time |

The 0.80 limit is written in `profiling_plan.OVERHEAD_LIMIT_RATIO` before any lower-overhead trace exists.

## Questions and the native counter that replaces the trace
| Question | Trace method | Scheduler-event field | Status |
|---|---|---|---|
| Iteration boundaries | GPU busy periods split at 200 us | `iter, t_ns, t_end_ns` | emitted (`gridlock_trace.py` reads it) |
| Active and serviced sequences | the cell's concurrency | `active, serviced` | emitted |
| Verification rows per sequence, packed rows | none | `rows` | emitted |
| Target invocations | router launches / layers | `target_calls` | emitted |
| CUDA graph replay | kernels with a graph id | `graph` | emitted |
| Expert union, routing occupancy | none | `expert_union, routing_occupancy` | emitted |
| Prefill work | prefill kernel families | `prefill_tokens` | emitted |
| Why the host synchronized | CPU sync span, reason unknown | `sync_reason` | planned (stage C) |
| State snapshot and commit | D2D copies | `state_snapshot, state_commit` | planned (stage C) |
| Kernel path eligibility | kernel names | `path_eligibility` | planned (stage C) |

"Emitted" means the analyzer reads the field from an event log. "Planned" fields answer nothing until the engine writes them into an evidence file.

## Procedure
1. Run the unprofiled control cell (`gl-lo-ctl-<arm>-up`). Take the warm time and the decode-active rate from its report.
2. Freeze the profiled cell (`gl-lo-trace-<arm>-up`) with `--delay` from step 1.
3. After the run: `gridlock_trace.py analyze --workers 16 --sqlite ...` and `gridlock_critical_path.py --sqlite ... --cell <profiled cell dir> --unprofiled-tok-s X --profiled-tok-s Y --label quantitative` (use `--label diagnostic_only`, the default, when the evidence is not expected to qualify). The tool exits 2 on a `quantitative` request the evidence does not support. `gridlock_report.py` refuses a trace analysis that claims `quantitative` without matching `label_evidence`.
4. Report the slowdown next to the label. Over the limit, the trace stays in the evidence set as `diagnostic_only`.

## Parallel analyzer
`analyze --workers N` returns the document of the serial analyzer exactly. Iterations come from a numpy pass over the kernel table. Each worker then reads only its own time slice (default 8 iterations) from an indexed copy of the sqlite and runs the serial per-iteration function on it. The copy goes under `/tmp` (or the system temp directory) only, and the raw sqlite is opened read-only and never written. Other locations are refused (`index_copy`).

## Correction 2 (WILDFIRE II): the capture end terminated the server
The recipe above bounded the capture with `nsys profile --duration=N` and stopped the server with SIGINT sent to the profiler's child. `nsys profile --kill` defaults to `sigterm` and signals the application's process group when the session ends, so the end of the capture ended the server. Campaign G's two traces ended with `returncode -9`; Campaign H's trace cells lost requests the same way. The frozen Campaign G and H trace cells carry no `--kill` option (`profiler_lifecycle.killing_wrapper_defect` flags every one). Their labels stay `diagnostic_only`, which this correction does not change. Campaign H's trace repeats also ended before the 32 s capture start at Campaign H speed (3 bursts of 2 sessions at 2.5 s), a second reason those cells could not have captured decode.
Installed on esnixi (read-only): Nsight Systems 2026.3.2.476 (`cuda13.4-nsight_systems`) and 2026.1.3.425 (`cuda13.3-nsight_systems`, the pin of `pins/nsight.lock`), neither on `PATH`. Both list `profile --capture-range=none|cudaProfilerApi|nvtx|hotkey`, `--capture-range-end=none|stop|stop-shutdown|repeat[:N]|repeat-shutdown:N` (default `stop-shutdown`), `--duration`, `--delay`, `--kill=none|sigkill|sigterm|N` (default sigterm), `--stop-on-exit`, `--wait=primary|all`, `--session-new`, `--export`, and the subcommands `launch`, `start`, `stop`, `shutdown --kill=`, `cancel`, `sessions`, `export`.
Measured on the pinned 2026.1.3.425 on gremlin-1 with a CPU-only dummy process (no GPU, no engine, files removed afterwards): without `--kill` the application received SIGTERM at the end of `--duration` (return code 143, process gone); with `--kill=none` it kept running after the capture ended, `.nsys-rep` and `.sqlite` were written, SIGINT to the application itself ran its own handler and ended `nsys` with return code 0, and SIGINT sent to the `nsys-launcher` process left the application running. Therefore: the recipe uses `--kill=none` (and no other new option), and the explicit shutdown signals the server process, not the profiler (`profiler_lifecycle.ProfiledServerProc`, `agent_load.py --profiled-server-argv0`).
A profiled cell is eligible for evidence only when `profiler_lifecycle.evaluate` reaches every state: startup and warmup, capture start, representative active decode (any decode active in at least 0.30 of the capture window and the nominal number of sessions overlapping for at least 0.80 of that time), capture stop with the server alive, every request complete and valid, explicit clean shutdown, export. A truncated cohort or a server that died is `diagnostic_only` and never a rate. The matching unprofiled control and the 0.80 overhead ratio are still required for a qualified throughput.
