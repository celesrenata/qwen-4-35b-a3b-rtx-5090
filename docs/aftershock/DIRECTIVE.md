# Operation AFTERSHOCK (AS-01..AS-06): owner directive, as recorded 2026-12-09

Recorded from the owner's message (quoted parts are verbatim). Operating rules: `docs/OPERATING_POLICY.md` (homelab policy: gpuq for GPU work, no windows/quiet periods/authorization requests, accurate reporting).

- Authorization: "Both requested changes are authorized. The GDN projection rewrite is also authorized." "No additional authorization is necessary."
- Baseline / experimental control: "c072w, Basalt 0.7.2, R0M-KV, NVFP4 KV, FP32 indexer, DFlash2 depth 8, whole-prompt admission." "Preserve that baseline as the experimental control."
- Primary metric: validated tasks per GPU-hour (c072w: 1,563 / 1,569 / 1,567 on the matched corpus). Recover real critical-path latency and usable memory; do not accumulate experimental flags.

## AS-01 HAWKEYE (FP8 indexer) on 0.7.2
Port 0040-0044 to 0.7.2. "Adapt the implementation rather than blindly resolving patch conflicts." Retain FP32 default, FP8 opt-in, the original sparse selection budget, snapshot/restore, slot ownership, speculative rollback, accurate memory accounting. Validate against INTEGRATED FP8 and the 0.7.2 FP32 control. Repeat long-context retrieval, scoring-start controls, isolation, cancellation and slot reuse. Combine with the narrow native verifier. Demonstrate six simultaneously active sessions at 262,136 tokens with all 10,240 experts resident; assert overlap and residency throughout. "theoretical FP8 savings are approximately 1.41 GiB". "Do not claim DFlash2 capacity is solved until it is measured."

## AS-02 graph launch-ahead (the OC-04 design)
Problem: 180-187 us launch-to-start latency on a 708-node decode graph. Investigate early enqueue, device-resident sampled-token handoff, CUDA graph conditionals, device-side termination, double-buffered token/control data, executable lifetime and in-flight reuse, and partial graph splitting as a comparison. "Prefer mechanisms that prevent unnecessary terminal iterations." Establish explicit committed vs provisional state ownership. Test EOS, stop strings, output limits, context exhaustion, cancellation, tool-call termination, slot reuse and prefix-cache snapshots. "An extra queued iteration must never modify committed conversation state after termination." Start with native single-session, then batched native and speculative. Measure unprofiled plus graph-level profiling; "Do not rely on distorted node-level idle measurements."

## AS-03 GDN projection rewrite of `mkmid_a3b::k_mid`
"Do not repeat the losing launch-geometry variants" (OVERCLOCK T1/S2/S3 grid/split variants: no gain). Investigate transaction utilization, vectorized INT8 loads, alignment, TMA, L2/prefetch, register pressure, ILP, memory partitions, tiling, and load/compute overlap. Use real tensors and SM120a geometry. Keep identical weights and FP32 state. Benchmark independently before integration. "~200 us is an estimate, not an acceptance requirement."

## AS-04 DFlash2 max-context memory
Remaining deficit about 2.5 GiB minus HAWKEYE's about 1.41 GiB, leaving about 1.1 GiB (to be re-measured). Audit prompt-read scratch lifetimes (3.02 GiB), verification scratch reuse, graph-private allocations, width-specific allocation, shared arenas, init buffers, drafter workspace. "Prove lifetime compatibility rather than assuming it." "Do not evict experts merely to satisfy the capacity benchmark."

## AS-05 permanent deployment
Move the units into the declarative NixOS configuration; survive reboot; keep declarative engine selection. Point OmniRoute combos at the true `qwen4-35b-a3b`; keep `inkling-2-mini` only as a temporary alias; "Do not obscure which model actually generates responses." Keep Inkling as a separate optional engine. "The two-minute queue-empty watcher delay is unnecessary. Use the queue's actual idle state and GPU ownership to resume the primary endpoint immediately." No quiet-period or availability-protection mechanisms.

## AS-06 combined evaluation
Arms: A baseline, B HAWKEYE, C launch-ahead, D GDN, E memory, F combined. Measure independent and combined effects with the matched corpus plus real telemetry. Preserve the same committed outputs where exact. Keep gate v1/v2 FAIL and the tool-permission enforcement.

## Do not reopen
NVFP4 indexer, NVFP4 HC, HC producer-side quantization, GDN folding (without new evidence), DMTP deployment, batched MTP, PI-DF2 batched graphs, pre-capture initialization tricks.
