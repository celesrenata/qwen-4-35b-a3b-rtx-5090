# CompileIQ experiment on shared N64

The experimental baseline uses the shared four-warp W16 N64 kernel with the 45% cumulative-confidence policy. Both arms run on the same RTX 5090 at normal boost, unchanged 575 W limit. The candidate applies one pinned CompileIQ 1.1.0 PTXAS 13.5 control file to exl3_pair_w4.cu. Other kernels in that translation unit are affected too. The GPU runner never invokes a compiler search. The module appears exactly once in each matching live and fixed-replay executable. See [section checks](sections.txt), [build script](build.py), [hashes](lock) and the [offline experiment](../recovery-20270101/README.md).

The archived labels base and A mean shared N64. Wide and B mean shared N64 compiled with the saved control file. A first linker invocation targeted a nonexistent directory. Correcting the output path and relinking the same object produced the tested executables. The original build and production configuration were unchanged.

## Fixed replay

Both builds consumed the same two captured plans. The 199-group plan covered 768 rows, and the 154-group plan covered 512. Every graph replay agreed byte for byte with its direct reference, with programmatic dependent launch both off and on. The four combined output hashes matched. Each result below averages the two process medians from ABBA. Each process measured eight samples of 128 graph launches following warmup. Negative latency change is faster.

| Groups | Overlap | Shared µs | CompileIQ µs | Change |
|---:|---|---:|---:|---:|
|199|off|297.00|295.54|−0.49%|
|199|on|297.38|297.60|+0.08%|
|154|off|215.27|218.08|+1.31%|
|154|on|218.52|220.75|+1.02%|

## Live measurement

The original STQ 4.000 pack at 58b1cbd6 used NVFP4 KV, all 10,240 experts resident, 4,096 context, prefill 2,048, DFlash2 with adaptive verification, seed 4468 and no prompt reuse. Each fresh process warmed up with 16 × 64 and 16 × 96 generated tokens, then ran 128 mixed coding, editing and repetition requests of 256 output tokens each with 16 continuously refilled slots. The separate capture run is excluded. The same priority scheduler was used throughout. The validator replays the wire messages and checks each request against frozen greedy IDs, slot admission, length, timestamps and zero cache reuse.

The first series ran ABBA then BAAB. The confirmation series was added after observing a slow candidate process. It reverses the order to BAAB then ABBA. Keep every process. Throughput divides all committed tokens by total timed generation intervals for each arm. First-token and completion times include queueing from scheduled arrival. The raw timing tables give p95 by request class, where held denotes the existing driver subset. The prompts form a repeated workload. Independent quality evaluation remains open.

Device samples are 200 ms apart. The clock tables estimate timed intervals from each result file's original modification time minus measured elapsed time. Use the original run directories for those estimates. Thermal and clock behavior can influence timing. Latency samples and requests within one process are dependent. The four balanced blocks are descriptive evidence.
