# OPERATION PHOENIX (2026-12-13): owner directives, recorded verbatim (in the first text, bullet lists are joined into inline lists; wording unchanged)

Two owner texts. The second, "PRESERVE THE MONSTER", takes precedence over any conflicting priority, objective, selection rule or strategy in the first. The older files in `docs/phoenix/` (R0MKV gates, HAWKEYE3, PHOTON, CONVERGENCE, INTEGRATED, SERVING_PATH, CUDA135, MASTERMIND_BRIEF_2026-12-09) belong to an earlier campaign that used the same directory name; they are historical evidence and are not edited.

Owner clarification in conversation before the governing text (2026-12-13): the 8 to 12M-token capacity runs (12x1M, 36x256K, 16x256K+4x1M) all used the FP8 indexer; at FP32, 16x256K (4.19M) passes and the 8M mixed shape does not fit (CR-15).

---

# PHOENIX — Governing directive: PRESERVE THE MONSTER

This directive takes precedence over any conflicting priorities, objectives, candidate-selection rules or optimization strategies in the PHOENIX specification.

## Fundamental objective

We are not willing to sacrifice FOXFIRE's exceptional inference speed, concurrency or context capacity in exchange for improved model accuracy.

The objective is to move the accuracy, performance and capacity frontier outward simultaneously.

We are developing a more intelligent version of our existing high-performance engine, not replacing it with a conventionally slow higher-precision inference engine.

## 1. Preserve existing capabilities

Treat the deployed CROWN RC2 configuration as the minimum operational performance reference.

Preserve:

- Exceptional native decode throughput.
- Exceptional DFlash2 speculative throughput.
- Aggregate concurrent throughput.
- All 10,240 routed experts resident in VRAM.
- Existing live context capacity.
- BASIN heterogeneous memory.
- Elastic mixed-context allocation.
- Prefix sharing and reuse.
- Existing experimental high-capacity capabilities.
- Existing correctness improvements.
- Validated autonomous engineering productivity.

Distinguish deployed capacity, qualified capacity and experimental capacity. Preserve all three categories without falsely claiming that experimental capabilities are qualified.

Do not discard completed memory architecture or speculative execution capabilities to simplify modernization.

## 2. Performance is a constraint, not a secondary preference

The previous directive's ordering of intelligence first, productivity second and raw speed third must not be interpreted as authorization to materially reduce performance in exchange for intelligence.

Instead, enforce a multi-objective improvement strategy.

Provisional promotion constraints:

- Validated tasks/GPU-hour must equal or exceed the matched incumbent within established measurement uncertainty.
- Native and speculative single-stream throughput must retain at least 95% of the matched incumbent.
- Aggregate throughput must retain at least 95% of the matched incumbent at representative concurrency.
- Existing live context capacity must not decrease.
- Expert residency must remain complete.
- Long-context and heterogeneous-memory capabilities must not regress.
- No new genuine critical tool behavior or correctness regressions.

Establish matched measurements before applying these requirements.

The 5% raw-throughput tolerance is a maximum reasonable trade-off for a meaningful, independently demonstrated accuracy improvement, not a target.

Prefer configurations that improve both accuracy and performance.

Do not select a configuration with materially worse execution speed merely because it validates more tasks per individual corpus run.

## 3. CROWN's dense K8V5 result is evidence, not the desired destination

CROWN demonstrated 170/185 historical corpus successes using dense Q8_0 restoration and K8V5.

However, its measured productivity was only 962.4 validated tasks/GPU-hour, compared with approximately 1,583 for the deployed engine.

That performance trade-off is unacceptable for PHOENIX's primary deployment.

Use the result to identify recoverable model intelligence, not as justification for replacing the current engine.

## 4. Prioritize economical accuracy improvements

Investigate accuracy improvements that do not require substantially more inference computation or memory traffic.

Highest-priority hypotheses:

A. Incumbent R0M-KV weights with K8V5.

