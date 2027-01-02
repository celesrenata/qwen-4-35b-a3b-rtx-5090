# STARFIRE S0.17 | 28 December 2026 Pacific

Keep FOXFIRE unchanged. Menagerie should pick up patches/dflash-only.patch. This is a default-off adaptation of Basalt #4057 for the production-patched 0.7.2 tree. Apply only this patch for isolated integration. METHOD.md describes the separate diagnostic build and its controls.

## Measured benefit and boundary

The production pack has five DFlash2 layers with block 8 and group 16. The engine trace confirmed N=2048. The combined build's expanded policy targets only T in {8,16,24,32,64,96,128} at that geometry. Other shapes retain dyn_conv2_add followed by wgemm::norm_pack.

| Rows | Median paired time saved, first run | Repeat |
|---:|---:|---:|
| 8 | 27.99% | 33.40% |
| 16 | 25.40% | 28.32% |
| 24 | 25.17% | 29.23% |
| 32 | 28.34% | 30.65% |
| 64 | 23.76% | 25.11% |
| 96 | 19.55% | 24.73% |
| 128 | 24.48% | 25.15% |
| 320 | −13.31% | −12.22% |

Microbenchmark only. Two runs of the same 52 cases passed bitwise with PDL active. The 8-row case won 9 of 10 ABBA blocks. Each other enabled size won 10 of 10. The 320-row case lost all ten. See s017/data/segments.unitlog and s017w/data/segments.unitlog. The second microbenchmark overlapped a separate CPU build.

## Dispatch

The earlier rule skipped at least 512 calls at T=16. With the expanded rule the enabled trace recorded 535 calls at T=8, 540 at T=16, 130 at T=24 and 1,290 at T=32. All 2,495 recorded calls chose fusion. These host counts include warmups and cannot show production frequencies. C4 does not exercise 64, 96 or 128 rows end to end.

## Verdict

No release. Both serialized GPU jobs succeeded and both supervisor receipts end in RESTORED with routed inference passing on the first attempt. Service interruption occurred during the approved windows. The original engine and 16-slot configuration are unchanged.

The two C4 runs had 144 measured completions and 36,864 token records in total, including controls. All matched the frozen 4096 plan for token bytes, reported probabilities, finish reason and output SHA-256. No evidence here of an accuracy improvement. No thermal slowdown samples. The uninstrumented controls drifted by 2.65 and 1.90 tok/s respectively, above the 1.5 limit. Reject the end-to-end timings.

For scale only, multiplying the observed host call counts by the per-shape median kernel latency differences gives 3.10–3.63 ms in serial kernel savings. This includes warmup calls. The measured trace requests alone spanned 5.44 seconds. The estimate ignores overlap, cache conditions and startup and is neither a throughput measurement nor a bound. See scale.py. The effect is too small to justify more production interruptions for this particular micro-optimization.

## Menagerie pickup

Keep the isolated adaptation off by default. For the next speed investigation measure where the entire drafter and verifier spend time in the same request, including expert projections, draft head, acceptance length and host gaps. Use long warmed workloads with fixed plan and dispatch, interleaved paired samples and no concurrent builds. Preserve the 1.5 tok/s drift gate. Run larger concurrency and quality gates only after a repeatable benefit. No C16 or C12 qualification in these jobs. Neither the standalone build nor the diagnostic comparison constitutes authorization to deploy.

The isolated build linked successfully. check_source.py verifies the standalone patch produces the exact three intended source files with the planner, HC and routing code restored. GPU receipts belong to the combined builds only. The relinked standalone test executable differs from the earlier measured executable. Both digests are retained in segment-binaries.sha256. Do not transfer a GPU pass to the isolated executable.
Byte comparison of the two 2,720,600-byte test executables found four differing bytes, all within the generated tmpxft temporary filename for dense_ops.cudafe1.cpp.
