# Implementation Plan: FOXFIRE Qwen4 Quantization Pipeline

## Overview

All tooling is Python 3, matching `tools/recon/*.py`, and is wired into the Nix flake checks. Every task here is CPU-only. GPU experiments (task 13) are preparation only: budgets, recovery mechanisms, acceptance criteria and CPU dry runs. No task runs a GPU_Experiment, and all GPU entry points refuse to start without an Authorized_Action in the Execution_Ledger. No task touches the Production_Service on esnixi, OmniRoute routes, or the sibling Inkling repository (read-only at most). Cloud rental and checkpoint publication are out of scope.

## Tasks

- [x] 1. Set up project structure and shared utilities
  - [x] 1.1 Create tool and recipe directories with package skeletons
    - Create `tools/checkpoint-inspect/`, `tools/quantize/`, `tools/quantization-eval/`, `recipes/foxfire/`, and matching `tests/` directories
    - Pin Python dependencies (including Hypothesis) in the Nix environment (`flake.nix`, `nix/checks.nix`) and add flake check entries following the `tools/recon` pattern
    - Import and reuse `tools/recon/` helpers instead of copying them
    - _Requirements: 8.2, 8.11, 16.4_

  - [x] 1.2 Implement `verify_pin()` and extend `pins/PINS.md`
    - Add `PinMismatchError` and `verify_pin(name, expected_sha)` that fails with a descriptive error on mismatch
    - Add a helper that appends new entries to `pins/PINS.md` (no second pin file)
    - _Requirements: 1.5, 1.6_

  - [ ]* 1.3 Write unit tests for `verify_pin()`
    - Cover match, mismatch (error names expected and actual SHA) and PINS.md append
    - _Requirements: 1.5, 1.6_

- [x] 2. Execution ledger and GPU authorization guard
  - [x] 2.1 Implement the ledger module and authorization guard
    - Create `docs/QUANTIZATION_EXECUTION_LEDGER.md` and `tools/quantize/ledger.py` with an append-only writer (command, inputs, revisions, outputs, duration, outcome)
    - Add `require_authorization(step)` that raises `AuthorizationRequiredError` unless an Authorized_Action for that step is recorded in the ledger, before any resource allocation
    - Add a guard that rejects writes to the sibling Inkling repository path
    - _Requirements: 14.1, 14.2, 14.3, 14.5, 14.6, 16.1_

  - [ ]* 2.2 Write unit tests for the ledger and guard
    - Append-only behavior, refusal without authorization, acceptance with a recorded authorization, Inkling-path write rejection
    - _Requirements: 14.5, 14.6, 16.1_

- [x] 3. Source_Registry
  - [x] 3.1 Implement `tools/checkpoint-inspect/source_registry.py`
    - Query the HF and GitHub APIs (including PRs 1242, 1257, 1258 on jesdga95/basalt) for every source listed in Requirement 1.4
    - Emit `SourceRecord` entries (`exists | missing | differs`, URL, revision SHA, discrepancy) to `recon/foxfire/source_registry.json`
    - Record per-source failures as data rows and continue with the remaining sources; append new pins to `pins/PINS.md`
    - Reuse session and retry conventions from `tools/recon/fetch_headers.py`
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5_

  - [ ]* 3.2 Write unit tests with mocked API responses
    - Cover `exists`, `missing` and `differs`, and verify a failing source does not abort the batch
    - _Requirements: 1.1, 1.3_

  - [x] 3.3 Generate `docs/QUANTIZATION_RESEARCH.md`
    - Render each verified source, its relevance and its claims labelled verified, computed or unverified from the registry JSON
    - _Requirements: 1.7, 16.2, 16.3_

