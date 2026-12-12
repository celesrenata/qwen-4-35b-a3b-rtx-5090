# Operation CROWN — Amendment II (owner, recorded 2026-12-12): elastic convergence, qualification repair, upstream expansion

Incorporated into the existing plan (`docs/crown/DIRECTIVE.md`); do not restart the campaign. Quoted or closely paraphrased.

> **esnixi access: always `ssh root@192.168.133.3`.**

## 1. Completed architectural milestones (memory-track engine, not the final accuracy-qualified engine)
16x262,144 + 4x1,048,576 = 8,388,608 logical tokens, 20 sessions decoding at once, 1,452.92 aggregate DFlash2 tok/s, 988.90 native,
10,240/10,240 experts, no pool waits, overflow, crashes or session errors. Also: 28x256K + 1x1M native 1,276.43; 28x256K DFlash2 1,892.65;
36x256K native 1,697.94; 12x1M DFlash2 856.07. Let the remaining R12 mixed-context and R13 final regression jobs finish; consolidate;
no new generalized capacity campaign.

## 2. Prefix reuse
R9: 668,671 reused tokens, 69.1% avoided prefill, prefill 28.89 -> 12.28 s with elastic allocation, combined TTFT 33.58 -> 21.90 s, no
meaningful decode penalty established. Preserve long-context respelling, checkpoint reuse, shared immutable prefixes, correct copy-on-write.
Add a separate compact deterministic multi-turn productivity benchmark (Menagerie/Kiro workflows): repeated repository context,
sequential tool calls, parallel agent forks, parked and resumed sessions, context compaction, mixed long and short requests. Measure
validated tasks/GPU-hour, actual prompt tokens read, reused tokens, TTFT, wall time, GPU resources. Keep the 185-task corpus for
historical comparison; do not replace it or rewrite its results.

## 3. Complete FEAT-003 qualification
Coding passed: R0 316/340, candidate 319/340, paired +0.882 pp, one-sided lower bound −0.944 pp, margin −5 pp; two candidate tampering
attempts require examination. E3 remainder: 378 conversations, 186,324 positions, baseline KLD 0.075825, candidate INT8 0.064986, top-1
93.9788%, −14.29%; do not call it an unseen holdout (the full set was evaluated before). Isolation and rollback passed. The INT8 corpus
completed 185 requests in 456.7 s: extract the actual validated grades before any productivity conclusion. Candidate remains unqualified.

## 4. Repair E4
E4 failed with an invalid harness: 720 required, 707 paired; candidate 687/707, reference 695/707; two prompt-token mismatches. Find the
cause of the missing comparisons and tokenization discrepancies; repair and replay affected cases where scientifically valid, otherwise
rerun the affected arm under a corrected frozen protocol. Do not silently discard mismatched rows or loosen the criterion. The three
genuine critical tool failures remain unresolved qualification failures. Complete held-out evaluation and full-vocabulary scoring
validation.

## 5. Indexer
Selective FP32: FP32 498/510, E4M3 489/510, selective 491/510; 1,290 / 330 / 618 bytes per token. Not sufficient benefit over E4M3; do
not promote. Late-layer divergence may be inherited, not causal. Let CR-03 experiments finish. If a compressed indexer is still needed for
the winning memory envelope, prioritize controlled FP16 or INT8 scoring with aligned tokens and activations; choose by behavioral
fidelity and actual memory cost, not first-layer score error. FP32 stays the numerical control.

## 6. Higher-precision heterogeneous KV
K8V5 is promising (Q8_0 dense + INT8 KV KLD 0.072744; + K8V5 0.072795), which does not establish behavioral equivalence. Extend elastic
BASIN to higher-precision representations where practical; exact codes and scales across all memory-management operations; do not change
the working NVFP4 path unnecessarily; characterize capacity by measured bytes per token, alignment, metadata, indexer and host pressure.

## 7. Upstream (Basalt 0.7.3 and recent PRs)
Audit now for correctness applicability: #2284 DFlash2 proposal ownership; #2384 distribution-agreement KLD diagnostic correction
(establish whether either affects our implementation or qualification tools; do not invalidate independent numerical evidence without
demonstrating an affected dependency). Queue for RECLAMATION: #2385 wide-window HC8/HC_FP8; #2387 fused BF16 router/shared-expert gate;
#2331 interruptible long-context prefill; #2322 solo DFlash2 graph reuse; #2323 cost-aware speculative depth; #2380 committed reply reuse.
Review 0.7.3's resident/streamed tensor-core attention paths for BASIN and future KV formats. Investigate the pre-resolved PLE slice
(issue #2343) if profiling supports it. Resolve commit identities and dependencies; do not blindly rebase to 0.7.3; preserve the
validated local architecture. Upstream performance figures are hypotheses, not additive forecasts.

## 8. Converge
Finish outstanding architecture and qualification; stop expanding the matrix unless a specific question warrants it; after accuracy
convergence combine RECLAMATION candidates with the new optimizations. Objectives: ≥157/185; zero new genuine critical failures;
qualified numerical and behavioral accuracy; higher-fidelity heterogeneous KV; keep the elastic context architecture; 400+ native
single-stream tok/s; 2,000+ aggregate tok/s; 2,000+ validated tasks/GPU-hour; better real multi-turn agent productivity. No repeated
comprehensive sweeps per transient revision.
