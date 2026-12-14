# OPERATION PHOENIX — TRANCHE II: PRECISION WITHOUT PENALTY (owner directive, 2026-12-13, recorded verbatim; bullet lists joined inline, wording unchanged)

The tranche I report is accepted.

PRESERVE THE MONSTER remains the governing directive.

The deployed `crown-rc2-pf8192` configuration remains the minimum operational reference. The qualified high-capacity profile `crown-rc2-hc16x256k` is accepted and must be preserved.

Tranche I consumed 3.94 of the original 12 GPU-hours. Authorize the remaining approximately 8.06 GPU-hours for targeted investigation, integration and final qualification.

Do not restart completed investigations.

## 1. Correct the historical measurement interpretation

The discovery concerning `BASALT_QWEN4_PROMPT_WHOLE=1` is significant.

Preserve every historical result, but annotate comparisons affected by the missing environment variable.

Do not attribute the entire historical CROWN performance deficit to weight or KV precision.

All new promotion measurements must hash or otherwise record: engine identity; pack identity; complete command line; relevant environment variables; prompt execution policy; concurrency; context configuration; drafter configuration; telemetry.

Fail closed on configuration mismatches.

Ensure every requested probe mode actually loads and executes before accepting an identity result.

## 2. Priority zero: selective QSA restoration

The most promising remaining economical accuracy hypothesis is restoring QSA projections while retaining the incumbent's fast representations for other tensor families.

Implement mixed dense-representation support permitting Q8_0 QSA projections alongside existing `dense_i8` sections.

Requirements: start from the incumbent R0M-KV pack; restore selected QSA tensors from the original higher-precision checkpoint, not by requantizing the incumbent's already-quantized weights; preserve all unrelated target tensors byte-for-byte; preserve the existing DFlash2 drafter; preserve NVFP4 KV; preserve FP32 indexing; preserve expert residency; preserve the live context envelope; preserve one-part prompt-read behavior.

Identify exactly which QSA tensors are restored and account for their additional weight storage.

Do not route unrelated dense operations through a slower generic execution path.

First establish a control proving that the mixed-representation loader does not alter behavior when no tensors are replaced.

Then screen one credible all-QSA-restored candidate.

Measure: independent BF16 fidelity; critical tool behavior; retrieval; paired historical corpus outcomes; native throughput; speculative throughput; draft acceptance; prefill throughput; validated tasks/GPU-hour; peak VRAM and context admission.

If the candidate improves fidelity or accuracy but exceeds the permitted performance regression, profile the QSA execution path.

Determine whether the cost originates from weight traffic, unpacking, projection arithmetic, workspace allocation or kernel dispatch.

Only if the evidence supports it, evaluate one cheaper selective restoration of a relevant QSA subfamily.

Do not expand into exhaustive layer permutations.

## 3. Priority zero: complete the modern upstream investigation

Modern upstream kernels demonstrated: approximately +7.1% single-stream throughput; +3–8% aggregate throughput; +3–5% prefill throughput.

With the one-part prompt-read behavior restored, U+W demonstrated 1.022x incumbent validated productivity, but only 144/185 validated tasks.

The modernization opportunity remains credible.

Do not lower the preregistered accuracy threshold.

Instead, identify the numerical regressions separating U+W from RC2.

Use the existing lost-task set and 70-case greedy identity fixture as diagnostic development workloads.

Compare identical prompts, configurations and tensor identities.

Localize differences by subsystem: 1. Dense projection arithmetic. 2. GDN recurrence. 3. QSA preparation and scoring. 4. Routed and shared-expert execution. 5. Hyper-connections. 6. Final projection. 7. Speculative verification.

Use captured intermediate activations to locate the first meaningful divergence.

Where a historical upstream commit bisect is practical, use it. Where structural changes make intermediate revisions incompatible, compare subsystem implementations instead.

Do not assume numerical regressions are monotonic across commits.

Investigate whether a small number of compatibility changes can recover incumbent behavior while preserving modern upstream's faster kernels.

If successful, proceed with the subsystem port using the existing local patch inventory.

Preserve BASIN, elastic memory and nonredundant prefix functionality.

Do not replay all 58 patches indiscriminately.

## 4. Priority one: QSA batch invariance

The partition investigation has excluded: speculation; checkpoint restoration; simple boundary alignment as a general correction; the two-pass scorer; top-k tie-breaking.

Scores already diverge at position 3 of the first QSA layer.

Concentrate on projection GEMMs and their surrounding numerical preparation.

Construct a fixture comparing identical input rows under different GEMM row counts.

Instrument: input activations; weight decoding; activation quantization and scales; accumulation precision; kernel selection; split-K behavior where applicable; output rounding; projection outputs.

Determine whether different row counts select different arithmetic implementations or change quantization behavior.

Cross-reference the selective QSA restoration experiment.

If higher-fidelity QSA projections also improve partition consistency, measure that relationship explicitly.

Do not assume the two phenomena share a cause.

Prefer a correction that preserves existing throughput.

Canonical partitioning may be evaluated as an operational mitigation, but must not be represented as general numerical invariance.

## 5. Priority one: accelerate the qualified high-capacity profile

