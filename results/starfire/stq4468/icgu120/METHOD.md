# SM120 instruction reuse experiment

## Intervention

[isolated.cu](isolated.cu) instantiates the original four-warp source again under a new name and wraps the device-planned host launcher at link time. Only paired gate/up with two matrices, 2048 inputs, 512 outputs and grid width 32 can switch identity. All down and unsupported calls stay on the original path. The first prototype compiled just the band kernel and produced different machine code, so it was discarded before benchmarking. Compiling the complete translation unit yielded matching SM120 text.

[sections.py](sections.py) extracts the ELF text from each object and checks that the linked executables contain the corresponding module. All three 361,472-byte kernel instruction sections have the same SHA-256. The original four-warp module also appears intact in every binary. The CUDA symbols in the [CUPTI records](profile.cpp) distinguish the two launch identities.

All live comparisons run in fresh processes of one executable using the joint 0.45 serve object, adaptive 8–16 verification and the existing tile4Limit prefill path. The baseline is the original dispatch in that executable. The previous joint executable is a locked binary reference. Arm A runs the original shared path. B also queries CUDA function attributes for the clone at the first eligible launch. C performs the same query and uses the clone for gate/up. B controls for kernel availability without execution. Code placement and module identity remain coupled to this intervention.

## Timings and replay

The driver warms 16 clients with 64 then 96 output tokens each, then serves 64 fresh coding, 32 edit and 32 repeat requests, each 256 greedy tokens. The first 32 requests are available immediately. Six further waves arrive at 1.4-second intervals. Refill uses 3:1 interactive priority with a bounded 1.4-second lookahead. Context is 4096, prompt cache off, all 10,240 experts resident. These repeated templates do not establish generalization to arbitrary workloads.

[run.sh](run.sh) first captures two plans, then runs fixed replay, then times ACCA without profiling and traces ABCCBA with CUPTI. [Results](RESULTS.md) pool equal work across the two timed processes per arm. Latencies in seconds start at scheduled arrival, except dispatch and service metrics start at submission. Percentiles use nearest rank. Train and held label subsets from the older confidence study. [Offline replay](replay.py) independently checks the prior joint streams, expected IDs and launch geometry. Neither offline replay nor profiler throughput is used to estimate live speed.

The [capture harness](fixed.cu) records the routing, activations and resident weights at zero-based device calls 8017 and 16017. The fixed runs repack active weights into compact aligned storage. The queue removes the temporary tensor file at exit. Capture includes warmups and the samples need not have all clients contributing rows. Replaying one plan repeatedly changes the memory layout and surrounding kernels relative to live traffic. Output buffers must match the generic serial reference byte-for-byte.

[GPU tables](GPU.md) distinguish four measurements.

* Live activity traces include warmups. Down after mid subtracts overlap with the preceding activation kernel. Clocks average 100 ms samples during the GPU interval.
* For fixed replay, PDL is programmatic dependent launch. A setting of 1 allows overlap. The first four duration columns use separate CUPTI traces of 576 repeated graphs per arm, plan and setting including warmups. Full graph duration uses unprofiled events over 16 samples of 128 graphs per arm with 16 warmups per sample, interleaved in four ABBA/BAAB blocks.
* Nsight Compute samples two serial graphs per arm per plan in ABBA order with 12 warmups each. Cache and clocks are uncontrolled. The no-instruction percentage measures active warp cycles waiting for instruction fetch selection or a cache miss. It cannot isolate instruction-cache misses specifically. Use the clock and stall counters as diagnostics. Nsight durations are excluded from timing comparisons.
* The gap measures elapsed time between the preceding launch of the same band kernel ending and down starting. It is a proxy for code reuse opportunity. The span runs from gate/up start through down completion. These two columns use consecutive gate/up, mid and down records only, omitting a first down without a previous use. Neither column measures instruction residency directly.

Run `bash verify.sh` from this folder to check hashes, replay, raw tokens, dispatch, counters, tables and restoration. The latency120, confidence120 and profile120 sibling archives are required. Add `/tmp/opencode/starfire/stq4468` on esnixi to recheck binaries. The build scripts use the original Basalt b10bb5c4e559155273970451ce51dd3029fcb9c5 tree under that path and its Nix/Ninja environment. Use metrics.py for this experiment. The locked analyze.py file is inherited from the earlier L2 study and was not used.
