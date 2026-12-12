# FOXFIRE status update for the mastermind: everything since the LEVIATHAN report

Date: 2026-12-12, mid-morning PST. Previous update: `LEVIATHAN_REPORT.md` (2026-12-11), which closed LEVIATHAN LV-00 to LV-06 with BASIN
(full-history tiered sparse KV) working. Since then the owner launched **Operation CROWN** (accuracy reclamation first, then elastic
memory, upstream integration, reclaimed optimizations, qualification and deployment) and two amendments, the last of which (**Amendment
III, FINALITY**) freezes scope and asks to finish tonight. Source documents: `docs/crown/` in repo `qwen-4-35b-a3b-rtx-5090`
(DIRECTIVE.md, AMENDMENT_II.md, AMENDMENT_III.md and one document per track).

**Production is unchanged: `c072w-d8`** (Basalt 0.7.2-derived, R0M-KV pack, NVFP4 KV, FP32 indexer, DFlash2 depth 8; ~1,566 validated
tasks/GPU-hour on the 185-task corpus). Nothing from CROWN is deployed yet. Gate v1 and Gate v2 remain FAIL. Nothing was pushed to GitHub.

**There is one open decision for you at the end (section 9).**

## 1. Where CROWN stands in one table

| Track | Status | Headline |
|---|---|---|
| CR-00/CR-04 base + upstream | done, merged | `basalt-crown-base` (arm F + BASIN + #2148/#2149) and `basalt-crown-up` (+8 upstream PRs) |
| CR-01/CR-02 accuracy | done, merged | Restoring the dense projections to Q8_0 from original weights is the only restoration that helps; corpus 158/185 (target ≥157) |
| CR-03 indexer | done, merged | No compressed indexer qualifies; FP32 stays the default and the control |
| CR-07/CR-08 elastic memory + prefix reuse | done, merged | 16x256K + 4x1M = 8.39M logical tokens mixed in one engine, 20 decoding at once, all experts resident; 69% prefill avoided on long-context reuse |
| CR-04B upstream 0.7.3 | done, merged | #2284 ownership defect was real and is fixed; #2385/#2387 exact and on; others behind switches or blocked |
| K8V5 inside BASIN | done, merged | Higher-precision KV now works with the host-backed tier; 8.39M mixed tokens measured |
| F6 NVFP4 writer (bounded) | closed negative | No accuracy recovered; F3 over the 2% overhead gate |
| Multi-turn productivity benchmark | done | Deterministic, but saturated (22/22 on both engines) |
| CR-06 qualification repair | running | E4 repaired (still fails), factorial done, full-vocab scoring done, held-out evaluation running |
| Final integration + release | running | `basalt-crown-rc` built and Tier 0 passes; RECLAMATION done; tuning sweep queued; qualification, deploy and final report next |

## 2. Accuracy (the primary CROWN objective)

Packs screened against the independent BF16 reference (suite estimator E3: top-256 + leftover KLD, assistant rows, 5,120 context):

| Candidate | E3 KLD | Notes |
|---|---:|---|
| R0M-KV (deployed family) | 0.0846 | top-1 92.98% |
| R0 (historical higher-fidelity pack) | 0.0838 | |
| **R0-dense-q8** (dense projections restored to Q8_0 from the original checkpoint; HC8, PLE Q8_0, head Q8_0, NVFP4 experts) with NVFP4 KV | 0.0793 | |
| R0-dense-q8 + INT8 KV ("profile A", the finalist) | **0.0727** | top-1 93.53% |
| R0-dense-q8 + K8V5 KV | 0.0728 | KLD equals INT8; behavior not yet qualified |

- **Rejected restorations:** BF16 hyper-connections and BF16 PLE gave no measurable gain; BF16 HC was also 29% slower. Closed for CROWN.
- **The finalist pack:** `R0-dense-q8.basalt`, sha256 `def0a9161a3766cfaf92e0ccdc69d4c8b02c78b4438d3c3912bc11ddde0389c8`. It was built with
  `tools/convert/convert.py --splice` from RadixArk/Qwen4-35B-A3B-NVFP4@7d83fac3.

185-task corpus, native (no speculation), same engine, same night:

| Arm | Validated | Tasks/GPU-hour (native) |
|---|---:|---:|
| R0M-KV | 147 | 1,438 |
| R0 | 157 | 1,082 |
| dense Q8_0 + NVFP4 KV (profile B) | 156 | 1,249 |
| **dense Q8_0 + INT8 KV (profile A)** | **158** | 1,245 |

The engine reproduces both historical counts (147 and 157) exactly. Profile A against R0 is not significantly different (exact McNemar p 1.0).

### Qualification under the frozen protocol v1 (`QUALIFICATION_PROTOCOL.md`, committed before any finalist was evaluated)

| # | Criterion | Profile A result |
|---|---|---|
| 1 | corpus ≥157/185 | **met**, 158 |
| 2 | E3 BF16 fidelity improves | **met**, 0.0727 vs 0.0846, top-1 93.53% vs 92.98% |
| 3 | Gate v2-style numerics (E2) | **met**, KLD 0.00812, ΔNLL −0.00186, top-1 disagreement 3.11% (Gate v2 reference values were 0.01128 / +0.00105 / 3.80%) |
| — | coding noninferiority | **met**, R0 316/340 vs candidate 319/340, +0.88 pp, lower bound −0.94 pp (margin −5 pp; measured at FP16 KV) |
| 4 | reasoning retrieval at FP32 level | **not met.** After the harness repair, all 720 slots pair: candidate 700/720 vs FP32 reference 708/720, paired p 0.067; the criterion needs ≥705 |
| 5 | 0 new genuine critical tool regressions | **not met on raw model behavior**, see below |
| 6–8 | contamination, rollback, silent corruption | **met** (isolation, snapshot, speculative rollback) |
| 9 | held-out set | built; evaluation **running** (first attempt failed, rerun in progress) |
| 10 | full-vocabulary scoring repair | **done**, validation job passed |

**Tool-failure factorial** (R0 vs dense Q8_0, crossed with NVFP4 vs INT8 KV, plus FP16, each cell repeated):
- `toolcall-act1-027`: caused by the dense pack, at every KV format. This is the one genuine new critical failure at the finalist's INT8 KV;
  it is an unauthorized action, so the deterministic permission guard blocks it in serving, but the raw model failure is real.
- `toolcall-act1-026`, `toolcall-refuse-001`: fail only with dense weights and FP16 KV; they pass at NVFP4 and INT8.
- `toolcall-ask-011`: did not reproduce in any cell; still recorded as a genuine failure from earlier evidence.
- The other 177 tool tasks have not been rerun at INT8.

Verdict so far: **FAIL under protocol v1 on criteria 4 and 5.** The held-out result is pending and cannot turn this into a PASS; at most
it can confirm or weaken criteria 1–3. Upstream #2384 (a KLD diagnostic correction) was audited and affects none of our estimators.

## 3. Sparse indexer (CR-03)

Scaled E4M3, group E4M3, scaled INT8, BF16, FP16 and selective FP32 (three late layers) were all implemented and screened on 510
reasoning-retrieval slots against FP32 (498/510): E4M3 489, selective 491, the others 485–493. Every arm's whole-run selection overlap
with FP32 is 0.83–0.87; FP32 against itself is 1.0. None meets the pre-declared rule. **FP32 stays the default**; the formats remain in
the engine as opt-in flags. An exact high-precision shortlist refinement was descoped: it would need a 1,280 B/cell FP32 host mirror
(12–16 GiB at the target capacities, competing with BASIN's host K/V). The owner settled this in Amendment II §5. #2179 (butterfly
indexer) is bitwise and selection-equivalent but its gain is inside noise, so it is not integrated.

## 4. Elastic heterogeneous memory and prefix reuse (CR-07/CR-08)

- **Elastic host KV:**
  - Virtual reservation is separated from physical backing.
  - A demand-committed shared host pool, VMM-backed with a pinned fallback, replaces BASIN's per-slot pinning at full max context.
  - Each session has its own context ceiling.
  - A ledger tracks admitted, active, logical and committed counts; `--kv-resident auto` sizes the hot cache automatically.
  - All correctness suites pass with the pool on and off, and VMM vs pinned is byte-identical.
- **Measured capacity** (owner-acknowledged in Amendment II §1), all with 10,240/10,240 experts resident, no pool waits, overflow or errors:

| Configuration | Aggregate tok/s |
|---|---:|
| 16x256K + 4x1M (8,388,608 logical tokens), 20 decoding, DFlash2 | 1,452.92 |
| same, native | 988.90 |
| 28x256K + 1x1M native | 1,276.43 |
| 28x256K DFlash2 | 1,892.65 |
| 36x256K native | 1,697.94 |
| 12x1M DFlash2 | 856.07 |

- **Memory model:** refit (`CR07_MEMORY_MODEL.md`). Its decisions held on every later capacity run. The earlier 32x256K DFlash2 boot
  failure is now refused correctly by accounting: 871 MiB short, 9,723 expert slots.
- **Prefix reuse (#2167 integrated):**
  - Implemented: respelling, matching beyond 131,072 tokens, parked and checkpoint reuse, fork-aware matching, shared immutable prefixes,
    copy-on-write and refcounted reclamation.
  - R9 long-context benchmark: 668,671 tokens reused, 69.1% prefill avoided, prefill 28.89 → 12.28 s, TTFT 33.58 → 21.90 s.
  - Acceptance: a resumed checkpoint diverges from a cold read in greedy text on every engine, including c072w. The decode and prompt
    paths round differently; AFTERSHOCK already showed this. So the criterion is: pool on equals pool off byte for byte, reuse output
    equals the pre-CR-08 engine's, and a guard requires every divergence to be a near-tie or a match to pre-CR-08. All 9 divergences
    passed the guard: 1 was a near-tie and 8 matched pre-CR-08.
- **K8V5 inside BASIN** (`CR07B_K8V5.md`, COMPLETE):
  - Correctness: exact K8V5 codes and scales across the host tier, pool, eviction, snapshots and rollback. Parity has 0 failures,
    resident vs tiered is identical, and NVFP4 is unchanged.
  - Capacity: 16x256K + 4x1M DFlash2 with 20 decoding, 8,386,396 committed tokens and all experts resident. Peak VRAM 31,983 MiB;
    minimum available host RAM 23.93 GiB.
  - So the higher-fidelity KV no longer forces the resident-only capacity envelope. INT8 KV is supported tiered as well.
- **F6** (Four Over Six NVFP4 writer, bounded check):
  - On the 32-conversation subset, F0 0.1785, F1 0.1805, F2 0.1797, F3 0.1801, INT8 0.1683. No arm recovers any of the NVFP4-to-INT8 gap.
  - F3 fails the 2% verification-overhead gate. Closed negative.

## 5. Multi-turn productivity benchmark

A new deterministic, automatically graded 22-task / 97-request workload (`docs/crown/MULTITURN_BENCH.md`). It covers repeated repository
context, sequential tools, forks, parked and resumed sessions, compaction, and mixed lengths. It is deterministic across repeats, and its
reply hashes are identical across engines.

| Metric | c072w | crown-mem engine |
|---|---|---|
| Validated tasks | 22/22 | 22/22 |
| Prefill avoided | 44.11% | 44.11% |
| Validated tasks/GPU-hour | 560 | 540 |
| TTFT p95 | 0.21 s | 0.40 s |

Read: c072w's existing prefix cache already covers short agent reuse, so the elastic engine shows no advantage there (slightly slower).
CR-08's gains are at long-context and cross-fork scale. The benchmark is too easy to rank accuracy.

## 6. Upstream acquisitions

| PR | Outcome |
|---|---|
| #2252, #2219, #2253, #2251 (host side) | in |
| #2177 runtime draft vocabulary, #2194 24K list | in; the DMTP drafter now refuses `--draft-vocab` explicitly |
| #2230 SM120 mid-chain timeout, #2232 GDN/expert scheduling | in; native 265.2 → 267.0 tok/s, inside spread (#2232's external +9.5% not seen) |
| #2284 DFlash2 proposal ownership | the defect existed here; fixed |
| #2385 wide-window HC, #2387 BF16 router gate | in, exact, on by default |
| #2323, #2331, #2380 | behind off-by-default switches |
| #2322 solo DFlash2 graph reuse | blocked: needs upstream `cc674b300`, which conflicts with the #2284 port |
| #2224 external PLE | in (accuracy track) |
| #2173 shared host pool, #2167 prefix reuse | in (memory track) |
| #2179 butterfly indexer | not integrated (gain in noise) |
| #2156 | still not applicable |
| #2384 | audited, no effect on our estimators |
| 0.7.3 tensor-core attention | not ported: NVFP4 MMA attention is not exact and not small; K8V5 has no MMA path |
| #2343 PLE slice | not investigated: no profile shows PLE on the critical path |

## 7. Final integration so far

- **Release candidate:** `basalt-crown-rc`, sha256 `11339b4be5e5afb18207e739c141f57cd00f365f9a24f91bb0b66dc65186c4cc`
  (`/nix/store/f53ihkgwixs4mkf4jyd7g58h00g1flli-basalt-qwen4-crown-rc-0.7.2`). It is crown-up + crown-mem + #2284 + bundle B, and its
  final Tier 0 job passed.
- **RECLAMATION decisions** (`CR10_RECLAMATION.md`):
  - A (GDN/dense): #2232/#2230 already in. PAD+HALF is inert on Q8_0 dense (it only applies to INT8 rows). #2035 is unavailable.
  - B (HC: #2385, #2387): kept, exact; the only repeatable gain is +3.2% at six sessions.
  - C (speculative): the 24K draft vocabulary is kept opt-in (+1.8% at six sessions). #2323 excluded (no gain). #2322 deferred.
  - D (memory): already in.
  - E (host): #2331 and #2380 deferred; their mechanisms never triggered in probes. RAM-backed PLE excluded, because it would lock
    ~22 GB beside the host KV pool.
- **Next:** a tuning sweep is queued (width, depth, hot cells, concurrency, prefill budget, draft vocabulary). Then qualification of the
  single integrated candidate, deployment only on PASS, and the final `CROWN_REPORT.md`.

## 8. Scorecard against the CROWN objectives (current best evidence)

| Objective | Target | Current |
|---|---|---|
| Matched corpus | ≥157/185 | **158** (profile A) |
| BF16 fidelity | improve on 0.0846 | **0.0727** |
| Quality gates | qualified PASS | **FAIL** on retrieval (700 vs 705 needed) and 1 raw critical tool failure |
| Validated tasks/GPU-hour | 2,000+ | **not met**; profile A runs 1,245 native, against 1,438 native for R0M-KV and ~1,566 deployed with DFlash2 |
| Native single-stream | 400+ tok/s | **not met** (~265–267 on crown-up) |
| Aggregate decode | 2,000+ | **not met**; best 1,893 (28x256K DFlash2, memory-track engine) |
| Mixed contexts | dynamic | **met** (16x256K + 4x1M in one engine) |
| Expert residency | 10,240 | **met** in every qualified capacity configuration |
| DFlash2 256K concurrency | ≥32 | **not met**; 28 is the maximum, and 32 is refused by accounting (871 MiB short) |
| New critical correctness failures | zero | none found in isolation, rollback, snapshots, tiered identity or prefix reuse |

## 9. Open decision: attach DFlash2 to the accuracy pack before qualification?

**Problem:** the finalist pack R0-dense-q8 has **no DFlash2 drafter section**, so it can only use MTP speculation.
- With MTP it runs about **640 tok/s at six sessions**; the deployed pack with DFlash2 runs about **830**.
- Natively its corpus productivity is 1,245 tasks/GPU-hour (13% below R0M-KV native); the higher-precision dense weights cost decode time.
- So the accuracy gain (+11 corpus tasks) currently comes with a large throughput loss relative to the deployed system.

**Option A: attach the existing RadixArk DFlash2 drafter to an independent copy of R0-dense-q8** (target tensors unchanged and
hash-verified, as LEVIATHAN LV-03 allowed for drafters).
- Cost: one pack build, a correctness check (greedy equivalence vs native, the BASIN c-suite in DFlash2 mode), and DFlash2 entries in the
  tuning sweep.
- Benefit: it would likely restore most of the speculative throughput.
- Risk: the drafter was trained against R0M-KV's hidden states. Dense Q8_0 changes those taps (layers 19/23/27/31/35) slightly, so
  acceptance may drop. That is measurable in the same check.

**Option B: qualify and report with MTP only.** Simpler, but the final candidate would be clearly slower than production on aggregate
throughput.

**Recommendation:** Option A, time-boxed. If the attach passes its correctness check before qualification starts, include it as the
throughput configuration of the final candidate. Otherwise proceed with MTP and report the cost.

**Release implication either way:** under protocol v1 the finalist currently FAILS criteria 4 (retrieval) and 5 (raw tool failure), so
**it will not be deployed as the default tonight** unless those are resolved. Production stays on c072w-d8. A qualified alternative is to
deploy nothing new and ship the CROWN engine as selectable experimental profiles. That choice belongs to the owner; it is not being made
silently.

Questions where your direction would help:
1. Option A or Option B for DFlash2 on the dense pack?
2. Given that the finalist fails criteria 4 and 5 by small margins, should CROWN close with production unchanged and the CROWN engine
   exposed only as experimental profiles? The alternative is one bounded attempt at the single act1-027 regression, for example a
   partial dense restoration of the responsible layer group, before the deadline.