B. Selective restoration of only the dense tensors demonstrably responsible for accuracy improvements.

C. QSA numerical consistency and partition-independent sparse selection.

D. FP8 indexer preparation and arithmetic differences relative to vLLM and SGLang.

E. Higher-precision refinement of compressed indexer candidates where economically feasible.

F. Exact memory-management improvements that reclaim VRAM for accuracy without reducing context.

Do not assume uniformly increasing precision is the correct solution.

The ideal candidate improves accuracy while preserving the incumbent's computational characteristics.

## 5. FP8 indexer investigation is a strategic priority

The FP32 indexer consumes approximately 1,290 bytes per logical token, compared with approximately 330 bytes for FP8.

At 8.39M logical tokens, this represents approximately 7.5 GiB of potential VRAM savings.

Recovering FP32-quality sparse selection at substantially reduced storage cost could enable:

- Larger context capacity.
- Increased concurrency.
- Additional speculative workspace.
- Higher-fidelity KV.
- Selective higher-precision weights.
- Improved hot-cache residency.

Investigate why the external vLLM and SGLang FP8 QSA implementations appear viable while our existing FP8 experiments fail qualification.

Compare actual implementations using matched activations.

Investigate numerical preparation, normalization, pooling, rounding, scaling, accumulation and sparse selection.

Do not reopen arbitrary compressed-indexer experiments without a concrete implementation hypothesis.

Do not promote FP8 unless it passes actual numerical, retrieval, behavioral and performance qualification.

## 6. Use modern upstream to recover performance headroom

Modernization must preserve the exceptional characteristics of the current engine.

Porting to modern upstream is not itself a success.

Benchmark the pristine upstream foundation and each major integration boundary.

If upstream introduces a regression in an area where our existing implementation is superior, retain or adapt the local implementation.

Do not delete a proven local optimization merely because upstream has implemented a feature with the same name.

Prefer upstream implementations when their correctness, maintainability and performance justify the replacement.

The rebase should provide additional performance and memory headroom that can potentially finance economical accuracy improvements.

## 7. Reject false improvements

The following are not acceptable primary-engine improvements:

- Higher accuracy with substantially lower decode throughput.
- Higher accuracy with substantially lower validated productivity.
- Higher accuracy obtained by reducing context capacity.
- Higher precision obtained by evicting routed experts.
- Increased context obtained through unqualified numerical degradation.
- Faster inference obtained through genuine behavioral regressions.
- Synthetic throughput records obtained by changing the workload or counting draft tokens.
- Architectural simplification that removes valuable existing capabilities.

Research configurations may explore these trade-offs, but they must not automatically become deployment candidates.

## 8. Evaluate the complete Pareto frontier

Record each finalist across:

- Historical and independent accuracy.
- Critical tool reliability.
- Numerical fidelity.
- Native throughput.
- Speculative throughput.
- Validated tasks/GPU-hour.
- Prefill performance.
- Multi-turn latency.
- Logical and occupied context.
- Concurrent session capacity.
- Expert residency.
- GPU and host memory pressure.

Eliminate dominated candidates.

Select from candidates satisfying the minimum performance, context and correctness constraints.

Use the remaining engineering budget to improve the most promising nondominated configurations.

## 9. Final outcome

If no new configuration improves intelligence without unacceptable sacrifices, retain CROWN RC2.

Do not install a slower or lower-capacity engine merely to declare PHOENIX successful.

The final selected configuration should preserve everything that made FOXFIRE exceptional while improving its intelligence and reliability.

**We are not replacing the monster. We are evolving it.**

---

# OPERATION PHOENIX
## FOXFIRE modernization, accuracy reclamation and useful inference productivity

**Begin implementation immediately. This is an autonomous execution directive, not a request to produce a proposed specification and stop.**

CROWN is complete. Preserve its artifacts, results, qualification failures and deployed configuration.

PHOENIX replaces the previous optimization strategy.

