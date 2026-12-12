# Operation CROWN — FOXFIRE: accuracy reclamation, elastic inference, cumulative performance (owner directive, recorded 2026-12-11)

> **Amendments in force:** `docs/crown/AMENDMENT_II.md` and `docs/crown/AMENDMENT_III.md` (FINALITY: scope freeze, finish tonight). Read both.

> **esnixi access: always `ssh root@192.168.133.3`.** The celes login cannot use gpuq or /var/lib/foxfire.

Recorded from the owner's message; requirements are the owner's (quoted or closely paraphrased, all tables kept). Operating rules:
`docs/OPERATING_POLICY.md`. Engineering context: `docs/aftershock/CONTEXT.md` ("Updates for LEVIATHAN agents"), `docs/leviathan/LEVIATHAN_REPORT.md`.

## 0. Directive
Primary objective: **accuracy reclamation**. Use historical evidence of where fidelity was sacrificed, where optimizations introduced
divergence, and where lower precision reduced performance. Do not repeat research without a concrete unresolved implementation question;
do not repeatedly benchmark intermediate candidates; not every build is a release candidate. Order: 1 recover model intelligence;
2 integrate relevant upstream; 3 establish a numerically qualified precision profile; 4 reclaim compatible historical optimizations;
5 complete elastic heterogeneous inference; 6 optimize the final configuration; 7 qualify and deploy the winner. Work that does not depend on
the final precision profile may proceed concurrently.

## 1. Environment and autonomy
esnixi: RTX 5090 SM120a ~31.84 GiB usable, Ryzen 9 3900X, 128 GiB DDR4, PCIe Gen4 x16 ~28.3 GB/s H2D, CUDA 13.5, NixOS; four Gremlin build
hosts; Basalt 0.7.2-derived FOXFIRE; Qwen4-35B-A3B. Personal homelab. gpuq for incompatible GPU work; parallel builds/analysis on the
Gremlins; keep implementing while GPU jobs run; auto-repair recoverable failures; no repeated owner authorization; no maintenance windows,
quiet periods, outage restrictions or Inkling restoration; no arbitrary VRAM floors; preserve immutable reference artifacts and known-good
engines; recoverable commits; decide from evidence without waiting for the owner; report unresolved failures accurately; targeted research
only for genuine unknowns; little plan-writing, more implement-and-test.

## 2. Scorecard (objectives, not permission to fabricate or sacrifice correctness; accuracy precedes peak performance and capacity)
| Metric | Historical / latest | CROWN objective |
|---|---:|---:|
| Inkling validated productivity | 421 tasks/GPU-h | reference |
| FOXFIRE validated productivity | 1,566 tasks/GPU-h | 2,000+ |
| Matched corpus accuracy | 147/185 | ≥157/185 |
| Higher-fidelity R0 accuracy | 157/185 | recover or exceed |
| Native single-session decode | ~320 tok/s | 400+ |
| Aggregate native decode | 1,699 tok/s | improve |
| Aggregate speculative decode | 1,889 tok/s | 2,000+ |
| Logical context capacity | 12 x 1,048,576 | preserve where feasible |
| Native 256K concurrency | 36 | preserve where feasible |
| DFlash2 256K concurrency | 28 | ≥32 if feasible |
| Mixed context lengths | untested | dynamic |
| Routed expert residency | 10,240/10,240 | preserve |
| Independent BF16 fidelity | KLD 0.084618 | demonstrably improve |
| Quality gates | FAIL | qualified PASS under declared protocol |
| New critical correctness failures | — | zero |
| Inference GPUs | 1 | 1 |
If higher fidelity needs a different capacity envelope, characterize the trade-off rather than rejecting it.

