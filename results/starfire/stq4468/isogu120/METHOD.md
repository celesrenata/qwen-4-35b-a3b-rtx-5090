# SM120 isolated gate/up comparison

## Binary checks

[isolated.cu](isolated.cu) compiles only the 4-warp gate/up specialization from [static64](../decgu120/static64.patch). The host linker wraps the device-planned four-warp launcher. Only paired bands with two matrices, 2048 inputs, 512 outputs, 32 grid columns and a clear down flag enter the specialization. Every other call goes to the real Basalt launcher. The specialized wide path requires N64 W16 and 5–8 rows, retaining the narrow and other-rate branches. The wrapper depends on the mangled name from this Basalt build. Graph recording emits a single dispatch marker per process.

[build.py](build.py) uses the SM120 flags of the existing b10bb5c4e559155273970451ce51dd3029fcb9c5 build, the joint-confidence serve object and the original kernel archive. [identity.py](identity.py) extracts the original four-warp object's entire .nv_fatbin section and finds it exactly once byte-for-byte in each linked executable. The control executable hash matches the previous [confidence lock](../confidence120/lock).

[sections.py](sections.py) separately checks the GPU modules against their linked binaries and compares extracted SM120 ELF .text sections from the original, previous static64 and isolated objects. The [hashes](sections.txt) show the previous static64 down instructions already matched the original. The earlier down timing difference therefore cannot be explained by different instructions. The isolated gate/up compilation emits 128 more bytes of text than the previous static64 specialization. This test compares the isolated build against joint 0.45, without a simultaneous third arm for the prior mixed build.

## Replay and live measurements

[Replay](replay.py) cross-checks both archived joint queues against the original slot messages and exact output token IDs. The earlier split profile confirms grid widths 32 and 64. [screen.py](screen.py) additionally checks the older refill streams. Replay validates the workload and routing assumptions. All reported throughput comes from new unprofiled processes.

The [queue](run.sh) runs eight fresh processes in ABBA then BAAB order. A is the 45% cumulative-confidence baseline and B is isolated. Both use adaptive verification, 16 continuous slots, tile4Limit prefill, greedy output, a 4,096 context and all 10,240 experts resident. Each process warms 16 slots with 64 then 96 tokens, then generates 256 tokens each for 64 fresh code, 32 edit and 32 repeat requests. Thirty-two requests arrive immediately and six waves of sixteen follow at 1.4 s intervals. Priority favors three interactive requests per background request within a bounded 1.4 s horizon. Repeated templates limit generalization.

Aggregate rate divides total output tokens by total queue seconds. [Blocks](BLOCKS.md) also split consecutive pairs by which build ran first. These are overlapping views of the same eight samples. Latencies in [results](RESULTS.md) are in seconds from scheduled arrival, except service/dispatch which start at submission. Percentiles use nearest rank. Train and held refer to the earlier confidence study.

Four separate CUPTI processes run ABBA. [timings.py](timings.py) checks dropped records, the original down symbol and the expected gate/up symbol, and accounts for separate row calls. Durations cover the entire process including warmups. Concurrent kernel durations may overlap. Identical instructions need not imply identical cache state, launch mix or scheduling. Two traces per build do not establish a cause.

## Verification

Run `bash verify.sh` here with the adjacent latency120, confidence120 and profile120 archives available. Add `/tmp/opencode/starfire/stq4468` as the argument on esnixi to repeat binary verification against the original build tree including decgu120. Build scripts expect long/isogu120 in that tree and the original Nix environment.
