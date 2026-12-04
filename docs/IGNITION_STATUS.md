# IGNITION status: native artifact and execution closure
Continues from `c2c8067`. 318 tests pass, 1 is skipped (the real-data calibration guard, see item 9). No GPU was used, nothing was pushed, published or rented, `esnixi`, Inkling and OmniRoute were not touched (Inkling's tree and the RATFIRE reference were read only). Four words are kept apart throughout:
- **Implemented**: code exists and CPU tests pass.
- **Executed**: it was run, on real inputs, on this machine.
- **Measured**: a number was observed on real data or hardware. Nothing here is measured on a GPU.
- **Qualified**: accepted against criteria. Nothing is GPU-qualified or production-qualified; the strongest label is *real-weight CPU verified*.

## Directive items
| # | Item | Implemented | Executed | Measured (real data, CPU) | Qualified / limits |
|---|---|---|---|---|---|
| 1 | Dependency closure | `pins/{reference,radixark-repro,foxfire-candidate}.lock`, 4 manifests, `tools/quantize/lockfiles.py`, PINS.md rebuilt, `pins.py` hardened | all three locks verify; RadixArk shards verified by SHA-256 against the manifest (36.8 s) | Qwen4 `c06f0c1` vs `849378c`: 54 of 55 files identical by LFS SHA-256 or blob id, only README.md differs | **Closed.** Boundary: the Qwen4 hashes are the hub's, not recomputed (no local BF16 copy). `docs/REVISION_AUDIT_QWEN4.md` |
| 2 | Native artifact inspection | `tools/recon/inspect_pack.py`, report generator | pack hashed; reproduced byte-identically by 3 conversions; all 14 section hashes recomputed; 8 checks | 30,720 expert matrices bit-exact; 20,000 PLE rows recomputed identical; 250 hc8 matrices match; MTP complete | **Verified by reproduction.** Original command line unrecoverable. hc8 and PLE mapping resolved. Engine acceptance [U]. `docs/NATIVE_ARTIFACT_INSPECTION.md` |
| 3 | Export adapter | `export.py`: preflight, journal, atomic no-clobber link, recovery, provenance, verification, CLI tied to a lock profile | real subprocess on the real checkpoint: R0 pack built in 52.9 s, peak RSS 3.4 GB, SHA-256 equal to the existing pack; one run interrupted by SIGTERM cleaned up and was recovered | experts bit-exact (as above) | CPU path complete. 17 tests incl. the real converter on a tiny Qwen4 checkpoint and a deliberate corruption that the check catches |
| 4 | KV allocation model | `tools/quantize/kv_alloc.py` from the engine source | not compiled, not run | none (**no [M]**) | [D] only. Capacity is lower than the idealised estimate. `docs/KV_ALLOCATION_MODEL.md` |
| 5 | Four Over Six | writer policies F0 to F4, SSE arithmetic modes, signbit contract fix; `f6_investigation.py` | 3.3M blocks vs RATFIRE's NumPy, both rules | 0 scale and 0 value mismatches; the one byte mismatch (sign of zero) fixed | CPU-qualified. F5 (fused kernel) **designed**; CUDA experiments KVX-09 to 12 prepared. `docs/F6_NUMERICAL_CHARACTERIZATION.md` |
| 6 | Rotation | `rotation_study.py`, 27 tests | equivalence in float64 for all 7 justified variants; 3 variants judged not justified | error columns are synthetic [S] | Equivalence proven; real-data benefit **unknown**. `docs/ROTATION_STUDY.md` |
| 7 | Execution stubs | `executor.py` (CPU and GPU entry points), scoped single-use authorization in the ledger, `freeze` CLI | CPU path executed in tests; GPU path executed only against stubs with a test ledger | none | The GPU gate is tested, the GPU path is not run |
| 8 | FIRST LIGHT | prompt set, step wrapper, server probe, evaluator, 4 frozen specs | prompt set and specs generated | none | Proposal ready; **blocked on decisions D1 to D4**. `docs/FIRST_LIGHT_AUTHORIZATION_PROPOSAL.md` |
| 9 | ModelOpt, calibration, properties | `modelopt_adapter.py` (FP8, MXFP8 weights, R2 to R4 planner), `build_corpus.py`, 15 property tests | adapter planned R2 to R4 on the real tensor table; corpus built; guard run on it | R4 plans 194 tensors (150 GDN + 40 QSA MXFP8, head, embedding, 2 MTP), 0 experts | Adapter is **not ModelOpt**: transcription of vendored sources; no activation calibration. Corpus **incomplete** and the guard stays **blocked** |
| 10 | Operational boundaries | | | | respected |

## Findings that change earlier statements
1. **KV capacity was overstated.** The engine stores indexer keys as FP32 (128 B per position and layer), keeps the MTP layer's K/V persistent with its own unused indexer rows, builds rope tables (256 B per position) and per-session regions. With the production target (1,081,296 positions, 6 slots) and R0 weights, nvfp4 fits only at a 20 GiB weight budget with a 1.5 GiB reserve; payload-only arithmetic would also have allowed 21 and 22 GiB.
2. **144 B per head row is the engine's real nvfp4 row** (two 16-value groups in an 18-byte slot), and the engine's NVFP4 KV reader is byte-identical to RATFIRE's. KV-2 is not a vendor-style NVFP4: no tensor scale.
3. **The native engine already rotates K, V and Q by a 256-point Hadamard after RoPE.** There is no r0 mode, so "r0 vs r256" is an engine patch question, not a flag.
4. **The 4,000-block f6 "mismatch" was a test tolerance, not an observation.** The only real discrepancy was the sign bit of zero.
5. **Outside the experts, the R0 pack is not RadixArk's values.** Attention, GDN, shared experts, head and embedding are converter requantizations of BF16 (Q6_K or Q8_0); the drafter's experts are 2-bit Q2_0. Only the routed experts are preserved, bit for bit.
6. **The pack has no chat template**, and the two templates on hand do not reproduce the authoritative encoder's prompt.
7. **MTP cannot be disabled in `basalt generate`** for this pack; `--spec 0` exists only under `--serve`.
8. **Pristine Basalt `53aa09a6` cannot convert the RadixArk checkpoint.** Patch 0001 (upstream PR #1257) is required, and that PR's head moved twice since the pin.
9. RadixArk's README names ModelOpt commit `56e8d564` as `v0.48.0`. It is not the tag (`e2f328a1`): 463 commits ahead, 11 behind. The MXFP8 and FP8 tensor sources are identical at both.

## Defects found by the new property tests and fixed
- Two scoped authorizations recorded in the same second shared a timestamp, so using one consumed both. Each now has a unique id.
- `read_pinned_sha` matched by substring and could return an unrelated pin; it now matches exactly, reads only the active table and returns nothing for an ambiguous partial name.
- `append_pin` could add a second active row for an existing input (the cause of the PINS.md duplicates); it no longer does.
- `-0.0` KV codes differed from the GPU writer's bytes (above).

## Blocked and unverified
| Item | Why | Needed |
|---|---|---|
| Real calibration corpus | tool-call, agent and speculative-generation categories need data or model generations that do not exist locally; the RATFIRE split hashes are not present | datasets and a BF16 generation run (GPU) |
| Real-data guard (`test_real_calibration_set_has_no_held_out_samples`) | Skipped by default. Run by hand on the partial corpus it passes (0 overlap), but the corpus lacks 3 of 6 categories, so this is a **blocked qualification requirement, not a pass** | the full corpus |
| Engine load of R0, residency, hc8 kernel agreement, KV measurements, MTP behaviour | no GPU authorized | FL-01 to FL-04 |
| Original converter command | not logged | none; reproduced instead |
| Activation scales (input_scale) for R2 to R4 | need calibration activations | corpus + GPU |
| Granule size (2 MiB assumed), CUDA context, graph and scratch memory | not in source | FL-04 |

## Decisions requested
D1 to D4 in `docs/FIRST_LIGHT_AUTHORIZATION_PROPOSAL.md` (GPU host and who stops production, engine build location, run paths, chat template). Whether to patch the engine toward a lower-memory indexer cache (FP8 pooled keys) is raised in `docs/KV_ALLOCATION_MODEL.md`; it is not started.

## Next
FL-01 on a host the owner names. Everything CPU-side that does not wait on a GPU has been done; the next milestone is real Qwen4 inference.

## FIRST LIGHT readiness (after this status)
The FL-01 plan as frozen here would not have run (wrong subcommand, no expert profile, stdout compared as bytes). It is corrected, with the build, staging, maintenance and authorization procedure, in `docs/FIRST_LIGHT_READINESS.md` and `docs/FL01_OWNER_AUTHORIZATION_REQUEST.md`; identities in `docs/CHECKPOINT_IDENTITIES.md`; IDX and MTP plans in `docs/IDX_MTP_WORKSTREAMS.md`. Nothing is authorized or executed.