## 3. CR-00 Inherit LEVIATHAN, complete integration (absorbs LV-07)
Read before modifying the matching subsystem: docs/leviathan/{DIRECTIVE,LV00_UPSTREAM,LV01_BASIN,LV02_SPECULATIVE_THROUGHPUT,LV02A_AUDIT,
LV02C_RESULTS,LV03_DRAFTERS,LV04_CAKE_PLE,LV05_QUALITY}.md, docs/aftershock/AFTERSHOCK_REPORT.md, docs/overclock/OVERCLOCK_REPORT.md.
Engines: c072w-d8 9450ff8a…, arm F dcf154e8…, BASIN lv01 5d92c69f…, lv05-up 0130c123… (full identities in LEVIATHAN_REPORT.md §2).
Integrate arm F's applicable improvements, BASIN patches 0001–0011, #2148, #2149, applicable upstream below. Preserve BASIN: exact NVFP4
codes/scales; complete host KV; GPU full-history indexer; GPU recurrent state; device CLOCK; 4-cell blocks; GPU-initiated mapped gathers;
speculative row-union; correct rollback and ownership; resident bypass; expert-residency protection. Do not replace BASIN with DMA.
Targeted smoke, changed-component correctness, resident-vs-tiered equivalence; no full LV-07 performance matrix on a representation CROWN
is about to change.

## 4. CR-01 Historical numerical evidence base (reuse, do not recreate)
Refs: docs/phoenix/{R0MKV_QUALIFICATION,R0MKV_FIDELITY_GATE,R0MKV_GATE_V2,R0MKV_GATE_V2_RESULTS}.md, docs/aftershock/NUMERICAL_REFERENCE.md,
docs/ascend/{ASCEND05_HC_PRECISION,ASCEND02_DECODE_ATTRIBUTION}.md, docs/nightwatch/GATE_V3_AND_TOOL_PERMISSIONS.md, docs/PRECISION_POLICY.md,
docs/F6_NUMERICAL_CHARACTERIZATION.md, docs/leviathan/LV05_QUALITY.md.
Forward ablation vs R0:
| Modification | KLD | ΔNLL | Top-1 disagreement |
|---|---:|---:|---:|
| INT8 dense | 0.0220 | 0.0079 | 5.3% |
| FP8 HC | 0.0181 | 0.0051 | 4.9% |
| IQ4_NL PLE | 0.0170 | 0.0041 | 4.6% |
| INT8 head | 0.0017 | 0.0015 | 2.1% |
| All combined | 0.0269 | 0.0085 | 6.1% |
Strongly non-additive; never sum. Evidence volume: Gate v1 54,040 positions; Gate v2 48,055; original attribution 15,365; BF16 reference
417 conversations, 201,448 assistant positions; 162 HC matrices; 340 coding tasks; 181 tool tasks; 10,920 indexer layer-rows; 720
reasoning retrieval slots; 3.3M synthetic KV blocks. Build a lightweight evidence index (artifacts, experiment ids, representations,
outcomes, failures); no data duplication, no data platform. Historical failures for candidate discovery; independent deduplicated
held-out data for final qualification.

## 5. CR-02 Accuracy reclamation
### 5.1 Hyper-connections (high priority)
| Representation | Storage | Composed projection error |
|---|---:|---:|
| BF16 | 648 MiB | reference |
| FP8 | 325 MiB | 3.1% |
| NVFP4 optimized MSE | 182 MiB | 9.8% |
| NVFP4 F6 | 182 MiB | 10.3% |
| Ordinary NVFP4 | 182 MiB | 11.0% |
BF16 restore ≈ +323 MiB. Screen: historical R0 HC8 path; original BF16 weights; FP8 weights with higher-precision activations; BF16
weights with independently controlled activation precision; full BF16 HC; selective layers if justified. Distinguish weight vs
activation vs arithmetic precision; HC8 fused ≠ full BF16. Recover useful fusion, avoid needless quantization launches and residual
error. No 4-bit HC.
### 5.2 Dense projections (largest known divergence)
Paradox: R0 native ~365 tok/s vs R0+INT8 dense ~337; INT8 kernels faster locally, end-to-end slower, ~226 µs/token added (activation
conversion, GDN contention, expert overlap, HC). Reverse ablations from the current CROWN candidate: original R0 representations (Q6_K
where applicable), original BF16, GDN projections, QSA projections, shared-expert projections, sensitive residual tensors, mixed by family
or layer. INT8 is not necessarily smaller or faster. Hierarchical: whole families → promising families → layer groups → individual
tensors only where worthwhile. Use original source weights (upcasting quantized weights restores nothing). Reuse the layer-streaming
conversion and calibration design; no full BF16 residency.
### 5.3 PLE
Acquire/adapt upstream #2224: external precision-configurable PLE table via virtual tensor/file mapping (`--exp ple_file=/path/to/ple.safetensors`,
converter `--ple-q none`). Candidates: IQ4_NL ~10.73 GiB; historical R0 Q8_0; original or scaled FP8 if supported; BF16 ~38.15 GiB.
Strengthen source validation, shape, contiguous-shard, offset and identity checks. Compare returned rows against reference directly.
Prefer an external representation (no full pack rebuild per experiment). Account for competition with pinned host KV (LEVIATHAN 67.5 GiB
at 12M tokens), checkpoint caches, system memory. Check whether removing dequantization offsets bandwidth cost; defer full perf work.
### 5.4 Output head
Low accuracy priority (KLD 0.0017) but historical execution penalty: screen after the major culprits; original representations and
selective high-precision rows only with evidence; exact target vocabulary scoring and speculative verification semantics preserved.
### 5.5 Routed experts
Keep calibrated NVFP4 experts (bytes identical in R0 vs R0M-KV). Investigate only if BF16 comparisons attribute meaningful residual error
to them. Full expert residency in qualified configurations.
### 5.6 KV precision
Reuse historical writer/representation evidence. Where justified: existing NVFP4; compatible scale-selection policies; higher-precision K
or V independently; selective layers; mixed hot/cold; high-precision sensitive regions. Do not assume Inkling's F6 writer exists or
applies. Mixed precision needs explicit metadata and correct reader, snapshot, migration and rollback semantics. No new KV formats without
demonstrable accuracy benefit.

