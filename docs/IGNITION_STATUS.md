# IGNITION status

Implementation states: designed, stub, implemented, CPU-qualified, GPU-qualified, real-weight-qualified, production-qualified.
"Measured" means observed on real data or hardware. Nothing is GPU-qualified or production-qualified.

| Item | State | Evidence |
|---|---|---|
| Repo hygiene (pyc untracked, ignore rules, pytest.ini scoping tests/, Hypothesis installed, baseline commit fde7dc5) | done | git log |
| Skipped test | explained | env-gated real-data guard; no calibration corpus exists yet (docs/THIRD_PARTY.md) |
| Property tests | partly | only one Hypothesis test existed in Phase I and it was silently disabled; new modules have property tests. Manifest, authorization, ledger, pinning, resume, export property tests are **not yet written** |
| NVFP4 CPU reference (`nvfp4_ref.py`) | **CPU-qualified** | `ml_dtypes` + ModelOpt-transcription known answers; Hypothesis properties |
| NVFP4 on real tensors | **real-weight-qualified for 36 expert tensors** | docs/REAL_TENSOR_QUALIFICATION.md |
| KV profiles KV-0, KV-1, KV-3 (CPU writers) | implemented, cross-checked vs RATFIRE reference | docs/KV_PROFILES.md |
| KV-2 native NVFP4 | designed | engine layout not derived |
| KV-4 hybrid | designed | validation only |
| Dependency profiles (reference / radixark-repro / foxfire-candidate locks) | **not started** | ModelOpt facts found: v0.48.0 = `e2f328a19de789e73b91aca2908042388cf6d496`; `56e8d564db99ef02b7a8caf672c13e026a59ee4b` exists (2026-12-03) and diverges from the tag (463 ahead, 11 behind); main at inspection was `8667e5dff0629dc0e7546e4ef73d416c2ffe4d46` |
| PINS.md cleanup | not started | duplicate active pins for Qwen4 (`c06f0c1`/`849378c`) and Basalt remain |
| Basalt converter adapter | **stub** (export.py still writes a pending marker) | A 44.4 GB pack from the RadixArk checkpoint already exists at `work/packs/`; it has not been inspected or checksummed in this phase |
| ModelOpt adapter, GPTQModel, llm-compressor | stub (MissingDependencyError) | not started |
| Experiment executor | stub (GpuExecutionUnavailableError) | not started |
| Calibration corpus | not started | |
| Memory model / 60-pack matrix recalculation | not started | KV capacity under R4 added in docs/KV_PROFILES.md [T] |
| Revision comparison c06f0c1 vs 849378c | partial | index and shard-11 header equal; expert-0 bytes equal |
| SM120 KV experiments KVX-01..08 | proposed, unauthorized | docs/SM120_EXPERIMENT_PROPOSAL.md |

## Findings so far
1. RadixArk experts are calibrated, not RTN: 8.6% vs 9.5% relative L2; RTN would regress them.
2. RadixArk's producer computes `weight_scale_2` with a one-ulp different formula than ModelOpt v0.48.0 source.
3. Basalt's NVFP4 quantizer and ModelOpt differ on exact E2M1 ties.
4. f6 is a writer-side scale rule with the legacy wire format, so KV-2 and KV-3 cost the same memory.
5. At R4 weights only NVFP4-class KV reaches 1,081,296 positions; BF16 oracle fits up to about 366K to 434K positions, FP8 up to about 721K to 854K.
6. Qwen4 head_dim 256, 2 KV heads and partial RoPE mean RATFIRE's 80 B row and r128 rotation do not carry over.

## Next (CPU-side, no authorization needed)
Pin lock files and PINS.md; inspect and checksum the existing Basalt pack with the pinned converter's `verify_pack.py`;
replace the export stub with a converter subprocess adapter; ModelOpt adapter under authorization; calibration corpus;
experiment executor; memory-model recalculation; write the skipped property-test families.
