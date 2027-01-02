# STARFIRE S0.28 | esnixi | 2026-12-29 Pacific

Keep DFlash2. Production restored on the original release with 16 slots, 262144 context, 10240 expert slots, NVFP4 KV and spec 8. Both services active, one continuous 11m34s test window, no persistent overrides. Live endpoint returned OK. See restored.txt and smoke.txt.

| Input | DFlash2 | S0.27 rerun | S0.28 |
|---:|---:|---:|---:|
|1024|571.43|468.29|471.45|
|4096|500.33|421.05|430.98|
|16384|516.13|435.37|448.34|
|32768|540.22|482.85|479.37|
|65536|528.20|429.53|425.96|
|131072|471.74|424.31|424.78|
|262144|487.91|437.42|452.56|
|Pooled decode tok/s|514.88|441.45|446.46|

S0.28 measured +1.1% over paired S0.27, smaller than pass variability. At 256K the gain was 3.5%. Mean request seconds there were 8.410 vs 8.460 for DFlash2, too close for a clear winner. Per-task 256K decode was 503.90/500.98/385.54 for S0.28 vs 498.71/575.28/417.62 for DFlash2 on log retrieval, Python and incident review. All three variants matched 5278/5278 reference tokens over 42 requests each. Forced prefixes passed 30/30.

Basalt free memory was 2891 and 2923 MiB in S0.27 vs 5833 in S0.28 and 7587 for DFlash2. Cache loans fell from 16 per control pass to zero. Live PyTorch allocations 2241.7 to 952.8 MiB, with additional allocator reservation savings. Real short traces (666 windows each) moved from 1312.41 to 1172.89 us for replay plus return, excluding prep. Standalone graph timing fell from 1446 to 1289 us. Profiler per-replay FP8 product totals 792 to 713 us, correction gather 118 to 54 us. See audit.txt, results.txt, short.txt, long.txt and trace files.
 
## Implementation and limits

Private S0.27 engine and CUDA reader, new graph driver and Triton kernels. The graph keeps a compact 43,008-row BF16 embedding and uses one FP8 matrix for proposal and correction. Internal candidates remain local and map to target IDs at exit. Every anchor can still address the full vocabulary through a 970 MiB pinned BF16 host mirror. An 8-CTA kernel reads one 4 KiB row over UVA per window. The first correction reuses the anchor. Live device allocation savings exclude pinned RAM. Full tables still exist transiently during startup. No startup peak saving is claimed.

Per-shape tuning screens eight FP8 matrix tile configurations against the old kernel on a random dense example per shape. Only exactly matching BF16 outputs are timed. Selection uses five blocks of 32 launches on repeated data, which can benefit from warm cache. The final timings load the frozen 19-shape table. The correction dot product uses four candidates per CTA with one warp and a fused argmax/confidence kernel replaces separate score copies and softmax. Greedy single-session only. No claim of sampled, batched or production parity.

## Upstream review

- [Basalt #4057, maintainer measurements](https://github.com/jesdga95/basalt/pull/4057#issuecomment-8128339424) is the priority. A 400 W 5090 showed chat +6.0%, JSON +7.1%, prose +6.0% against upstream main after retaining selected changes. These include DFlash-specific graph work and shared kernels. The local S0.27 base lacks the new solo draft graph path. No extrapolation to FOXFIRE or summing gains.
- [DFlash #186](https://github.com/z-lab/dflash/pull/186) proposes capping verification independently of the block. [Issue #184](https://github.com/z-lab/dflash/issues/184) raises expert fan-out on this model. Our Basalt path already adapts width. [#180](https://github.com/z-lab/dflash/pull/180) concerns short convolution blocks in Transformers.
- [Basalt #3128](https://github.com/jesdga95/basalt/pull/3128) reported tree gains on a 1,900-expert cache, with a separate user reporting long-context regressions on two 5060 Ti cards. Closed pending rebase.
- [SGLang #55468](https://github.com/sgl-project/sglang/pull/55468) merged dual-anchor DMTP with a dedicated checkpoint. The comparison was against no speculation and other DMTP backends. [#57462](https://github.com/sgl-project/sglang/pull/57462) targets plain MHA pools, with a fallback for quantized pools. Neither is a direct match for this benchmark.

## Reproduction

The engine, Nix runtime, absolute scratch paths, read-only inherited target pack fd 8 and test account are as documented in ../S0.27/README.md. Keep ../S0.27 intact. Use a fresh results copy in a single exclusive GPU window. The scripts overwrite logs in the working directory. Run bash campaign.sh with the following arguments, setting environment variables before bash. Unset overrides between arms.

1. profile baseline, then COMPACT=1 profile slim. These standalone replay profiles use a synthetic fixed position 32768 and zero-filled state. Timing is CUDA event time over 80 replays. The TSV sums profiler CUDA kernel time over a separate 12 replays and divides by 12. Concurrent streams can overlap.
2. ladder for stock greedy (one pass) and DFlash2 (ascending, descending).
3. bash pipeline.sh tunes and profiles fast then screens short. Use the recorded tiles28.json instead of rerunning tuning to reproduce the selected settings.
4. bash compare28.sh runs the S0.27 forward pass, both S0.28 passes, forced rollbacks, then two short passes. bash verify28.sh traces both engines on identical short requests. Finally bash campaign.sh long reverse 1 brackets the S0.28 runs with a descending S0.27 control.
5. Offline checks are python3 -B audit28.py, python3 -B summary.py and python3 -B longreport.py target df previous tuned reverse. The old controls are named previous and reverse. The short reference was inherited from S0.26. See binaries.txt for SHA-256.

As in S0.27 the ladder contains three synthetic prompts per level with up to 128 generated tokens. Single-stream greedy GEN, NVFP4 target and KV, FP8 indexer, 10240 expert slots, 8192 prefill, no cache hits or suffix matching, test-only context 263168 to admit exactly 262144 input plus output and guard. Engine decode and prefill rates pool tokens divided by summed reported milliseconds. Request timing is local through DONE, excluding startup. Two warmups per process excluded from throughput. Traces include warmups. Fixed arm order and two passes limit precision.