## 6. CR-03 Sparse indexer accuracy
Root cause known (unscaled E4M3 pooled keys change scores near the cutoff; FP32 708/720 vs FP8 693/720, McNemar p=0.0015; 17–24% of
selected blocks differ; rounding-only engine reproduces FP8 over 10,920 layer-rows). Do not re-attribute. Implement and screen: per-row
scaled E4M3; per-head/group scaled E4M3; scaled INT8 where practical; BF16/FP16 storage; selective FP32 layers; full FP32 reference.
Scaled E4M3: scales from original FP32 pooled keys; dequantize before scoring or mathematically equivalent scoring; handle zero groups and
extremes; deterministic ties. Reuse tools/leviathan/{lv05_ctxprobe,lv05_hypotheses,lv05_mkjobs,lv05_taskdiff}.py and the score/selection
trace tools. The reasoning-enabled retrieval experiment is the preferred discriminator. High-precision shortlist refinement only if simpler
representations fail within an acceptable memory budget; exact-selection claims need a correct fallback or defensible bounds. No 4-bit
indexer. Do not raise the selection budget to disguise error.

## 7. CR-04 Upstream acquisition manifest (jesdga95/basalt; verify identities, inspect later changes, check applicability)
| PR | Researched head | Purpose |
|---|---|---|
| #2177 | 84b5380cb1d99cba1ce3a96b8208da3906142f15 | Runtime draft vocabulary |
| #2194 | 601a78cd2f81785b5485975e98e05dd7a0070171 | Optimized 24K draft vocabulary |
| #2167 | cf6d1fa21c951958f74718f953d4f9242a5e47c5 | Long-context prefix reuse |
| #2173 | 0d1441595d33deab6a95d4fc99897f5a1cb20e9e | Shared host KV pool |
| #2224 | be525d9b8a3b82b987abafa4d07c059f1c782df9 | External BF16 PLE |
| #2219 | 2c37496d09459efc118aff877816e6d27c83ec22 | FIFO cancellation |
| #2179 | b613f886f396378b7d8ddb032655f76998116ad5 | Butterfly indexer |
| #2230 | 6ed0c1afc2e184b3e8e1f1ba58403688f3384826 | SM120 mid-chain timeout |
| #2232 | 71995133d91a2f2a571c1702c711e4aece8cfb85 | GDN/expert scheduling |
| #2246 | cec218a74b906be28aabb5c6afc6a9b5fc2dffb1 | LuckySpec CoPrune |
| #2253 | 87b1b2a70fd06b6bd92566a214fbe0ab2faaff3c | Worker synchronization |
| #2251 | d88765e05c07cc8f0198e2b6298f9b6de4ff0418 | Grammar CPU optimization |
| #2252 | f63e9fa361cd3b5b8ab033149a7876469880a8fe | Monitor buffering |
Constraints: #2167 includes #1519 (detect existing equivalents); #2173 was not mergeable — port the mechanism to BASIN, do not replace its
resolver; #2230 changes attn_chain_kernel.cuh and mid_chain.cu — verify applicability and synchronization; #2232's ~9.53% native on RTX
PRO 6000 is external evidence, not a guarantee; #2179 must preserve score and selection equivalence under the final indexer
representation; #2177/#2194 preserve full target verification; #2246 changes expert routing → separate accuracy-sensitive track.
Revisit #2156 if precision restoration makes its drafter-tap defect relevant. Keep #2123, #2148, #2149. Record each acquisition's source
identity, applicability, local changes, validation; rejected ones need no long report.