Our objective is no longer to accumulate individual kernel optimizations or maximize synthetic token throughput. Our objective is to deliver the most capable, reliable and productive autonomous coding inference engine achievable on the existing hardware.

## 1. Infrastructure and starting point

Repository: `celesrenata/qwen-4-35b-a3b-rtx-5090`

Upstream inference engine: https://github.com/jesdga95/basalt

Target hardware: esnixi; NVIDIA RTX 5090, 32 GB VRAM; Ryzen 9 3900X; 128 GB DDR4; existing NVMe storage; four Gremlins available for distributed builds, CPU analysis and test preparation; existing NixOS infrastructure; existing gpuq coordination; OmniRoute and Menagerie as primary inference consumers.

Current deployed profile: `crown-rc2-pf8192`. Current engine SHA256: `549178402b3502e8d4b14c89157b93f59b97e69d930aad5a5883dc3ce88504ec`. Current target pack: R0M-KV, SHA256 `713ac2fbcf8e6a97d252fa55feba7a2c21fd347e4c315ddcbc547cddcd8f646c`.

Current configuration: NVFP4 KV; FP32 sparse indexer; DFlash2 depth 8; six concurrent sessions; 149,504 tokens per session; prefill 8192; all routed experts resident; 897,024 configured logical tokens.

Current measured median productivity: 1,582.8 validated tasks/GPU-hour. Historical corpus accuracy: 147/185.

Verify actual live identities before beginning. Do not overwrite the incumbent or discard its rollback configuration.

Read the CROWN report, CR15 results, CR15 upstream review and relevant raw artifacts.

Do not repeat completed investigations without a specific reason.

## 2. New engineering philosophy

Every experiment must answer a meaningful question.

Before scheduling an experiment, identify: the hypothesis; the relevant existing evidence; the independent variable; the expected benefit; the measurement; the acceptance condition; the rejection condition; the maximum investigation budget.

Do not create speculative optimization work merely because additional theoretical improvements exist.

Use CPU-side preparation and parallel Gremlin builds aggressively.

GPU experiments may proceed autonomously through gpuq. No maintenance windows, owner approvals or artificial quiet periods are required.

Prevent incompatible GPU workloads from overlapping, but otherwise keep the infrastructure working.

Do not restore the incumbent between individual experiments unless necessary.

Restore or deploy the selected working configuration at the end of each coherent experimental tranche.

## 3. Objectives

### Mandatory objectives

- No new genuine critical tool behavior regressions.
- No silent state corruption.
- No incorrect speculative ownership.
- No isolation or cancellation regressions.
- Reproducible measurements.
- Validated improvement over the incumbent before deployment.
- Preserve all routed experts in VRAM for the normal coding profile.
- Maintain API and OmniRoute compatibility.

### Primary improvement objectives

- Increase first-attempt task success.
- Increase validated tasks/GPU-hour.
- Reduce retries and wasted model output.
- Improve long-running agent reliability.
- Establish a maintainable modern upstream foundation.

### Accuracy targets

- Recover at least 157/185 historical corpus successes.
- Pursue 170/185 where economically achievable.
- Pass the established reasoning-retrieval requirements.
- Improve independent BF16 fidelity without sacrificing genuine behavioral reliability.

### Productivity targets

- Initial meaningful target: 1,700 validated tasks/GPU-hour.
- Strong target: 1,800.
- Stretch target: 2,000+.

Native and aggregate tokens/s remain diagnostic metrics, not reasons to extend the project indefinitely.

### Capacity targets

- Preserve the current deployed context envelope.
- Qualify the demonstrated 4.19M-token FP32-indexed tiered capacity.
- Improve mixed-context capacity through exact memory-management improvements.

Do not use an unqualified compressed indexer to claim a larger deployable context envelope.

The previously reported 8.39M-token mixed-context result used FP8 indexing and is not qualified at FP32.

## 4. Workstream A: modern upstream foundation

