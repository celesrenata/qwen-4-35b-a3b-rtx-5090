# SM120 decode gate/up study

The baseline is the [confidence study](../confidence120/README.md) joint 0.45 binary, matched by SHA-256. Every arm sets STARFIRE_STOP=joint and STARFIRE_ADAPTIVE_VERIFY=1. The prefill objects retain tile4Limit. [build.py](build.py) overlays just the four-warp translation unit in the existing Basalt b10bb5c4e559155273970451ce51dd3029fcb9c5 build, targets SM120 and relinks with the same serve and model overrides. Each patch applies independently. These are experimental overlays for this build. The dispatch guard checks dimensions and layout, without a runtime GPU architecture check.

* [shape](shape.patch) specializes device-planned band pairs for the two 2048 → 512 gate and up matrices. This makes the band count, strides and warp partitions constants. Other shapes, down and row kernels stay on their generic dispatch.
* [static64](static64.patch) also routes 5–8 rows of a W16 N64 group through the existing compile-time lane extractor. The original narrow path already specializes N64. All other rates and windows retain their original handling. The number of groups taking the inner branch was not instrumented.

[Replay](replay.py) checks the two archived joint policy wire streams against recorded dispatch and frozen token IDs. It counts the paired grid widths in the earlier [split profile](../profile120/README.md), where gate/up used 2.503 GPU seconds over 19,200 calls. That trace predates the stopping rule and serves only to select the target. [screen.py](screen.py) separately replays the original latency workload. Neither replay estimates CUDA speed.

## Live comparison

[run.sh](run.sh) checks the [lock](lock) before inference. Six fresh unprofiled processes use base, shape, static64 and the reverse order. Each warms up at 64 then 96 tokens with all 16 slots. The measured queue contains 64 fresh code, 32 edits and 32 repeat requests, 256 tokens each, greedy, 4,096 context and disabled prompt cache. Two waves arrive together at zero, then six waves at 1.4-second intervals. Refill favors three interactive requests per background request within a 1.4-second lookahead among ready jobs. Templates repeat with identifier variations. Train and held refer to the earlier threshold fit.

[Results](RESULTS.md) pool equal-work processes as total tokens divided by total elapsed seconds. Latencies use nearest-rank p95 in seconds from scheduled arrival, except service and dispatch metrics which start at submission. Two mirrored samples cannot resolve small differences reliably. There is no production traffic or long-context qualification here.

[GPU timings](GPU.md) come from three extra CUPTI processes, one per build. The collector sums concurrent kernel durations by name and grid width across the entire process including warmups. Width 32 identifies gate/up and 64 identifies down for this model. Durations may overlap and cannot be added to infer wall time. The down path provides a comparison for general timing variation. One profile per build is diagnostic only.

Run `bash verify.sh /absolute/path/to/port` here to replay and check raw streams, hashes, admissions, diagnostic launches, tables, restored configuration and patch applicability. Omit the argument to skip the source check. Keep adjacent latency120, confidence120 and profile120 archives available. Rebuilding uses the original esnixi object tree under /tmp/opencode/starfire/stq4468/long/decgu120 with `python3 build.py shape`, `python3 build.py static64` and `bash profile-build.sh`.

## Upstream

[Basalt PR 5517](https://github.com/jesdga95/basalt/pull/5517) addresses Qwen4 decode tails for other expert formats. [Issue 4966](https://github.com/jesdga95/basalt/issues/4966) discusses device routing for resident hy4flash experts. [PR 5087](https://github.com/jesdga95/basalt/pull/5087) targets hy4flash prompt accumulation. None gives a drop-in optimization for this device-planned STQ decode kernel.

The profile table filters for band kernels only. The number of row-kernel launches at grid width 64 varies across processes. The check accounts for those separately when comparing gate/up and down counts. The whole-process trace has no per-request stage markers.