- [x] 4. Checkpoint_Inspector
  - [x] 4.1 Implement `tools/checkpoint-inspect/inspect.py` and the `TensorRecord` model
    - Orchestrate `fetch_headers.py` and `inventory.py` using range requests only and cache under `recon/raw/`
    - Populate the Requirement 4 fields (source identity, quant format, block size, scale tensors, residency, Basalt support, tied tensors, padding overhead, sensitivity label, verification label)
    - Report Disk_Bytes and GPU_Resident_Bytes separately and estimate temporary allocations for load and conversion
    - Write and read JSON Lines; report the failing shard and URL after bounded retries
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 4.7, 4.8, 5.4_

  - [ ]* 4.2 Write property test for header-sum equality
    - **Property 1: Header-sum equals data-section-sum**
    - **Validates: Requirements 3.6**

  - [ ]* 4.3 Write property test for inventory round-trip
    - **Property 2: Tensor inventory round-trip**
    - **Validates: Requirements 3.7**

  - [x] 4.4 Implement `tools/checkpoint-inspect/anomalies.py`
    - Detectors for `silent_expansion`, `duplicate_packed_weight` and `re_encoding` with byte deltas
    - Encode the known findings (Q6_K requantization, larger Q8_0 PLE table, INT8 `hc8` copy) as regression fixtures
    - _Requirements: 5.1, 5.2, 5.3, 5.5_

  - [ ]* 4.5 Write property test for anomaly detectors
    - **Property 8: Anomaly detectors fire exactly on their trigger condition**
    - **Validates: Requirements 5.1, 5.2, 5.3**

  - [x] 4.6 Implement `tools/checkpoint-inspect/mtp_diff.py`
    - Compare `mtp.*` names, shapes and dtypes against the base; emit `MtpReport` with `complete | incomplete | modified`
    - _Requirements: 6.1, 6.3, 6.4_

  - [ ]* 4.7 Write unit tests for MTP diff
    - Fixtures with a removed tensor and a dtype-changed tensor
    - _Requirements: 6.1, 6.3_

  - [x] 4.8 Extend inventory rendering and generate the comparison document
    - Extend `gen_inventory_md.py` to render the new fields into `docs/TENSOR_INVENTORY.md` without creating a parallel document
    - Generate `docs/CHECKPOINT_COMPARISON.md` (revision, shards, Disk_Bytes, dtype composition, quant metadata, config diffs, ModelOpt v0.48.0 claim checks, RadixArk vs local-inference-lab tensor-group differences, MTP counts)
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 4.9, 6.2, 16.2_

- [x] 5. Checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [x] 6. Precision manifests and policies
  - [x] 6.1 Implement `tools/quantize/manifest.py`
    - `TensorGroupSpec` and `PrecisionManifest` with `parent` for cumulative policies, JSON round-trip and YAML loading
    - Validator: every source tensor assigned exactly once; reject unknown groups, unknown formats and overlaps with `ManifestValidationError` listing all defects
    - Enforce invariants: routers, gating, hyper-connections and indexer in BF16; GDN state FP32; PLE host-resident FP8; `kv_format` separate from weight fields
    - _Requirements: 9.2, 9.4, 9.5, 9.6, 9.7, 9.8, 9.10, 9.11_

  - [ ]* 6.2 Write property test for manifest round-trip
    - **Property 3: Precision manifest round-trip**
    - **Validates: Requirements 9.10**

  - [ ]* 6.3 Write property test for tensor assignment partition
    - **Property 4: Manifest tensor assignment is a partition**
    - **Validates: Requirements 9.4**

  - [ ]* 6.4 Write property test for malformed manifest rejection
    - **Property 5: Malformed manifests are rejected**
    - **Validates: Requirements 9.11**

  - [x] 6.5 Author policy manifests R0 to R7 in `recipes/foxfire/`
    - R0 is a pass-through that asserts byte-identical reproduction of RadixArk via checksum comparison against `recon/raw/hdr_radix.json`
    - R1 to R7 differ from R0 only in their named groups, or record their parent
    - _Requirements: 9.1, 9.2, 9.3_

  - [x] 6.6 Generate `docs/PRECISION_POLICY.md`
    - Document each policy, its rationale and its expected byte delta computed from the Tensor_Inventory
    - _Requirements: 9.9, 16.2, 16.3_

- [x] 7. Calibration
  - [x] 7.1 Implement `tools/quantize/calibration.py`
    - Deterministic sample selection and packing (reference 512 x 2048) from recipe parameters and seed
    - Record Calibration_Set identity (content hash, sample count, token count, seed)
    - Hash-check candidates against the RATFIRE_Split and Held_Out_Set; abort and list overlapping IDs on overlap
    - _Requirements: 8.5, 11.3, 11.4, 11.5, 11.6_

  - [ ]* 7.2 Write property test for deterministic selection
    - **Property 9: Deterministic calibration selection**
    - **Validates: Requirements 8.5**

  - [ ]* 7.3 Write property test for overlap detection
    - **Property 10: Calibration/held-out overlap is always caught**
    - **Validates: Requirements 11.5, 11.6, 11.7**

  - [x] 7.4 Write `docs/CALIBRATION_PLAN.md` and the leak-check test entry point
    - Define Calibration_Set categories and the Held_Out_Set; add a leak-check test that fails when any Held_Out_Set sample is in the Calibration_Set
    - _Requirements: 11.1, 11.2, 11.7_