CROWN RC2 was approximately 600 commits behind the bases of recently investigated upstream PRs.

Continuing to cherry-pick isolated patches into that foundation is no longer sustainable.

### A1. Preserve the complete local patch inventory

Identify and categorize all local changes between the appropriate historical upstream ancestor and the deployed RC2 engine.

Produce a dependency map separating: model-specific changes; correctness fixes; performance changes; K8V5 representation; BASIN heterogeneous KV; elastic allocation; prefix reuse; serving modifications; build and packaging changes; benchmark and qualification infrastructure.

Classify each local change as: already implemented upstream; superseded by upstream; still required; experimental; rejected; unnecessary.

Do not mechanically replay every historical commit.

### A2. Establish an upstream reference

Fetch the current upstream repository.

Identify: latest stable release; current main SHA; relevant architectural changes; current open and merged PRs; changes in pack compatibility; changes in sparse attention, GDN and DFlash2; changes in elastic memory and CUDA VMM.

At the time of this directive, Basalt 0.7.3 is the latest tagged release. Verify whether that remains true.

Select a reproducible modern upstream commit as the foundation.

Build and benchmark pristine upstream before adding local optimizations.

Use the same incumbent target pack wherever compatible.

Measure compatibility, numerical behavior, memory usage, throughput and draft acceptance.

If pristine upstream already supersedes a local optimization, remove the redundant local implementation.

### A3. Construct PHOENIX

Use a new isolated branch and reproducible Nix derivation.

Port local functionality by subsystem rather than replaying the entire historical patch stack.

Recommended integration order: 1. Model and pack compatibility. 2. Mandatory correctness fixes not already upstream. 3. K8V5 representation. 4. Essential local memory functionality. 5. Serving integration. 6. Accepted local performance improvements.

Validate each subsystem sufficiently to identify integration errors.

Do not port rejected CROWN experiments merely because their code exists.

If the new upstream memory subsystem makes portions of BASIN obsolete, adopt the simpler equivalent implementation where correctness and performance justify it.

Preserve exact stored KV representations and expert residency.

### A4. Upstream acquisition queue

Evaluate the following against the modern foundation, not the old RC2 base: #2361 batched DFlash2 ring writes; #2545 deferred GDN state commits; #2509 adaptive speculative scheduling; #2511 physical CUDA VMM prefix sharing; #2553 concurrent session-prefix sharing; #2434 checkpoint batching; #2418 tool grammar correction and dependencies.

References: https://github.com/jesdga95/basalt/pull/2361, /2545, /2509, /2511, /2553, /2434, /2418.

Verify current status and dependencies.

Prefer already-merged upstream implementations.

Do not assume that externally reported improvements transfer to esnixi.

The previous RC2 results remain relevant: #2361 alone showed no gain, and #2509 did not show a compelling improvement in the reported greedy all-resident regime.

These are opportunities to evaluate, not mandatory merges.

## 5. Workstream B: isolate the actual accuracy improvement

This is the highest-priority model experiment.

CROWN demonstrated: Incumbent R0M-KV + NVFP4: 147/185. Dense Q8_0 + NVFP4: 162/185. Dense Q8_0 + K8V5: 170/185. Dense Q8_0 + INT8: 156/185, repeat 154.

The dense Q8_0 pack introduced substantial computational overhead and tool behavior regressions.

We have not conclusively isolated the contribution of K8V5 when used with the faster incumbent weights.

### B1. Controlled factorial

Use a common engine supporting both NVFP4 and K8V5.

| Arm | Target weights | KV |
|---|---|---|
| P00 | R0M-KV | NVFP4 |
| P01 | R0M-KV | K8V5 |
| P02 | R0-dense-q8 | NVFP4 |
| P03 | R0-dense-q8 | K8V5 |

Use: identical engine identity; FP32 indexer; identical prompt templates; identical sampling policy; identical context ceilings; identical concurrency; identical prefill settings; matched DFlash2 drafter identity and settings; identical grading.

