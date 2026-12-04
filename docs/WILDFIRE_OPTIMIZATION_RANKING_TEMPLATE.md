# WILDFIRE optimization ranking template
Used after the campaign windows, from measured results only. Tool: `tools/wildfire/rank_optimizations.py` (tests: `tests/wildfire/test_rank.py`).
`python3 tools/wildfire/rank_optimizations.py --template` prints one blank item. Items go in a JSON list; `rank_optimizations.py ITEMS.json --root <repo> [--baseline-tasks-per-gpu-hour X]` ranks them.

## Fields (all required)
| Field | Content |
|---|---|
| `measured_bottleneck` | `source` (`nsys`, `ncu`, `wallclock`, `counters` or `baseline`), `evidence_path` (a result file in the repository, checked to exist with `--root`), `metric`, `share_of_step_time` in (0, 1]: the measured fraction of the step the intervention touches |
| `intervention` | what changes |
| `sm120_capability` | the Blackwell (SM120) hardware or ISA feature it uses |
| `mechanism` | why that feature shortens the measured bottleneck |
| `numerical_risk` | what can change in the output, and the check that bounds it |
| `memory_impact` | bytes gained or lost, from the KV and weight models |
| `implementation` | files and patch series, opt-in switch, how the control engine stays unchanged |
| `measurement_method` | the plan (`wf-*`), the metric and the control it is compared with |
| `promotion_criteria` | the numbers that promote it (throughput, token parity, memory) |
| `axis` | exactly one of `precision`, `compiler`, `kernel`, `scheduling`, `memory`, `toolchain` |
| `changes` | the categories the candidate actually touches; more than one of `precision`, `compiler`, `kernel` is refused |
| `expected_speedup` | speedup `s >= 1` of the touched share |
| `p_promote` | probability of passing the promotion criteria, in [0, 1] |
| `validation_gpu_hours` | GPU-hours needed to validate it (campaign window time, not the length of Inkling's outage) |

## Score
`f` = `share_of_step_time`, `s` = `expected_speedup`. End-to-end throughput gain `g = 1 / ((1 - f) + f / s) - 1` (Amdahl). Expected validated gain `g * p_promote`.
Score = `baseline_tasks_per_gpu_hour * g * p_promote / validation_gpu_hours`: expected extra validated tasks per GPU-hour spent validating. Without a baseline rate the score is relative.

## Refused, never ranked
* No measured bottleneck: a missing source, evidence path or share; a share outside (0, 1]; an `evidence_path` that does not exist.
* A bottleneck known only from static register counts, SASS, literature, intuition or novelty (`source` in `static`, `sass`, `register_count`, `registers`, `novelty`, `literature`, `intuition`).
* A candidate that changes more than one of precision, compiler and kernel, or whose declared axis differs from its changes. Split it into separate candidates, each with its own measurement.
* A missing field, `expected_speedup < 1`, `p_promote` outside [0, 1], non-positive `validation_gpu_hours`.
Refusals are printed with their reasons and the exit code is 1; ranked items are unaffected.

## Where the measured shares come from
`wf-05-nsys-stage1` through `tools/wildfire/nsight/report.py` (kernel-family breakdown, prefill versus decode, busy-union versus summed time); `wf-03-baseline-unprofiled` for end-to-end rates; `wf-02-mtp-speculation` for per-window latency;
`wf-08-ncu-stage2` (a later window) for per-kernel memory, Tensor Core and stall metrics. Profiled numbers are instrumented and never production throughput.
