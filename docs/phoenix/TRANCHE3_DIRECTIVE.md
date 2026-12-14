# OPERATION PHOENIX — TRANCHE III: RECLAIM THE FRONTIER (owner directive, 2026-12-13, recorded verbatim in substance)

Accept the tranche II report and preserve every existing result and qualification verdict. PRESERVE THE MONSTER remains the governing directive. The default remains `crown-rc2-pf8192`. Profile H remains qualified and selectable. Authorize up to 5.5 additional GPU-hours, within the original PHOENIX budget. This is a narrowly scoped final engineering tranche, not another broad research campaign.

## 1. NVFP4 attention precision recovery
The upstream numerical regression has been causally localized to https://github.com/jesdga95/basalt/commit/631600e40. Reverting both NVFP4 attention dispatches to `attn_chunk_v2<6>` recovers the incumbent's exact validated task set and completion-token count. Do not repeat the historical bisection.
Investigate the actual numerical difference between the scalar FP32 and tensor-core attention implementations. Capture identical Q, K, V, masks and sparse selection inputs. Separate: NVFP4 decoding; QK arithmetic; softmax; probability conversion; P·V arithmetic; accumulator precision; segmented reduction and merge; inverse rotation and output rounding. Locate the first meaningful difference.
The FP16 probability-value operation is the primary hypothesis, not an established root cause. If confirmed, evaluate at most two bounded corrections, such as FP32 accumulation, high/residual FP16 decomposition, or probability rescaling. Compare against the original scalar FP32 implementation and an independent high-precision reference. Do not require the corrected implementation to reproduce every incidental scalar rounding difference unless necessary for qualification. Require preserved behavior, numerical fidelity and established correctness constraints.

## 2. New upstream acquisitions
Review https://github.com/jesdga95/basalt/pull/2606 and https://github.com/jesdga95/basalt/pull/2605.
PR #2606 replaces shared-memory NVFP4 expansion with direct decoding into MMA fragments. It reports materially faster attention kernels but does not establish equivalence to our scalar FP32 attention. Determine whether its execution efficiency can finance a more accurate attention implementation.
PR #2605 introduces direct-decode split-D prefill attention, fused BF16 KV append and reduced FP32 workspace traffic. Inspect its allocation and workspace strategy for Profile H.
Neither PR is authorized for unconditional promotion. Screen them only where compatible with the existing investigations. Add missing NVFP4 parity tests where necessary.

## 3. Profile H — eliminate expert-cache loans
Profile H's prefill currently borrows 1,229 expert slots and transfers approximately 10.9 GB of expert data for a 32K prompt. Reported allocation: prompt buffers 2.02 GiB; free VRAM 1.44 GiB; protected margin 1.12 GiB. Reducing the safety margin alone cannot make the full workspace fit.
Construct an allocation and lifetime inventory for the prompt workspace. Investigate: scratch buffer aliasing where lifetimes cannot overlap; reuse of inactive verification and speculative workspace; elimination of redundant FP32 activation planes; temporary release of unused scratch allocations through VMM; layer-local staging instead of unnecessarily persistent buffers; exact workspace compaction and memory alignment; nonredundant techniques from upstream #2605.
Preserve committed KV, FP32 indexing, all 16 sessions, full expert residency and the 4,194,304-token logical envelope. Do not reduce the number of expert slots or sacrifice occupied context to make prompt buffers fit. Do not blindly reduce safety reserves or disable memory-accounting guards.
The ideal result eliminates expert transfers during prompt reads. A partial result is acceptable if it substantially improves Profile H's productivity without reducing its qualified capabilities. Instrument actual transfer bytes, loan counts, prompt wall time, peak memory, cancellation and concurrent decoding. The current H profile remains the fallback.

## 4. Upstream modernization decision
The full upstream port is conditionally authorized, not mandatory. Proceed only if the corrected attention implementation or an additional measured upstream optimization establishes sufficient headroom under the existing 1.02x entry rule. Do not lower the rule. If a small, maintainable backport offers equivalent benefits with less integration risk, prefer it. Preserve CROWN's BASIN, elastic memory, shared prefixes and correctness functionality.

## 5. Do not reopen closed model experiments
Keep closed: full QSA Q8_0 restoration; K8V5 precision experiments; FP8 indexer experiments; F6; normalized expert activation; arbitrary dense precision permutations. Do not treat isolated matrix reconstruction accuracy as demonstrated model intelligence. Preserve the source code and artifacts for future research.

## 6. Evaluation and qualification
Use the established matched corpus, telemetry, stream probes, retrieval and correctness gates. The Layer 5 final split remains frozen until a candidate reaches final qualification. Before executing model-generated commands on that suite, ensure the runner provides actual filesystem confinement in addition to network isolation. Run the final suite on an isolated, low-privilege evaluation environment without access to unrelated host data or credentials. Do not tune against the final split.

## 7. Budget
Attention precision recovery 2 GPU-h; Profile H workspace optimization 1.5; additional upstream screening 0.5; integrated qualification 1.5. Redistribute according to measured evidence. Stop early if a hypothesis is falsified. CPU research, source review and distributed builds may proceed independently.

## 8. Housekeeping
Deletion of the two OVERCLOCK packs is not authorized by this directive. Preserve unrelated system state, VM disks and owner modifications. Do not restart or modify the Windows VM for PHOENIX. Do not publish upstream issues, patches or private benchmark artifacts without separate authorization. Prepare a sanitized upstream report describing the `631600e40` accuracy delta and reproduction evidence.

## 9. Final selection
Install improvements autonomously when they qualify. The default coding profile must preserve the monster's speed, context, accuracy and reliability constraints. An improved Profile H may be qualified and installed independently, even if it remains a specialized high-capacity profile rather than the default. If no candidate qualifies, retain the current configuration. Complete the final PHOENIX report and stop. No additional owner decisions are required for routine engineering work.

**Fix the demonstrated arithmetic regression. Reclaim wasted memory bandwidth. Preserve the monster.**