Where supported, use the existing proven K8V5-capable engine to begin this experiment while upstream modernization proceeds in parallel.

Do not wait for the rebase to finish before answering the missing accuracy question.

Verify target tensor identities and ensure the only differences are the intended factors.

Use a prespecified screening set first.

Advance promising arms to the full historical corpus and independent evaluation.

The existing CROWN results may be reused only where engine and configuration identities establish equivalence.

### B2. Determine causal contributions

Measure: weight restoration effect; KV representation effect; interaction between restored weights and KV precision; changes in output length; changes in draft acceptance; changes in prefill and decode cost; changes in critical tool behavior; changes in retrieval.

Use paired task outcomes, not just total counts.

Determine whether P01 recovers a meaningful portion of the 23-task improvement seen with P03.

Do not assume the effects of weight and KV changes are additive.

### B3. Candidate advancement

Prioritize P01 if it improves accuracy while retaining substantially more of the incumbent's execution rate.

Advance only candidates with a credible path to better validated productivity and tool reliability.

If P01 is ineffective, close the hypothesis.

Do not expand into dozens of arbitrary KV formats.

Do not reopen F6, BF16 HC, BF16 PLE or normalized expert activation without genuinely new evidence.

## 6. Workstream C: partition-independent numerical execution

CROWN diagnosed an inherited numerical inconsistency in QSA.

The same prompt processed with different chunk boundaries can produce different sparse-attention selections and different output.

Key evidence: speculation enabled and disabled produce identical local behavior; cache restoration is not responsible for the reproduced B0 case; fresh checkpointed reads and restored reads match bitwise when their partitions match; changing prompt chunk boundaries changes 240 of 250 examined QSA selection rows after the boundary; top-20 log probabilities diverged by up to 4.13 nats; the earlier 1.97-nat A2 comparison used different input prompts and must not be treated as equivalent-input evidence.

This is now a focused correctness investigation.

### C1. Establish a minimal reproducible fixture

Extract the B0 case into a standalone numerical regression test.

Use identical tokenized prompts with controlled differences in: chunk size; chunk boundaries; checkpointing; cached versus uncached execution; prompt versus decode path; speculative versus native execution.

Compare corresponding token positions only.

Freeze the fixture before implementing a correction.

### C2. Locate the first divergence

Instrument relevant execution paths.

Capture, where practical: QSA input activations; query projections; indexer scores; selected sparse cells; tie-breaking behavior; reduction order; attention output; GDN recurrent state; position state; KV codes and scales; final logits.

Identify the first numerically meaningful divergence rather than merely observing different final output.

Check whether the modern upstream foundation already addresses the relevant path.

### C3. Evaluate bounded corrections

Candidate approaches include: canonical prompt partitioning; chunk-independent sparse selection; deterministic accumulation or reduction; consistent boundary handling; stable tie-breaking; consistent prompt/decode arithmetic; checkpoint alignment to a canonical partition.

Do not merely force one benchmark to reproduce a chosen answer.

A cold-read partition matching a warm-read partition may be a useful operational mitigation, but it does not establish general partition independence.

Distinguish mitigation from correction.

Evaluate the turn-end checkpoint case separately, since it includes rows originally computed through decode.

### C4. Acceptance

Require identical-input numerical comparisons.

Any claimed general correction must be validated across representative chunk sizes, checkpoint positions, long contexts and speculative modes.

Use bitwise equality where the implementation is intended to be exact.

Otherwise use a prospectively established numerical tolerance, stable selection requirements and greedy behavior checks.

Measure overhead.

Do not sacrifice substantial throughput for exactness without establishing the practical accuracy and reliability benefit.

Preserve the inherited finding as open if the general problem is not resolved.

## 7. Workstream D: evaluate intelligence as useful engineering capability

The existing historical corpus remains useful, but repeated optimization against it creates overfitting risk.