- [x] 8. Quantizer compatibility evaluation
  - [x] 8.1 Add CPU-side module-discovery tests and generate `docs/QUANTIZER_COMPATIBILITY.md`
    - Small-layer or module-discovery tests for ModelOpt (pinned v0.48.0 and latest), GPTQModel and llm-compressor against Qwen4 MoE, GDN, QSA and hyper-connection naming
    - Label untested claims unverified; compare newer ModelOpt versions; record the pin or upgrade recommendation and the GPTQModel Schur-Replay compatibility
    - Keep ModelOpt pinned at v0.48.0 unless the document records evidence for an upgrade
    - _Requirements: 7.1, 7.2, 7.3, 7.4, 7.5, 7.6_

- [x] 9. Recipe runner and export
  - [x] 9.1 Implement `tools/quantize/recipe_runner.py`
    - Recipes: ModelOpt local-Hessian PTQ, AutoQuantize, NVFP4 W4A4, FP8/MXFP8 mixed, GPTQModel Schur-Replay (where compatible), RTN control
    - Layerwise execution with CPU/NVMe staging, resume from the last completed layer, `LayerCheckpointCorruptError` on hash mismatch
    - Raise `SourceSelectionError` when GGUF requantization is requested while the BF16 source exists
    - Copy RadixArk expert codes and scales byte-identically during the non-expert ablation
    - Call `require_authorization` on any GPU step
    - _Requirements: 8.1, 8.3, 8.4, 8.5, 8.6, 8.7, 14.5_

  - [ ]* 9.2 Write unit tests on a synthetic Qwen4-shaped model
    - Exercise each recipe on CPU, the interrupt-and-resume path, the GGUF refusal and the byte-identical expert copy
    - _Requirements: 8.4, 8.6, 8.7, 8.10_

  - [x] 9.3 Implement `tools/quantize/export.py`
    - Export safetensors and a Basalt pack; reload and compare each tensor name, shape and dtype to the manifest
    - Verify Basalt layout, FP4 encoding, scale hierarchy, activation quantization and dispatch using `tools/recon/pack_inventory.py`
    - Write the Export_Bundle (revisions, Calibration_Set identity, manifest, inventory, SHA-256 checksums, tokenizer/config, MTP report); mark GPU-dependent reports `pending`; mark the bundle `invalid` and withhold promotion on any integrity failure
    - _Requirements: 6.4, 8.8, 13.1, 13.2, 13.3, 13.4, 13.5, 13.6_

  - [ ]* 9.4 Write unit tests for export integrity
    - Round-trip reload, checksum-match check against files on disk, and injected checksum mismatch producing `invalid`
    - _Requirements: 13.3, 13.5, 13.7_

  - [x] 9.5 Write the layer-streaming design study
    - Document streaming single layers through the RTX 5090 with peak GPU and host memory estimates, as a section of `docs/PRECISION_POLICY.md` or a linked doc; no GPU execution
    - _Requirements: 8.9_

- [x] 10. Checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [x] 11. Sensitivity_Optimizer and pack matrix
  - [x] 11.1 Implement `tools/quantize/pack_select.py`
    - Reuse `tools/recon/vram_budget.py` formulas; generate Packs for 24/22/21/20 GiB across KV formats and reserves of 1.5/2.5/3.5 GiB
    - Mark `unachievable` with the named blocking constraint; flag Packs below 1,081,296 positions or not supporting six slots; reject non-NVFP4-class KV at 20/21/22 GiB for that target
    - Label each objective term measured or estimated
    - _Requirements: 10.1, 10.2, 10.3, 10.4, 10.5_

  - [ ]* 11.2 Write property test for budget arithmetic
    - **Property 11: Pack budget arithmetic is consistent with its inputs**
    - **Validates: Requirements 10.3**

  - [x] 11.3 Generate `docs/FOXFIRE_PACK_MATRIX.md`
    - List each Pack with policies, Disk_Bytes, GPU_Resident_Bytes, KV capacity, status and evidence labels; carry the `hc8` and PLE-mapping unknowns as caveats
    - Print `pending` instead of any speed column lacking an Execution_Ledger measurement
    - _Requirements: 10.6, 10.7, 16.2_

