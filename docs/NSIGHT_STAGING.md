# X-RAY: pinned Nsight tooling and the two-stage profiling plan

No GPU was used. The tools were built and inspected on the builder `gremlin-1`; the production host `esnixi` was only read (`/proc` files over ssh). No setting was changed.

## Pins
Flake outputs `nsight-systems`, `nsight-compute` and `nsight-closure` (symlinkJoin of both) come from the same nixpkgs `2786a2a7` and `cudaPackages_13_3` as the control engine. Existing outputs and the control derivation are unchanged (`.#basalt` is still `/nix/store/r1kzd12bhvlvcdzlv27dlqgv954851g1-basalt-qwen4-0.6.2.drv`). CUDA 13.5 packages exist (Nsight Systems 2026.5.2.323, Nsight Compute 2026.4.0.10) but are not used.

| Component | Store path | Reported version |
|---|---|---|
| Nsight Systems | `/nix/store/3zhw2mh5w7jdfxsbrm12jk9ldwry6jlm-cuda13.3-nsight_systems-2026.1.3.425` | `2026.1.3.425-261338342291v0` |
| Nsight Compute | `/nix/store/z84w409g6h741fy2d0r7jsp1fnnkw4zn-cuda13.3-nsight_compute-2026.2.1.5` | `2026.2.1.0 (build 38283040)` |
| Closure (304 paths) | `/nix/store/nx9v06c5wd0jnr5nrnj2gq221qrwgzdr-nsight-closure` | closure SHA-256 `212bb586...` |

NAR hashes and the closure identity are in `pins/nsight.lock` and `results/wildfire/nsight/stage-manifest.json` (a separate manifest; the FIRST LIGHT one is untouched). `tools/wildfire/nsight/stage.py record|verify` writes and checks them, reusing the closure line format of `tools/deploy/foxfire_stage.py`. To stage on a host: `nix copy --to ssh://HOST /nix/store/nx9v06c5...-nsight-closure`, then `stage.py verify results/wildfire/nsight/stage-manifest.json --check-store`.

## Runtime dependencies and metric catalogue
`ldd` on `bin/nsys` and `bin/ncu` reports no missing libraries (nixpkgs autoPatchelf). `ncu --query-metrics --chip gb202` works without a device and lists 7,946 metrics (`results/wildfire/nsight/ncu-metrics-gb202.txt`). `tools/wildfire/nsight/metrics.py` holds the stage-2 metric list; `tests/wildfire/test_nsight_parsers.py::test_metrics_supported_on_gb202` checks every base name against that catalogue (`launch__*` and occupancy limits come from the LaunchStats and Occupancy sections instead, they are not in the catalogue). That a metric can be collected on the live device in a given pass is only known at GPU time; this is a GPU-window check, not faked here.

## Profiling permissions on esnixi (read-only)
| Setting | Value | Effect |
|---|---|---|
| `/proc/sys/kernel/perf_event_paranoid` | 2 | no unprivileged CPU sampling; the spec uses `--sample=none --cpuctxsw=none` |
| `/proc/driver/nvidia/params` `RmProfilingAdminOnly` | 1 | GPU performance counters need root. Stage 2 (ncu) must run as root inside the authorized window. nsys CUDA tracing does not use the counters |
| `/proc/sys/kernel/kptr_restrict` | 1 | informational |

## Stage 1: Nsight Systems (`recipes/foxfire/wildfire/wf-05-nsys-stage1.yaml`)
Control engine, FIRST LIGHT flags, `--trace=cuda,nvtx,osrt`, `--duration=240`, `--export=sqlite`. `--cuda-graph-trace=node` is used because decode runs as CUDA graphs and `graph` granularity hides the kernels inside; one extra step uses `graph` to measure the tracing overhead of `node`. Steps: 1,024-token prefill, spec 2 decode, spec 0 decode (separates draft and verification work), graph-granularity decode, and one unprofiled run of the same command as the control. The engine emits NVTX ranges `decode_window`, `batch_window`, `prefill_chunk` and `emit` in the `basalt` domain when built with nvtx3 (`core/trace.hpp`). Draft, verify and commit ranges are not emitted by the engine; the report gives one entry per decode/batch window and fills the sub-ranges only if they exist. Load and first-use time is whatever precedes the first range.

## Parsers and report (`tools/wildfire/nsight/`)
`parse_nsys.py` (stdlib sqlite3) reads kernels, memcpy, runtime, synchronization, NVTX and graph tables; a missing table is listed, never invented. `parse_ncu.py` reads `ncu --csv --page raw` and `--print-details` text and classifies each requested metric per kernel as present, not_collected or not_applicable. `report.py nsys TRACE.sqlite [--baseline FEAT-005.json]` produces:
* busy-union GPU time (union of intervals over all streams) next to summed kernel time, which is labelled as double-counting overlap and never used as wall time;
* exclusive time per kernel (overlapped slices shared equally; the shares add up to the union) and inclusive time per NVTX range (host span, GPU busy union, GPU span);
* family table (`prefill::fp4`, MMQ, `dm_*`, `native_*`, `gdn_*`, `hc_*`, attention/indexer, cublas, cub/thrust) and top ten hotspots;
* prefill versus decode split (NVTX; falls back to kernel family when the trace has no NVTX), per-round table, idle gaps, memcpy by kind (H2D totals include PLE transfers), graph launches, CPU synchronization;
* an unprofiled-control block that takes FEAT-005 baseline numbers (`decode_tokens_per_s`, `prefill_tokens_per_s`) and marks profiled throughput "instrumented, not production".

`report.py select-for-ncu REPORT.json --top 10` prints the `--kernel-name regex:(...)` filter for stage 2 from the ranked kernel names.

## Stage 2: Nsight Compute (`recipes/foxfire/wildfire/wf-08-ncu-stage2.yaml`)
A template, not frozen: `FOXFIRE_NCU_KERNEL_REGEX` comes from stage 1, so no plan hash exists until a later window. Kernel replay mode (explicit, no application replay), `--launch-skip` and `--launch-count` bound the profiled launches, `--clock-control none` leaves the GPU clocks alone, metrics from `metrics.py` (memory throughput, cache hit rates, tensor pipe, occupancy, local memory, warp stalls, execution efficiency). ncu timings are serialised replay timings and are not production numbers.

## Not done here (GPU time)
Running either stage; confirming the control binary carries NVTX ranges; confirming each metric is collectable on the RTX 5090; the actual draft/verify/commit split, which needs either engine NVTX additions or the SPECTRE counters (FEAT-005).