Profile H is an accepted qualified configuration: 16 x 262,144; 4,194,304 logical tokens; FP32 indexer; all 10,240 experts resident; retrieval 706/720; no historical corpus task loss.

The primary performance deficiency is tiered prefill.

Profile the approximately 14% prefill loss.

Determine whether the dominant cost is: historical KV gathering; PCIe transfer; hot-cache population; synchronization; memory allocation; gather-kernel dispatch; avoidable tiering of newly generated prompt data.

Investigate whether a device-resident prompt staging path, improved gather scheduling or exact overlap can remove the cost without increasing persistent memory commitments.

Do not sacrifice expert residency or occupied context capacity.

If modern upstream is successfully integrated, determine whether its physical prefix sharing and memory implementation provide a nonredundant improvement.

Keep Profile H selectable even if it cannot meet default-profile productivity requirements.

## 6. FP8 indexer and K8V5 closure

Keep FP32 indexing as the default.

The vLLM comparison did not establish a concrete corrective hypothesis sufficient to reopen compressed-indexer research.

Do not continue arbitrary FP8 scaling, FP16 or selective precision permutations.

K8V5 on incumbent weights recovered four to seven tasks but failed the performance constraints.

Keep the implementation and evidence.

Do not promote it.

Only reconsider K8V5 if modern upstream or a demonstrated gather-kernel correction materially changes its measured cost.

## 7. Complete the engineering-capability evaluation

The historical corpus is useful but has been extensively exercised throughout previous campaigns.

Build a small executable implementation of the specified Layer 5 engineering-capability suite.

Prioritize first-attempt success, accurate tool reporting, code changes verified through tests, and recovery from failed commands.

Freeze independent evaluation material before candidate testing.

Do not build an unnecessarily elaborate benchmarking framework.

Use the suite to verify that any claimed accuracy improvement extends beyond familiar historical corpus tasks.

## 8. OmniRoute authorization

The owner authorizes correcting the existing default endpoint metadata and concurrency configuration.

The current engine supports 149,504 tokens per session and six concurrent sessions, while OmniRoute reportedly advertises 128,000 tokens and permits only four concurrent connections.

Verify the exact meanings of these settings.

Where compatible: advertise the actual supported context envelope, accounting for reserved output tokens and template overhead; permit six concurrent sessions; ensure alias routes share appropriate admission accounting; prevent aggregate admissions from exceeding the engine's supported capacity; validate behavior at the context boundary; validate six simultaneous requests.

Do not advertise the high-capacity profile through the default endpoint unless that profile is actually active.

Profile H remains explicitly selectable and must not enter automatic routing without appropriate independent serving validation.

Do not create competing GPU-resident engines merely to expose multiple profiles.

## 9. Budget and execution

Use the remaining initial GPU budget approximately as follows: selective QSA restoration: 2 GPU-hours; upstream numerical isolation: 2 GPU-hours; QSA batch-invariance diagnosis: 1 GPU-hour; Profile H prefill: 1 GPU-hour; integrated qualification: 2 GPU-hours.

These allocations may be redistributed autonomously according to evidence.

Use all available Gremlins for builds, implementation and CPU-side analysis.

Do not consume the entire budget merely because it is available.

Reject unsuccessful hypotheses promptly.

## 10. Final candidate selection

PRESERVE THE MONSTER remains mandatory.

A candidate must demonstrate meaningful accuracy improvement without: more than 5% representative raw-throughput regression; lower validated productivity beyond measurement uncertainty; reduced live context; reduced qualified high-capacity capability; expert eviction; new critical tool or correctness failures.

Compare actual integrated configurations.

Do not promote isolated subsystem benchmark results.

If a candidate qualifies, install it autonomously and verify the endpoint.

If none qualifies, retain the existing RC2 default and qualified H profile.

Preserve every previous qualification verdict.

Produce a concise tranche II report explaining which hypotheses succeeded, which failed, and what was actually installed.

No new campaign is required.

**Recover accuracy from the cheapest possible numerical changes. Use modern upstream to gain headroom. Preserve the monster.**

## Addendum 2026-12-13: targeted upstream intelligence (owner, summary of the verbatim text in the conversation)
P0: QSA projection batch invariance — upstream PR #1108 (pinned cuBLASLt algorithms, split-K=1, `prefill_width_test.cpp`); check whether dense_i8 and QSA projection paths bypass the pinned algorithms, select kernels by row count, or fall back at unsupported widths; do not apply the pinned algorithm indiscriminately (narrow-width cost).
P0: economical Q8_0 QSA restoration — use upstream's Q8_0 INT8 tensor-core prefill (0.7.2) and wide-window `dense_tc` / `dense_tc_pair` MMA (0.7.3); audit the mixed native-dense/INT8-indexer activation-plane initialization defect; validate buffer initialization, ownership, activation rounding and dispatch before attributing numerical changes to restored weights.
P0: upstream numerical regression attribution — commits 50e06P0: upstream numerical regression attribution — commits 50e06P0: upstream numerintory; which differences exist between RC2 and U+W; QSA/GDN preparation, intermediate rounding and verification arithmetic first; identical captured inputs.
P1: independent reference — libosmos (batch-invariant QSA scoring, selection, attention); transferable techniques only, no port. FP8 indexer research stays closed. No GPU budget expansion, no new research track.
