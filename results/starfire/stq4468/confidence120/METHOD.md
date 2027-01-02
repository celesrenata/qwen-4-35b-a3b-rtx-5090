# Confidence-aware stopping on the 16-slot priority workload

## Selection

[tune.py](tune.py) reads the archived C16 adaptive windows in the [wider verification study](../adaptive120/METHOD.md). Slot tags link each proposal sequence to a request. Exclude warmups, untagged admission rows and suffix/series windows. Confidence values were recorded to four decimals. The original run used synchronized batches. The new GPU test uses continuous 3:1 priority refill. Replay can assess which prefixes an extra stop rule would remove on the recorded windows only.

Fit on the Python ranges and TypeScript LRU templates. Reserve the Rust CSV and Go worker-pool templates for validation, splitting by template rather than identifier. These four templates and their identifier variants were already used in earlier STARFIRE studies. They are held out from this threshold fit only. No task label goes into the engine.

The [grid](grid.txt) evaluates 19 thresholds from 0.05 through 0.95, four protected prefix lengths from 0 through 3 and either the running product or the current proposal score. The baseline is Basalt's existing selected window. Score = 0.40 × rows removed − accepted proposals removed. This is a heuristic for pricing lost progress against saved work. The [previous profile](../profile120/RESULTS.md) suggested roughly 0.13 ms per eliminated row versus 0.33 ms of verification and draft time per output token. The oracle changes later windows and graph shapes, so the ratio only ranks ideas. Higher scores are preferable. Grid columns give score, rule, removed rows, lost accepted proposals, windows shortened, original proposals and original accepted proposals.

Freeze the best rule per family in [choices.json](choices.json) before scoring other slices. [Validation output](held.txt) gives method, cutoff, protected prefix, subset, removed rows, lost accepted proposals, windows shortened, original proposals, accepted proposals and score. Neither replay scores nor acceptance alone predict changes in throughput.

## Implementation

Apply [the incremental patch](confidence.patch) after [adaptive verification](../adaptive120/v2/adaptive.patch) on the pinned tile4Limit port. The default is unchanged. With STARFIRE_ADAPTIVE_VERIFY=1 and the earlier 8/16 geometry, STARFIRE_STOP=joint discards a neural proposal and its successors when cumulative confidence first falls below 0.45. STARFIRE_STOP=point preserves up to two existing proposals and cuts on an individual confidence below 0.60 thereafter. The extra rule runs after lookup selection and before constructing the verifier input. It never expands a window. It excludes lone rounds, lookup proposals, trees, guarded and non-greedy requests. Both candidates run on eligible neural windows for every workload class. Confidence uses raw DFlash2 values, not calibrated acceptance estimates.

## GPU test and verification

The [queue job](run.sh) runs base, joint, point, point, joint, base as fresh processes. The control uses the previous adaptive binary. The candidates share a single patched binary. There are two excluded warmups per process and 128 measured 256-token completions. The [priority schedule](../latency120/METHOD.md) uses 16 slots with 32 arrivals initially and 16 more every 1.4 seconds for six bursts. Half are fresh coding, one quarter edits and one quarter repetitive Python. RTX 5090, resident STQ 4.000, 10,240 expert slots, 4,096 context, NVFP4 KV, DFlash2, prefill 2,048 and prompt cache off. No GPU profiler or draft logging during timing.

Throughput pools generated tokens over total wall time to drain the queue. First token and completion times start at scheduled arrival. Service or dispatch times start at submission. All latency columns are seconds and p95 uses nearest rank. Counts are per-queue means from BDONE. Verified rows here count offered proposals plus one anchor per slot window. They exclude forced prompt reads and separate admission tokens, as in the [profile](../profile120/README.md). Train and held are subsets of code. Repeated requests provide timing coverage without adding distinct tasks.

Use `bash verify.sh /absolute/path/to/unpatched/port` to check the archive, reproduce offline replay and the tables, verify raw streams, apply the patch stack in a temporary directory and run CPU boundaries. Omit the path to skip only the patch and compiler checks. The adjacent adaptive120 and latency120 archives are required. Build and GPU scripts use the original esnixi object paths.

## Upstream review

[Basalt PR 5325](https://github.com/jesdga95/basalt/pull/5325) explores an alternate candidate in a spare row. [Issue 5361](https://github.com/jesdga95/basalt/issues/5361) discusses a learned selector on Muse Glimmer. This experiment keeps the existing Qwen4 linear drafter and changes the stopping point only. [Issue 5685](https://github.com/jesdga95/basalt/issues/5685) discusses long-run cost estimator overflow. The added stopping rule has no persistent timing state. No upstream change was imported.
