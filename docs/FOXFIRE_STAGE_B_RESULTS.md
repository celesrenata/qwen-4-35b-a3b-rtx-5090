# FOXFIRE Stage B results: parallel analyzer parity and critical-path decomposition
Base `ab10666`. CPU only. `tools/wildfire/campaign.py` is unchanged.

## Parallel analyzer parity
`gridlock_trace.py analyze --workers 16` returns the serial analyzer's document, every per-iteration field included, from time slices read by a process pool. The raw sqlite is opened read-only. The index copy lives under `/tmp`.

| input | serial reference | parallel result | wall time (16 workers, first run incl. index copy) |
|---|---|---|---|
| 4 synthetic fixtures (batched, per-session, prefill-blocking, graph-lost), with and without the event log, 1, 2 and 3 workers, 1 to 1000 iterations per shard, forced long-span path | `analyze` | identical JSON (pytest) | n/a |
| Campaign G `gl-trace-mtp2-up` | recorded `analysis/trace-mtp2.json` | identical document: 1707 iterations, busy 4070.333859 ms, kernel sum 5826.364783 ms, median iteration 3.503678 ms, idle 0.012, host sync 0.720, graph 1.00 | 4.8 s |
| Campaign G `gl-trace-s0-up` | recorded `analysis/trace-s0.json` | identical document: 5123 iterations, busy 28352.257374 ms, kernel sum 31891.239801 ms, median iteration 3.1367 ms, idle 0.017, host sync 0.295, graph 1.00 | 15.2 s |

Shard independence on the real MTP2 trace: 4 workers with 200 iterations per shard and 16 workers with 3 per shard give identical output. Both real-trace parity tests skip with a stated reason when the sqlite is absent.

## Critical-path decomposition of the two Campaign G traces
Label `diagnostic_only` for both: servers were killed after the stop grace (`returncode -9`), no matched unprofiled control exists for the same interval, and the traces ran about 3x slower than untraced arms. Shares are of the analyzed interval (the sum of iteration spans). Verdict `no_removal_recommended` for both.

| trace | iterations | host sync union | fraction of sync overlapping GPU work | overlap | exposed | dependency | blocked | host scheduling | extension lower | extension upper |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| s0 | 5123 | 0.2950 | 0.9827 | 0.2899 | 0.0051 | 0.0682 | 0.0029 | 0.0256 | 0.0285 | 0.0307 |
| mtp2 | 1707 | 0.7209 | 0.9890 | 0.7130 | 0.0079 | 0.0228 | 0.0071 | 0.0281 | 0.0352 | 0.0360 |

Reading: almost all host synchronization time overlaps GPU execution (98.3 % without speculation, 98.9 % with MTP2). The reported 29.5 % and 72 % sync shares are mostly host waits on useful GPU work. GPU idle that can lie on the critical path because of a sync or of host scheduling is bounded to 2.9 to 3.1 % (s0) and 3.5 to 3.6 % (MTP2) of the analyzed interval. These are bounds under Nsight overhead and busy-period iterations, not production figures. No class is at its causal-test threshold (extension 0.05, blocked 0.02). The correctness role of each sync site is not examined here. Outputs: `results/campaign-g-cg-w1-r1/analysis-correction-1/critical-path-{s0,mtp2}.{json,md}` and `CRITICAL_PATH_SHA256SUMS`.

## Profiling method
`docs/GRIDLOCK_PROFILING_METHOD.md`, `tools/wildfire/profiling_plan.py` (recipe, `overhead_verdict`: ratio >= 0.80 `quantitative` else `diagnostic_only`, `clean_shutdown`), `gen_gridlock_cells.py --lowoverhead-out` (control and profiled cell pair; frozen Campaign G cells unchanged, `--check` exit 0). `gridlock_critical_path.py` and `gridlock_report.py` refuse a `quantitative` label without clean-shutdown and overhead evidence.

## Checks
See the commit message.
