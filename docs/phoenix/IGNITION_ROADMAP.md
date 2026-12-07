# IGNITION roadmap: separate items, none combined with the Stage 1 baseline

Tags: **[V]** verified in a cited file; **[M]** prior measurement; **[C]** calculated from cited numbers; **[H]** hypothesis; **[U]** unknown. Nothing here authorizes a GPU window.

## 1. Rule

The Stage 1 baseline is U7 (`a8c99e07`, `series.up07-r0d`, CUDA 13.3) on the unmodified R0 and R0D packs [V, `IGNITION_STAGE1_PLAN.md`]. Each item below is its own engine or pack identity with its own qualification. An item starts only after the baseline passes Stage 1, and no two items share a candidate build. A numerical or performance difference is attributed to exactly one change.

## 2. Items kept (each separate)

| item | what it changes | depends on | evidence now | qualification before use |
|---|---|---|---|---|
| HAWKEYE FP8 pooled indexer | indexer storage, 950 B/position row-scaled | Stage 1 memory observations (slope, fixed part) | engine change we would write; in no upstream commit read; accuracy gate unrun [V, `CONTEXT_MEMORY_MODEL.md` section 6] | forced-score and retrieval gates against the Stage 1 baseline |
| Four Over Six KV | KV representation | Stage 1 KV-vs-context result (GRIDLOCK U7 matrix) | not started [U] | its own numerical gate, then memory |
| TENSORFIRE native FP4 decode | decode kernels | Stage 1 dispatch families | analysis only [V, `TENSORFIRE_NINFER_ANALYSIS.md`] | bitwise or bounded agreement with the baseline decode |
| CUDA 13.5 | toolchain only | 13.5 host tests (117/117 [V], `results/phoenix/ignition/cuda135-cpu-tests.txt`) | build and CPU tests only; never run on a GPU [V] | isolated A/B after Stage 1: same source, same packs, one variable |
| Adaptive speculation | scheduling of `--spec` | Stage 1 MTP and DFlash2 smoke rates | not started [U] | token-identical output at T=0 versus fixed `--spec` |
| New-form model-pack evaluation | target-weight identity | none on the engine | `MODEL_PACK_COMPARISON.md`; a separate identity, not an R0 variant [V] | its own tokenizer, forced-score and task gates |
| NVFP4 DFlash2 qualification | drafter weight representation | Stage 1 `requested=stored` gate (S1-02) | `numerical-nvfp4.json` does not exist [V, WILDFIRE2 request]; the `stored` rule rejects other representations [V, `IGNITION_DFLASH2_GATE.md`] | a new representation gate value and a replay for that representation |
| Batching candidate (G1, PR #1445 recommended, owner decides) | KV batch kernels for NVFP4 | Stage 1 pass; GRIDLOCK U7 matrix result | compile-only build, 117/117 CPU tests, never run on a GPU [V, `IGNITION_GRIDLOCK_U7_PLAN.md`] | one independently attributable run against the baseline |

## 3. The six x 256K deficit and the smallest changes that could close it

Demand D = 1,572,864 positions. Gap to the 10,046 MiB free figure: 2,275.7 MiB with five extra sessions' fixed state, 2,755.7 MiB with batch windows and the granule bound (2.34 to 2.69 GiB across the two methods in `CONTEXT_MEMORY_MODEL.md` section 8) [C on M]. The free figure itself is [U] at the new baseline until Stage 1 measures it, so every rank below is provisional.

| rank | change | MiB at D | tag | why this position |
|---|---|---:|---|---|
| 1 | Measure first: free VRAM, fixed part, granule, batch windows (memory cells M-01 to M-11) | 0 | [V plan] | the gap is a model, not a measurement; the deficit may differ in either direction |
| 2 | FP8 pooled indexer | 1,425.0 | [C] | largest single lever; one storage change, one accuracy gate |
| 3 | Drafter K/V as a ring instead of resident | up to 1,056 | [H] | the ring-versus-resident question is open; `ring = -1` says resident at the pin |
| 4 | Extra sessions borrow the first state's RoPE tables | 320.0 | [U] | only if source shows `slot_state_bytes` omits them; whether they are allocated elsewhere is [U] |
| 5 | DFlash2 BF16 in place of the MTP head and draft K/V | 240.9 | [C] | already in R0D; not a new change; the baseline plan counts more terms than `dflash2_capacity.py` [U] |

Combinations [C]: ranks 2 + 3 give up to 2,481.0 MiB, which covers the 2,275.7 MiB gap but not the 2,755.7 MiB one. Ranks 2 + 3 + 4 give up to 2,801.0 MiB, which covers both. No single item closes either gap. Each rank is a separate qualification; the sums show what a later combined candidate would need, not a plan to ship them together. Reducing demand (about 200,000 to 219,000 tokens per agent at six agents, `CONTEXT_MEMORY_MODEL.md` section 6) needs no engine change and remains the fallback.

## 4. Open decisions (marked, not answered)

- Evaluate v0.7.1 only if a slot-restoration defect is shown to affect our candidate.
- Primary batching PR (#1445 recommended; #1554 alternative; #1494 only if NVFP4 prefill is wanted).
- Owner maintenance ceiling and the authorization signature (`OPEN` fields of `IGNITION_STAGE1_AUTHORIZATION_REQUEST.md`).

## B4: FLIGHTCHECK harness reference

The Stage 1 adapter references FLIGHTCHECK by exact source identity (main commit `5926c37be5819cb2a6ed99510f8f364300281430`, per-file blob ids and sha256). All 31 generated engine commands pass the host-independent checks (pinned engine flag grammar plus the serve-compatible part through the certified stub; generate-mode execution stays a GPU-only contract), so the package is FROZEN (an identity, not an authorization). See `docs/phoenix/IGNITION_B4_CONTRACTS.md` for the rerun results and the separate GPU-only and Linux host-only contract lists.
