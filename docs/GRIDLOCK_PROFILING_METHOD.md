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