## 8. CR-05 Minimal decisive testing (supersedes exhaustive testing)
- Tier 0 (every meaningful change): build, load, changed-component tests, finite outputs, minimal end-to-end fixture; for allocator,
  scheduler, synchronization or speculative-state changes: ownership, rollback, cancellation, isolation immediately.
- Tier 1 (precision screening): historical high-confidence token flips, extreme ΔNLL positions, known critical tool regressions, ~16–32
  representative BF16 reference conversations, ~10–20 coding tasks where useful, targeted long-context retrieval only where the component
  can affect it. Fixed token sequences, existing tools, native inference for attribution, targeted speculative equivalence. Cheap perf and
  allocation telemetry from the same runs. No full throughput/concurrency/profiling per candidate; early rejection.
- Tier 2 (combined candidate): full 185-task corpus, broader BF16 comparison, known failure cases, interactions; reject unacceptable
  regressions. Individual restorations need not each be significant before combining.
- Tier 3 (finalists): full numerical qualification, independent held-out, full coding and tool evaluation, long-context retrieval
  qualification, serving correctness, full-vocabulary scoring where practical, frozen-gate requalification.
- Tier 4 (after precision selection): comprehensive performance, representative concurrency, scheduler tuning, capacity, sustained mixed
  workload stability, final integrated qualification. Established evidence stays valid unless a changed dependency invalidates it.

## 9. CR-06 Accuracy finish line
Objectives: ≥157/185 corpus; improved BF16 fidelity and top-1 agreement; FP32-level reasoning retrieval within a prospectively declared
tolerance; Gate v2 metrics improved or preserved; zero new genuine critical tool regressions; zero cross-session contamination; zero
incorrect speculative rollback; zero silent context corruption. References (keep estimators separate): Gate v2 mean shared-top-256 KLD
0.01128; independent-text ΔNLL +0.00105; top-1 disagreement 3.80%; independent BF16 KLD 0.084618, top-1 92.98%. Gate v1/v2 FAIL stay;
never edit frozen gate text. Use NIGHTWATCH's prospective Gate v3 evaluator corrections; freeze the new qualification protocol before
evaluating finalists. Four of Gate v2's five new critical failures were evaluator false positives; `toolcall-ask-011` remains a genuine
unauthorized-action failure. Correct model behavior where possible, keep deterministic authorization outside the model; report raw model
behavior separately from permission-filtered serving behavior. Repair full-vocabulary scoring where the Gate v2 probe failed. BF16 reference
does not cover million-token contexts; no extrapolation. Once a candidate meets objectives, freeze its precision manifest; no further
restoration just because memory is free.

