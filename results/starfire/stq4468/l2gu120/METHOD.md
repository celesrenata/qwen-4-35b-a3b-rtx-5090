# Fixed expert replay and live controls

## Workload and binary checks

[Offline replay](replay.py) checks the archived joint 0.45 queue and token IDs. [screen.py](screen.py) independently checks the older refill workload. The live jobs use the same greedy adaptive 8–16 policy with STARFIRE_STOP=joint throughout. Each process warms 16 slots at 64 and 96 tokens, then runs 128 requests of 256 tokens, split into 64 fresh coding, 32 edits and 32 repeats. The first 32 arrive at zero and six waves of 16 follow at 1.4 second intervals. Ready interactive work gets 3:1 priority subject to the existing 1.4 second bound. The context is 4,096 tokens. The templates repeat.

The first [queue job](run.sh) checks hashes of the prior control and isolated binaries against the [previous lock](../isogu120/lock) at staging. [Binary verification](sections.txt) confirms that the four-warp module is present byte-for-byte in all four executables. The isolated gate/up SM120 text section matches across the prior isolated build, fixed harness and single-binary control. No production code is changed.

## What was replayed

[fixed.cu](fixed.cu) wraps the device-planned MoE entry inside a separate capture build. A device counter selects zero-based calls 8017 and 16017 across the process, including warmups. These are two samples from the 16-slot queue, not a guarantee that all 16 clients contributed rows to both calls. The snapshots include group boundaries, destination and token mapping, expert descriptors, source activations and the active experts' original packed weights. The harness reconstructs pointers into a compact 256-byte-aligned allocation. The weights and activations reside only in a temporary job file removed on exit. The archived logs retain group sizes. Rerunning the GPU experiment requires the local model and a new capture.

Each replay includes input transform, gate/up, middle activation, down and output transform. It checks the complete output buffer against the generic serial path. PDL means CUDA programmatic dependent launch. Graph capture verifies zero or four PDL launches. The unprofiled CUDA-event measurement uses four ABBA/BAAB blocks per plan and setting, each sample averaging 128 graph runs after 16 warmups. The CUPTI processes separately trace 576 graph launches per plan, arm and setting including the 16 warmups per block. The two arms use separate processes for traces. The replay repeats one plan at a time, with different memory placement and intervening work from live decode.

## L2 and clocks

Nsight Compute profiles eight serial graph replays with the GPU caches and clocks left uncontrolled. Each plan uses ABBA after 12 warmups per sample. Each measured graph contributes two band kernels. The table shows arithmetic means of two observations per arm and plan. TEX read hits and misses are L2 sectors requested via the TEX source unit. Overall L2 hit rate uses the separate hardware metric across traffic classes. A lower hit fraction with unchanged misses can reflect fewer repeated reads. Nsight clock values are per kernel. Instrumentation can perturb timing. These are fixed-plan counters, not live L2 measurements.

The live [CUPTI collector](profile.cpp) records GPU start/end timestamps in nanoseconds. [Analysis](analyze.py) pairs ordered middle and down launches, checks counts and reports the portion of down after subtracting measured overlap with the middle stage. This is a timing decomposition and does not directly measure stalls. Live clocks average 100 ms nvidia-smi samples between the first and last measured GPU records, including warmup. They cannot resolve individual kernels. End-to-end rates from profiled processes should not be compared to unprofiled throughput.

## Same-executable control

[Placement experiment](placement/isolated.cu) uses a single binary, fresh processes and mirrored ABCCBA order. A runs the original path. B additionally requests attributes of the specialized kernel at the first eligible launch, with lazy CUDA module loading. C does the same and executes the specialization. The attribute call forces kernel availability without proving physical placement. All arms use the original down kernel.

Run `bash verify.sh` to verify the archive, replay archived text streams, compare raw IDs, check restoration and regenerate tables. Adjacent latency120, confidence120 and profile120 studies are required. Supply `/tmp/opencode/starfire/stq4468` as an argument on esnixi to recheck the compiled binaries. The build scripts expect the original local Ninja and Nix environment.
