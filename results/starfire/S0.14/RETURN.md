# STARFIRE S0.14 and S0.15 | Menagerie return | 2026-12-28 PST

## Decision

Keep the installed FOXFIRE engine, pack and flags. No promotion. Independent diagnostic and upstream experiments only. No B01, B11 or S5. Production identity and job IDs are in the restoration receipts and provenance.json.

## Why the five answers moved

s014 crossed native and DFlash2 depth 8 with two explicit prefill thresholds. The same diagnostic binary held the planner bandwidth input at 28.4, PCIe fraction 0.55, swaps 55 and ring 33. All measured chunks had the same placement signature and no missing experts. Twelve synthetic prompts per leg, eight fresh launches, 96 completions of 256 tokens at C4 × 32768. No measured prompt reuse. The native legs requested spec 0 and reported spec 1.

At 4096 six chunks selected stream_all. At 5120 zero did. The chunk T was five shorter than reported prompt length for this fixture by multiset comparison. The test included actual T=4096. Changing the threshold reproduced changed text for cases 0,5,7,10,11 and changed first-token records for those plus 6. Every token byte string and returned probability record matched the corresponding S0.13 reference within each threshold. DFlash2 was unnecessary for the difference. Which path gives better answers remains unknown. The threshold also affects scratch layout, grouping and fused MoE dispatch. The comparison does not isolate one arithmetic instruction.

## Adaptations against the 60-patch production source

- Basalt [#5234](https://github.com/jesdga95/basalt/pull/5234) keys HC tensor maps by down address plus five dependent addresses. Changed and omitted injections, 208 stress reads and wide HC8 cases passed. This change is always present in the experiment binary, even with both optimization switches off. No evidence that live weights trigger the bug.
- [#4057](https://github.com/jesdga95/basalt/pull/4057) fuses post-attention dynamic convolution, residual, RMSNorm and BF16 packing for DFlash2. sf_fuse=1, solo and batch. Zero differences across 22 kernel cases. CUDA events over 200 iterations after five warmups measured 6.77 to 3.82 µs at T=8 and 8.15 to 7.49 µs at T=320. One ordered microbenchmark, no server uplift inferred.
- [#3236](https://github.com/jesdga95/basalt/pull/3236) skips ahead route estimation when the next layer is fully resident. sf_route=1. Nine copy tests and the additional residency and lending checks passed. A missing host snapshot keeps the prior route calculation.
- [#5202](https://github.com/jesdga95/basalt/pull/5202) ranks whole blocks plus the visible tail. This is a separate engine with changed selection semantics. Preserve FOXFIRE's 2048 prompt and 4096 FP8 decode budgets. GPU checks passed 30 dual-budget shapes with a CPU oracle on selected queries, 33 selftest shapes, 16 active-bound cases, 30 two-pass cases and segmented parity. The largest dual-budget fixture was 1,048,576 cells. Synthetic scoring and selector tests cannot establish end-to-end model quality, actual FP8 activation parity or million-token serving capacity.

## Run history

s015 passed all seven GPU programs. The experimental server then failed to import serve because stage.sh had an unset package root and linked /serve. The job exited 4 and restored. Use expfixed.path, discard experiments.path for launch. All six links in the replacement were checked against the incumbent and the binary compared byte for byte. stage.sh now requires valid targets. s015b matched the control and all-off arms then exited 1 on a positional argument check for the second --exp. Restoration passed. s015c uses a single comma-separated argument and preserves full argument validation. Failed runs are separate from the complete comparisons.

## Reproduction and next review

From this directory run python3 -B verify.py, python3 -B timing.py and sha256sum -c SHA256SUMS. Keep ../S0.13/data/c4_spec_fwd.jsonl and c4_spec_again.jsonl available. Apply diagnostic.diff and ports.diff with patch -p1 in an isolated production-source copy to reproduce the experiment sources. For QSA apply only qsa.diff to another clean production copy. Each diff passed a zero-fuzz dry run. The standalone ports.diff includes the unconditional HC map fix. Separate it from the opt-in changes before release review. Preserve the base license. The job scripts are historical receipts tied to one-time units and local Nix store paths.

Prioritize per-branch execution counters at graph construction and replay, then run the bounded variant through graph replay. Use a separate tracing build for prefill/experts.hpp, capture the first differing layer and row for actual T=4096, and verify the dispatched FP4 math before any production threshold proposal. Avoid mixing startup plans in A/B. Require stable controls, frozen quality, C16 capacity, long-context and rollback gates before any promotion. No timing extrapolation from four short slots.

PR hunks #3663 failed all ten moe_tile.cu hunks. #3248 requires absent split selector headers. #5135 has mismatched prefill and serving interfaces. See *.dryrun. Avoid a wholesale update. [#5202 upstream quality data](https://github.com/jesdga95/basalt/pull/5202) reports a paired top-1 change of −0.005841 ± 0.008464 percentage points, so there is no demonstrated accuracy gain. Test retrieval at 4-cell boundaries separately.

For frozen-suite additions use [#4551](https://github.com/jesdga95/basalt/issues/4551) to design mixed prefill/decode overlap traffic, [#1638](https://github.com/jesdga95/basalt/issues/1638) for unintended language-switch scoring and [#1648](https://github.com/jesdga95/basalt/issues/1648) for long completions with phantom tool calls. These are upstream reports. Local reproduction remains open.


## S0.15c paired replay

96 measured completions, 24,576 token records including reported top-two probabilities. All matched the 4096 reference at C4 × 32768, including both runs each of the diagnostic control, HC-only, HC with fusion and HC with route skip. Flags verified, kernel invocation counts unmeasured. End-to-end speed rejected. Opening and closing server medians differed by 5.15 tok/s in s015c and 3.50 in s014 against the 1.5 limit. No sampled thermal slowdown in either job. Profile checks cover the 10,240 expert slots and 2249 MiB arena. The requested 35260 resident cap exceeds each screening context and metrics report kv_resident=0 for these short slots. This run cannot establish full-profile memory feasibility.

## S0.16 decision for Menagerie

Use actual_draft_parity.cpp and native_stats.py. The original upstream benchmark used three kernels while this engine already packs during normalization. S0.16 uses the actual dyn_conv2_add + wgemm::norm_pack control. All 22 comparisons passed bitwise for residual, FP32 normalized and packed BF16 buffers. Times below are CUDA event means per 200 iterations, five warmups, five ABBA blocks at hidden width 2048 and group 16. Each row reports medians of block means and median paired reduction. Timing uses one segment, synthetic data and a reused residual buffer. Multi-segment speed is unknown.

| Rows | Existing µs | Fused µs | Time saved | Blocks faster |
|---|---:|---:|---:|---:|
|8|4.410|3.825|13.27%|5/5|
|32|4.545|3.860|15.07%|5/5|
|128|4.925|4.025|18.38%|5/5|
|320|6.860|7.520|−9.62%|0/5|

Apply bounded.diff after ports.diff for next screening only. It keeps fusion default-off and limits opt-in to the three measured winning shapes. The dflash2.cpp translation unit compiled to bounded.o. This variant has not been linked or run. Confirm actual N, group, window segmentation and hit counts before benchmarking. Do not use engine/ as a clean build input, it is incremental scratch. Reconstruct from base/ and the named diffs. No weight, deployment or routing changes. All five jobs verified production restoration including the two aborted launches.