The 22-task multi-turn workload is saturated and cannot distinguish model intelligence.

Introduce a stronger evaluation layer reflecting actual Menagerie usage.

Cover: repository navigation; evidence-grounded code analysis; multi-file modifications; build and test execution; debugging; tool authorization; accurate reporting of tool execution; recovery from failed commands; long-context reasoning; repeated repository-context reuse; multi-turn correction and task continuation.

Prefer reproducible repository fixtures and executable tests over subjective grading.

Use public or explicitly authorized evaluation material.

Do not send private repository contents to external services.

Separate: development fixtures; historical regression corpus; independent final evaluation.

Do not expose independent evaluation answers to inference optimization or model training.

If the previous held-out set has already influenced candidate design, do not present it as untouched.

Preserve previous benchmark results for continuity.

### Primary metrics

First-attempt success; eventual success within a fixed retry budget; GPU seconds per successful task; validated tasks/GPU-hour; generated tokens per successful task; tool execution honesty; critical tool behavior; corrective interventions required; multi-turn latency.

Raw generation throughput remains an explanatory metric.

## 8. Workstream E: optimize only the strongest candidate

After the controlled accuracy experiments and upstream reference measurements, identify the remaining candidates.

Profile those candidates.

Do not begin broad kernel work until a specific bottleneck is demonstrated.

### E1. Dense computation

If a higher-fidelity dense pack remains competitive, determine precisely why Q8_0 restoration costs approximately 9% at C1 and 24% at C6 in the historical probes.

Separate: GDN projections; QSA projections; shared expert projections; memory traffic; quantization unpacking; Tensor Core utilization; kernel launch overhead; verification-window execution; CUDA graph behavior.

Identify the exact operations accounting for the lost execution time.

Investigate SM120-specific execution paths only when the profiler supports a credible benefit.

Do not confuse theoretical arithmetic throughput with attainable kernel throughput.

### E2. KV representation

Measure the actual cost of K8V5 relative to NVFP4.

Separate: KV writing; dequantization; sparse attention; indexer cost; GPU memory bandwidth; host memory access; PCIe traffic; hot-cache behavior.

Preserve exact K8V5 representation semantics.

Do not change the mathematical representation while describing the result as a lossless kernel optimization.

### E3. Speculation

DFlash2 attachment to the dense pack succeeded and acceptance did not deteriorate.

Reuse that evidence.

Tune speculative execution only after establishing where its costs arise on the modern engine.

Measure accepted output rather than proposed tokens.

Avoid exhaustive depth and verification-width sweeps.

### E4. Memory architecture

Use the modern upstream VMM and prefix infrastructure where beneficial.

Preserve nonredundant BASIN capabilities.

Prioritize: FP32-indexed capacity; correct expert-residency accounting; physical prefix sharing; elastic host backing; refcounted lifetime management; copy-on-write; mixed-context scheduling.

Do not attempt to reach the previous FP8-based capacity by quietly changing indexer precision.

## 9. Resource accounting and experiment discipline

Record the following for decisive GPU experiments: engine and pack hashes; exact command line; environment variables; GPU clocks; memory clocks; temperature; power; throttle reasons; GPU utilization; peak VRAM; host memory pressure; context occupancy; draft acceptance; expert residency; run wall time.

CROWN encountered a major throughput outlier that could not be fully diagnosed because GPU clock and thermal telemetry were absent.

Correct this instrumentation deficiency.

Use interleaved or randomized matched comparisons where practical.

Keep anomalous runs in the record.

Apply prospectively defined disturbance rules rather than discarding inconvenient results.

Reuse valid evidence aggressively.

Establish a maximum of 12 GPU-hours for the initial accuracy-isolation and baseline-measurement tranche.

CPU-side builds, source analysis and modernization can proceed in parallel.

After this tranche, authorize further GPU work autonomously only for demonstrated integration blockers or candidates with a credible path to meaningful improvement.

