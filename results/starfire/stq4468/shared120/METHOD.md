# Shared N64 wide path on SM120

## Change

The [seven-line addition](wide.patch) selects the existing compile-time W16 N64 extractor for chunks of five through eight routed rows in the four-warp device-planned band kernel. Both gate/up and down enter the same branch in the same CUDA kernel. It retains the dynamic input stride, activation handling, PDL dependencies, warp partition and reduction order. The narrow, W18 and other-rate cases keep their original dispatch. The compile guard restricts this experiment to BASALT_CUDA_CC 120. There is no new host dispatch or environment switch.

[build.py](build.py) builds an overlay on Basalt b10bb5c4e559155273970451ce51dd3029fcb9c5 with the original Ninja compiler options. The link preserves tile4Limit prefill, adaptive verification and joint 45% confidence stopping. The baseline is the SHA-256 matched confidence120 binary. The original Basalt source tree and production installation remain unchanged.

[sections.txt](sections.txt) compares the SM120 text sections and confirms the corresponding four-warp CUDA module is identical in replay and live binaries within each arm. The baseline was 361,472 bytes and wide is 369,408 bytes. The [compiler log](build.log) reports 80 registers, 12,336 shared bytes, 56 spill-store bytes and 68 spill-load bytes. These match the generic branch in the [previous compiler log](../decgu120/static64.log), whose generic instructions matched the baseline in the [binary comparison](../isogu120/sections.txt). Spill bytes are compiler diagnostics, not runtime counts.

## Workload

[screen.py](screen.py) and [replay.py](replay.py) replay prior latency and joint-confidence request streams against recorded dispatch and frozen tokens before GPU work. The live driver uses 16 continuous slots, 4,096 context, greedy sampling, adaptive 8–16 verification and all 10,240 experts resident. It warms the slots with 64 then 96 output tokens. The measured requests comprise 64 fresh code, 32 edits and 32 repeats at 256 output tokens each. Thirty-two requests are released together, then six groups of 16 at 1.4 second intervals. The priority scheduler prefers three interactive jobs per background job within a bounded 1.4-second lookahead. Repeating a few templates improves timing coverage but limits generalization.

[run.sh](run.sh) locks binaries, driver and model inputs before testing. There are 13 fresh server processes, one for capture, eight for unprofiled timing and four for CUPTI traces. Only the eight timing processes contribute to [end-to-end results](RESULTS.md). The [blocks](BLOCKS.md) use ABBA then BAAB, A for the baseline and B for the wide path. Output rate divides equal total work by total queue time. The split by which arm ran first in adjacent pairs is another view of those same samples. Latencies are seconds from scheduled arrival except service/dispatch columns, which start at submission. Nearest-rank p95 is pooled within each arm. Train and held are subsets from the earlier confidence study.

## Fixed expert replay

[fixed.cu](fixed.cu) captures group boundaries, token and destination maps, descriptors, activations and packed expert weights at device calls 8017 and 16017 in a baseline queue including warmups. Only group sizes, hashes and timings are archived. Temporary tensors and full output buffers are removed at queue exit. A fresh capture requires the local model. [build_fixed.py](build_fixed.py) links the same harness with the baseline or candidate four-warp object.

Each process reconstructs the active experts in a compact aligned allocation. The serial reference and both graph modes must agree byte-for-byte. The queue also compares the two builds' complete output buffers using cmp, and stores SHA-256 hashes for all four ABBA replays. CUDA events measure the complete expert sequence, including input transform, gate/up, middle activation, down and output transform. PDL 1 allows programmatic dependent launches. PDL 0 runs serially. Each of two processes per build contributes eight samples per plan and mode, 16 warmups then 128 timed graphs per sample. Group counts are derived from captured sizes, not a live branch counter. Fixed replay repeats a plan with repacked weights and omits intervening layers.

## Profiling and reproduction

[GPU tables](GPU.md) use four additional ABBA runs. Each CUPTI trace includes warmups. The audit checks for dropped records and identical gate/up and down kernel symbols at grid widths 32 and 64 within each process. The middle overlap column measures the part of down that overlaps the middle activation. The reuse gap is the time between the end of gate/up and start of down in adjacent band pairs. It does not measure cache residency directly. SM and memory clocks average 100 ms nvidia-smi samples during recorded activity. Profiling is excluded from throughput estimates.

Run `bash verify.sh` in this directory to validate archived hashes, outputs, raw protocol replay, admission limits, restoration and generated tables. Keep the adjacent latency120, confidence120 and profile120 archives available. Pass `/tmp/opencode/starfire/stq4468` on esnixi for patch applicability and binary checks. The builds expect the original object tree under that path and scripts staged in long/shared120.

The last GPU table uses a common 10-second window, from 8 to 18 seconds after each unprofiled process start recorded at whole-second resolution. This avoids startup and shutdown in these roughly 19-second processes. These samples describe conditions during generation, without estimating a clock-corrected throughput.
