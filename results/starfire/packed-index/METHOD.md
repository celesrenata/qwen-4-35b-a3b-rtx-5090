# Packed indexer implementation and test procedure

## Layout

The [CUDA codec](pool28.cuh) uses seven 32-bit words per eight components. One warp writes 32 components and four lanes per warp skip the final store after sending their contribution to the adjacent lane. No extra residual array, floating-point unpack buffer, host memory or per-block metadata is needed. A group of four is decoded from four words, including one word shared by neighboring readers. The full row is 112 words. Each of ten layers pools four tokens per row, giving 160 bytes saved per token across layers before allocator rounding. The API retains logical strides, and addressing and copies convert those strides to packed physical offsets.

| Unbiased exponent | Fraction bits kept |
|---|---:|
| −8 to +6 | 23 |
| −23 to −9 | 19 |
| Remaining values | 11 |

The low bit records discarded nonzero bits so rounding a finite unpacked value to BF16 gives the same result. The codec is lossy outside the main range. Ordinary keys go straight into this codec. Fused writes use the same E4M3 round trip as the [protected candidate](../longfix16k/README.md) before packing. The live tail and dead vectors stay FP32. There is no change to the selection budget or to the STQ expert kernels.

The [patch](packed.patch) updates allocation and copies, scalar and grouped writers, reference score reads, BF16 prompt scoring, the streaming and two-pass paths, segmented verification, spare reconstruction and snapshot layout. It targets the 128-component geometry only. It rejects disk KV on initialization. Treat the binary and its cache files as experimental and isolated. Disk, snapshot round trips, multi-GPU and alternate model geometries have not been qualified. No installation or production patch was made.

## Reproduction

Run bash verify.sh here for offline validation using the sibling longfix16k directory. The full original score matrices and sampled block records remain under the host's temporary stq4468/runs directories. compare.py checks those raw records against the protected runs, including full score file hashes and exact token IDs. The saved JSON files omit the repeated block lists. Their identical reference bitsets are archived under ../longfix16k/sets.

To rebuild separately on the original host, run python3 build.py /tmp/opencode/starfire/stq4468 NEW_DIRECTORY. This uses the existing Ninja tree, GNU patch, CUDA 13.5 and the original shared N64 overlays, including the wide w4 object. The local source base is b10bb5c4e559155273970451ce51dd3029fcb9c5 plus pre-existing changes. The Git commit alone does not include the overlays. The builder writes a new shared/packed executable under the new directory. The source was rebuilt after removing whitespace from two blank lines. [Rebuild checks](code-check.txt) compare each host object byte for byte and each CUDA object's SM120 disassembly after normalizing the compiler-generated namespace hash.

## Measurements

Six queued jobs ran on the same [RTX 5090](raw/test/device.csv). The baseline executable hash is in bench.lock, the protected reference in reference.lock, and the packed executable in both accuracy.lock and bench.lock. Original probes and test inputs come from the adjacent longfix16k folder. inputs.py constructs the counting benchmark. extended.json contains the exact longer file prompts with repeated context and assistant continuations. The shell scripts are records tied to this particular GPU queue and staging area. They require GPUQ_JOB_DIR. [test.cu](test.cu) was built with CUDA 13.5, -arch=sm_120 -O3 --use_fast_math.

The throughput tests used greedy generation with speculation, NVFP4 attention KV, the same STQ pack and profile, no prompt cache or adaptation, 4,096-token prefill chunks and full KV reservation. Every process reported 10,240 resident experts and zero spill. The first request or wave warmed the engine. No block dumps or score writes ran in the timing jobs. Process MiB come from nvidia-smi by PID after requests with the full pool held. The floor in the engine logs is an independent check. GPU CSVs sample the whole device every 100 ms and include startup. These measures differ from peak per-process allocation.

Each capacity or suite uses ABBA or BAAB order across four fresh processes. Single-request rates are medians of actual tokens divided by engine-reported prompt and generation times. Wall times cover the command through DONE. Counting used two 16K prompts per process at large capacity and one 64K. Extended runs used one prompt of each length per process. Different continuations and draft acceptance affect decode rates. No confidence claim is made from two process repeats. Wave throughput uses all committed output divided by the elapsed time from simultaneous submission through the last completion, including prefill. First-token times start at wave submission. The wire protocol sends the first token for slot zero just before BADM.

[Raw results](raw) contain the timed logs and thermal samples. archive.py collects them. report.py checks residency, reuse, generated lengths, token equality and rates. The protected reference supplies one additional diagnostic run. The production service resumed after the final job and [live inference](health.json) passed.