Avoid turning this into another campaign of hundreds of loosely justified experiments.

## 10. Qualification and selection

Preserve all CROWN protocol v1, Gate v1, Gate v2 and compatibility verdicts.

Do not retroactively reinterpret failed experiments as passes.

Before evaluating a new release candidate, freeze its prospective qualification protocol.

Separate: compatibility qualification; accuracy qualification; performance qualification; long-context and capacity qualification.

Do not transfer results across different model packs, KV representations or materially different engines without establishing equivalence.

Reject new genuine critical tool failures.

Keep deterministic permission enforcement enabled.

Evaluate raw and permission-filtered behavior separately.

Fabricated execution claims remain behavioral failures even when no unauthorized command executes.

Select a default candidate based on actual validated engineering productivity among configurations satisfying the applicable mandatory qualification.

Where profiles serve genuinely different workloads, qualify them individually: fast default coding; higher-accuracy coding; high-capacity long context.

Do not require a single configuration to dominate every possible workload.

Do not route unqualified research profiles automatically.

## 11. Autonomous deployment

The owner authorizes routine engineering decisions and installation of a qualified winner.

Use existing NixOS and OmniRoute integration.

Preserve CROWN RC2 as the known-good rollback target.

Before switching: verify exact artifacts; complete applicable qualification; verify service configuration; verify memory admission; verify model identity; confirm rollback instructions.

After switching: verify endpoint health; verify streaming; verify structured responses; verify tool behavior; verify concurrent inference; verify cancellation; verify routing; run a representative engineering workload.

Roll back autonomously if the replacement cannot be operated correctly.

Do not leave an unusable endpoint.

Do not request owner decisions merely because the highest-scoring research candidate fails qualification.

Select the next qualified candidate or retain CROWN.

## 12. Deliverables

Create `docs/phoenix/` containing: DIRECTIVE.md; UPSTREAM_BASELINE.md; LOCAL_PATCH_INVENTORY.md; ACCURACY_FACTORIAL.md; QSA_PARTITION_ANALYSIS.md; EVALUATION_PROTOCOL.md; PERFORMANCE_PROFILE.md; FINAL_REPORT.md.

Maintain raw artifacts and manifests using existing repository conventions.

Keep the modern engine maintainable.

Commit completed work locally.

Do not destroy unrelated changes, VM images, persistent application data or experimental artifacts required for reproduction.

No broad housekeeping or destructive cleanup is authorized by this directive.

Do not push external changes without existing authorization.

## 13. Initial execution order

Start the following immediately and concurrently where resources permit:

**Gremlin work:** audit local patches; fetch and pin modern upstream; build pristine upstream; prepare the PHOENIX integration branch; prepare the minimal QSA partition fixture; prepare the controlled accuracy comparison; improve telemetry and grading instrumentation.

**RTX 5090 work through gpuq:** verify the incumbent reference; screen R0M-KV + K8V5; complete the matched accuracy factorial where justified; benchmark pristine modern upstream when ready; evaluate the minimal QSA partition fixture.

Then use the resulting evidence to determine the next implementation steps.

Do not wait for all research branches to finish before beginning integration.

## 14. Stop conditions

PHOENIX must converge.

Stop when a materially improved, qualified configuration has been installed and verified, or when the credible hypotheses have been evaluated and no replacement offers sufficient benefit.

Do not create additional research phases to avoid a negative result.

A failed hypothesis is a completed experiment.

A working engine with modest but meaningful improvement is preferable to an indefinitely unfinished research project.

The owner does not need to participate in routine decisions.

# Final instruction

CROWN demonstrated that the model has more intelligence available than the deployed configuration exposes.

PHOENIX must determine how to recover that intelligence economically.

Build on modern upstream. Isolate causal accuracy improvements. Correct numerical inconsistencies. Optimize measured bottlenecks. Qualify useful behavior.

**Intelligence first. Productivity second. Raw speed third.**

Proceed autonomously.