## 10. CR-07 Elastic heterogeneous memory
| Configuration | Native aggregate | DFlash2 aggregate |
|---|---:|---:|
| 8x256K | 969 | 1,463 |
| 16x256K | 1,342 | 1,746 |
| 24x256K | 1,466 | 1,871 |
| 28x256K | — | 1,889 |
| 36x256K | 1,699 | refused |
| 20x512K | 1,043 | 1,314 |
| 12x1M | 664 | 875 |
(all with 10,240 experts). Limits: host KV per slot at full max context; mixed lengths untested; resident/tiered at startup; 32x256K
DFlash2 failed its boot gate (9,729 slots); preflight underestimated it.
Host backing: adapt #2173 and KvArena/VMM (include/basalt/core/vmm.hpp, src/core/vmm.cpp, src/models/qwen4exp/decode/kv_arena.cpp,
decode/session.cpp, serve/kv.cpp, serve/slots.cpp). Separate virtual reservation from physical backing: demand-committed host KV; shared
physical budgets; independent session context ceilings; incremental growth; safe reclamation; allocation-failure recovery; fragmentation
accounting; reservation for pending speculative writes; generation-aware ownership and reference tracking. Do not confuse CUDA VMM
granularity with 4-cell blocks. Verify host VMM on the actual driver; keep a correct fallback.
Logical context: arbitrary mixtures without separate instances; representative 16x262,144 + 4x1,048,576 = 8,388,608 tokens; other
combinations and dynamic growth within the measured envelope; 8,388,608 is not an architectural maximum; preserve LEVIATHAN's larger
capacities where compatible with the precision profile.
GPU residency: separate admitted conversations, active decoding conversations, logical capacity, committed tokens, physical host
allocation, GPU hot-cache residency, verification workspace. Adaptive residency where practical; keep measured hot-window results
(20,480 for high concurrency; 81,920 recovered throughput at 4x256K; minimum valid size depends on the widest verification union). A reduced
hot window never silently overflows or drops context. Live resident/tiered transitions if practical; startup bypass as correct fallback
until live migration is proven. Never evict required experts to satisfy optimistic KV estimates.
Memory accounting: start from tools/leviathan/data_gpu_model.json (fixed session state 66,200,000 B; FP8 indexer/context 330 B/token;
FP32 1,290 B/token; hot KV + metadata 5,811 B/cell; complete host KV 5,760 B/token; free VRAM before slots 10,702 MiB; DFlash2 fixed 437 MiB;
per-session 37 MiB) — not constants; refit for the selected precision profile and corrected high-concurrency behavior; include graph
captures, prefill scratch, transient workspaces, real driver allocations and pinned-memory pressure.

## 11. CR-08 Prefix reuse and shared history
Integrate #2167 and dependencies. Implement/adapt: prefix respelling (generated segmentation ≠ canonical tokenization); long-prefix
matching beyond 131,072; parked conversation reuse; checkpoint reuse; fork-aware matching; shared immutable prefix blocks; copy-on-write
divergence; reference-counted reclamation. Respect model identity, tokenizer, precision representation, position, recurrent-state
compatibility and session ownership; never share incompatible KV/state on textual match. Measure avoided prefill separately from decode.
The matched corpus has no prefix reuse: build a deterministic multi-turn workload (Menagerie/Kiro-style tool calls, forks, compaction,
repeated repository context) without private live prompts.