- [x] 12. Eval_Harness
  - [x] 12.1 Implement `tools/quantization-eval/metrics.py`
    - Layer output error, teacher-forced logit KLD, top-k agreement, routing and indexer selection change, MTP acceptance as pure functions
    - Take the deterministic vs recommended-sampling profile as an explicit parameter
    - _Requirements: 12.1, 12.2_

  - [ ]* 12.2 Write property and unit tests for metrics
    - **Property 6: Self-divergence is zero**
    - **Validates: Requirements 12.8**
    - Unit tests with known inputs and expected values for each metric (12.7)

  - [x] 12.3 Implement `qualify.py` and `seeds.py`
    - Parse seed count and thresholds from `docs/QUALIFICATION_PLAN.md`; mark `not promotable` below the required seeds; report validated tasks per GPU-hour with seed variance
    - Log any criteria change to the Execution_Ledger
    - _Requirements: 12.3, 12.4, 12.5, 12.6_

  - [ ]* 12.4 Write unit tests for qualification logic
    - Fewer than three seeds is not promotable; thresholds are read from the plan, not hardcoded
    - _Requirements: 12.3, 12.5, 12.6_

- [x] 13. GPU experiment preparation (no execution)
  - [x] 13.1 Define prepared GPU_Experiment specs with CPU dry run
    - Under `recipes/foxfire/experiments/`, define each candidate experiment with GPU memory, host memory, NVMe and wall-time budgets, a recovery mechanism and acceptance criteria
    - Implement a CPU-side dry run that resolves all inputs, verifies pins and validates every recipe step without allocating a GPU; every entry point calls `require_authorization`
    - _Requirements: 14.4, 14.5, 15.1, 15.4_

  - [x] 13.2 Rank experiments and record preconditions in the pack matrix
    - Rank by expected value and cost, name the highest-value first experiment with its rationale, and write the ranking and preconditions into `docs/FOXFIRE_PACK_MATRIX.md` via the generator
    - _Requirements: 15.2, 15.3_

  - [ ]* 13.3 Write tests for dry run and authorization refusal
    - The dry run passes on valid specs and fails on an unresolved input; execution is refused without an Authorized_Action
    - _Requirements: 14.5, 15.4_

- [x] 14. Document regeneration
  - [x] 14.1 Add a single regeneration script for all generated doc sections
    - Regenerate the generated sections of every document from inputs, with deterministic ordering and no timestamps in generated blocks
    - _Requirements: 16.2, 16.3, 16.5_

  - [ ]* 14.2 Write property test for generation idempotence
    - **Property 7: Documentation generation is idempotent**
    - **Validates: Requirements 16.5**

- [x] 15. Final checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- Tasks marked with `*` are optional and can be skipped for a faster MVP
- Each task references specific requirements for traceability
- Property tests use Hypothesis with at least 100 iterations and the tag `# Feature: foxfire-qwen4-quantization-pipeline, Property N: ...`
- Live HF/GitHub calls (tasks 3.1, 4.1) are network-only and are recorded in the ledger; they are not GPU experiments
- No task starts a GPU_Experiment, rents cloud infrastructure, publishes a checkpoint, or touches esnixi or OmniRoute

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1"] },
    { "id": 1, "tasks": ["1.2", "2.1"] },
    { "id": 2, "tasks": ["1.3", "2.2", "3.1", "4.1"] },
    { "id": 3, "tasks": ["3.2", "3.3", "4.2", "4.3", "4.4", "4.6"] },
    { "id": 4, "tasks": ["4.5", "4.7", "4.8"] },
    { "id": 5, "tasks": ["5"] },
    { "id": 6, "tasks": ["6.1", "7.1", "8.1", "9.5"] },
    { "id": 7, "tasks": ["6.2", "6.3", "6.4", "6.5", "7.2", "7.3", "7.4", "9.1"] },
    { "id": 8, "tasks": ["6.6", "9.2", "9.3"] },
    { "id": 9, "tasks": ["9.4"] },
    { "id": 10, "tasks": ["10"] },
    { "id": 11, "tasks": ["11.1", "12.1"] },
    { "id": 12, "tasks": ["11.2", "11.3", "12.2", "12.3"] },
    { "id": 13, "tasks": ["12.4", "13.1"] },
    { "id": 14, "tasks": ["13.2", "13.3"] },
    { "id": 15, "tasks": ["14.1"] },
    { "id": 16, "tasks": ["14.2"] },
    { "id": 17, "tasks": ["15"] }
  ]
}
```