## 12. CR-09 Speculative alignment (after the precision profile)
Baseline ~3.45 committed tokens/window; taps at layers 19, 23, 27, 31, 35. Measure proposals, accepted prefix, committed per window,
verification time, rejection/rollback cost, unique experts, draft-head cost, native vs speculative productivity. Acquire runtime draft
vocabulary (#2177) and the optimized vocabulary (#2194); evaluate 8K/16K/24K/32K/48K from corpus token statistics and held-out data;
preserve special, structural, termination and context-derived tokens; never restrict the target verifier vocabulary. Drafter recalibration
only if the profile justifies it; no expensive training without evidence. 4–4.5 tokens/window is exploratory.

## 13. CR-10 RECLAMATION (after the precision profile is frozen)
Small optimizations can matter in combination. AFTERSHOCK: ~4% native single-session, ~2.3% native six-session, negligible/negative
DFlash2 corpus. Not additive. Recover existing implementations, do not rewrite.
- Bundle A GDN/dense: AS-03 PAD+HALF (INT8 contract: adapt or exclude under restored representations), restored dense, #2232, #2230, #2035
  wide-window reductions.
- Bundle B HC: restored path, fused ops, activation precision, removal of redundant conversions (previous activation fusion saved kernel
  time but lengthened the critical path; not unchanged without a new reason).
- Bundle C speculative: runtime/optimized draft vocabulary, DraftCost, adaptive depth, workload-sensitive verification geometry, exact
  single-copy head paths (DraftCost and adaptive depth were noise/negative before; reconsider only under changed draft cost/precision).
- Bundle D memory: BASIN, shared host KV, deferred graph capture, format-specific workspaces, demand-mapped drafter buffers, narrow native
  verifier, improved indexer, prefix reuse (AS-04 537 MiB at d8 and nwr ~430 MiB are not simultaneous savings without lifetime checks).
- Bundle E host: grammar (#2251), monitor buffering (#2252), worker sync (#2253), FIFO cancellation (#2219), RAM PLE where justified.
Method: recover switches/patches → enable a bundle → short matched probe → keep promising → isolate conflicts only when needed → combine →
qualify. No Cartesian search. Whole-engine critical path, not summed kernel time. A real repeatable 1% is acceptable.

## 14. CR-11 Closed (reopen only on materially changed evidence; state the changed premise first)
4-bit indexer; 4-bit HC; rejected FP4-activation expert kernels; generic replacements for the TMA-fed persistent expert kernels (already
73–90% of the memory floor; alternatives 16–53% slower or worse numerically); graph launch-ahead; existing GDN L2 prefetch variants; DMA for
BASIN misses; CAKE as drop-in QSA; FP8 selection-budget doubling; prompt/verifier scratch sharing with incompatible lifetimes; PLE async
prefetch on deployed DFlash2; DFly2 as drop-in; drafter training without evidence.

## 15. CR-12 LuckySpec (#2246), separate experimental track
Approximate expert pruning, not exact. Possible fewer unique expert reads (historical ~412 MB/committed token at 1 session, ~302 at 6).
Determine material benefit on fully resident SM120; offloaded results do not transfer. Not in the qualified default before separate
evaluation; adopt only if it meets accuracy requirements with meaningful end-to-end benefit. Never call it exact relative to the original
target if the verifier changes routing.

## 16. CR-13 Final runtime optimization
Not fixed equal-length slots. Conceptual config (not existing flags): context {allocation elastic, max_session_context 1048576,
total_token_budget auto, max_sessions auto}; kv {storage heterogeneous, host_pool demand_committed, gpu_residency adaptive,
preserve_full_history, shared_prefixes}; scheduler {active_concurrency, verification_width, speculative_depth, prefill_budget auto,
preserve_expert_residency}; precision {manifest crown-qualified.json}. Determine active decode concurrency, max admitted conversations,
per-session limits, verification width, native vs speculative policy, depth, hot-cache allocation, prefill admission, fairness, host pool,
PCIe traffic, graph capture, CPU memory-bandwidth contention. Adapt only where measured; no needless complexity. Workloads: single coding
agent; historical six-agent corpus; dense 256K; million-token; mixed 16x256K + 4x1M; dynamic growth; parked/reactivated agents; forked
repository histories; mixed prefill/decode; sustained memory pressure; cancellation under load. Targeted local sweeps. Report admitted vs
continuously executing conversations separately.

## 17. CR-14 Final qualification and deployment (after convergence)
Measure: validated tasks/GPU-h; corpus success; BF16 fidelity; native and aggregate decode; prefill; TTFT; inter-token latency; fairness;
acceptance; committed per window; logical and occupied context; simultaneous decoding sessions; expert residency; peak/sustained VRAM;
pinned host memory; available host memory; PCIe; sparse cache hit/miss; allocation failures; prefix reuse; long-context retrieval;
isolation; snapshot and rollback correctness. Compare: Inkling, R0, R0M-KV, OVERCLOCK, AFTERSHOCK, LEVIATHAN, CROWN. Completed requests ≠
validated tasks (LEVIATHAN's ~1,972 completed requests/GPU-h is not a validated record). No synthetic repetitive throughput as a productivity
claim. Keep resident and heterogeneous modes; expose distinct profiles where they are different quality/capacity/performance points.
Integrate with NixOS, compat proxy, OmniRoute; keep the rollback configuration; never deploy an unqualified candidate.

## 18. Deliverables
CROWN integrated engine; qualified tensor-level precision manifest; reverse-ablation evidence; elastic host KV and mixed contexts;
corrected memory model; upstream integration; reclaimed bundle results; selected runtime policies; final numerical qualification; final
performance and capacity; reproducible NixOS deployment; concise consolidated CROWN report (what changed, improved, failed, inherited, not
repeated; measured results; bottlenecks; reproduction commands; engine and pack identities; final configuration). No excess docs for
abandoned candidates.

## 19. Execution order
Accuracy track (baseline integration; HC, dense, PLE, indexer precision; reduced screening) and architecture track (elastic host backing,
independent ceilings, prefix reuse, adaptive residency) and upstream track run concurrently → convergence (select and qualify the precision
profile) → RECLAMATION → performance → qualification → deployment. Benchmark the winner, not every stepping stone.
