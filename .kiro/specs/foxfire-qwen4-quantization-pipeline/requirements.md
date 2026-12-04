# Requirements Document

## Introduction

Operation FOXFIRE builds a reproducible pipeline that produces a custom, calibrated, independently qualified Qwen4-35B-A3B checkpoint for a single RTX 5090 (SM120). The target is to maximize validated coding and agentic tasks per GPU-hour while preserving long-context accuracy and providing at least the shared KV capacity of the Inkling production service (1,081,296 token positions, six concurrent agents).

This spec covers Phase Q0 (exact tensor forensics) in full, plus the non-disruptive preparation for Phases Q1 to Q5 (tooling, manifests, calibration plan, export integrity) and the selection of the highest-value first GPU experiment. GPU-dependent experiments are prepared with budgets, recovery mechanisms and acceptance criteria, but are not executed.

Existing assets in this repository are reused, not duplicated: `pins/PINS.md`, `pins/basalt.lock`, `docs/TENSOR_INVENTORY.md`, `docs/VRAM_BUDGET.md`, `docs/QUALIFICATION_PLAN.md`, `docs/OPTIMIZATION_BACKLOG.md`, `docs/UPSTREAM_STATUS.md`, `tools/recon/` (header fetch, inventory, pack inventory, VRAM budget), `recon/raw/`, `recon/foxfire/hf_search.json`, and `tools/deploy/`. New tooling extends these.

Several named repositories and checkpoints may not exist or may differ from their descriptions. Existence and identity of every external source are therefore verified, not assumed.

## Glossary

- **FOXFIRE_Pipeline**: The set of tools, recipes and documents delivered by this spec.
- **Source_Registry**: The machine-readable record of every external repository and checkpoint, with verified existence, identity and immutable revision.
- **Checkpoint_Inspector**: The tool under `tools/checkpoint-inspect/` that reads configs, indexes and safetensors headers without downloading weight bytes.
- **Tensor_Inventory**: The per-tensor table produced by the Checkpoint_Inspector, extending `docs/TENSOR_INVENTORY.md`.
- **Quantizer_Toolkit**: The tooling under `tools/quantize/` that executes quantization recipes.
- **Recipe**: A pinned, versioned quantization definition under `recipes/foxfire/`.
- **Precision_Manifest**: A file that maps every tensor or tensor group to a quantization format, block size, scale layout and residency.
- **Policy_R0..R7**: The candidate precision policies R0 (unchanged RadixArk reference), R1 (text-only packing), R2 (FP8 MTP experts), R3 (FP8 output head and token embeddings), R4 (MXFP8 GDN and QSA projections), R5 (selectively quantized NVFP4 projections and shared experts), R6 (independently calibrated NVFP4 expert weights), R7 (potential QAD).
- **Sensitivity_Optimizer**: The tool that selects per-tensor precision under a hardware-aware objective.
- **Pack**: A candidate checkpoint with a Precision_Manifest and a GPU-resident weight budget (24, 22, 21 or 20 GiB).
- **GPU_Resident_Bytes**: Bytes of weights that must be in GPU memory during decode, excluding host-resident tensors and disk-only tensors.
- **Disk_Bytes**: Bytes stored in checkpoint files.
- **Eval_Harness**: The tooling under `tools/quantization-eval/`.
- **Calibration_Set**: The dataset used for quantizer calibration.
- **Held_Out_Set**: The evaluation dataset never used for calibration or tuning.
- **RATFIRE_Split**: The held-out RATFIRE qualification split used for final qualification.
- **Execution_Ledger**: `docs/QUANTIZATION_EXECUTION_LEDGER.md`, the append-only record of every run.
- **Export_Bundle**: A generated checkpoint plus its integrity artifacts (revisions, manifests, checksums, reports).
- **Basalt**: The inference engine from `jesdga95/basalt` pinned in `pins/basalt.lock`.
- **ModelOpt**: NVIDIA Model-Optimizer.
- **Production_Service**: The Inkling service on host esnixi.
- **GPU_Experiment**: Any run that requires the RTX 5090 GPU.
- **Authorized_Action**: An action the user has explicitly approved in writing in the current session or in the Execution_Ledger.
- **QAD**: Quantization-aware distillation.
- **MTP**: Multi-token prediction draft tensors.
- **PLE**: Per-layer embedding n-gram tables.
- **GDN**: Gated DeltaNet linear-attention layers.
- **QSA**: Sparse attention layers with an indexer.

## Requirements

### Requirement 1: Source verification and pinning

**User Story:** As a quantization engineer, I want every external source verified and pinned, so that the pipeline rests on real, immutable inputs.

#### Acceptance Criteria

1. THE Source_Registry SHALL record, for each named repository and checkpoint, the verification status (exists, missing, or differs from description), the canonical URL, and the immutable revision (commit SHA).
2. WHEN a named source is inspected, THE Checkpoint_Inspector SHALL query the Hugging Face API or GitHub API for the source, including revisions not indexed by search engines.
3. IF a named source does not exist or its content differs from the user's description, THEN THE Source_Registry SHALL record the discrepancy and THE FOXFIRE_Pipeline SHALL continue with the remaining sources.
4. THE Source_Registry SHALL cover NVIDIA/Model-Optimizer, ModelCloud/GPTQModel, vllm-project/llm-compressor, jesdga95/basalt with PRs 1242, 1257 and 1258, li-yifei/gguf-to-nvfp4, IteraCompute/qwen4-27b-nvfp4, Qwen/Qwen4-35B-A3B, Qwen/Qwen4-35B-A3B-FP8, RadixArk/Qwen4-35B-A3B-NVFP4, local-inference-lab/Qwen4-35B-A3B-NVFP4, nvidia/Qwen3.8-Flash-Next-NVFP4, nvidia/Qwen3.8-Flash-Next-NVFP4-QAD, and NVIDIA's Qwen3.6-35B-A3B W4A4 QAD experiments.
5. THE FOXFIRE_Pipeline SHALL extend `pins/PINS.md` with new entries instead of creating a second pin file.
6. WHEN a pinned input is used by a tool, THE tool SHALL verify the revision before use and fail with a descriptive error on mismatch.
7. THE FOXFIRE_Pipeline SHALL produce `docs/QUANTIZATION_RESEARCH.md` summarizing each verified source, its relevance, and its verified claims marked as verified, computed, or unverified.

### Requirement 2: Checkpoint comparison

**User Story:** As a quantization engineer, I want a verified comparison of all candidate Qwen4 checkpoints, so that I can choose baselines and detect differences.

#### Acceptance Criteria

1. THE FOXFIRE_Pipeline SHALL produce `docs/CHECKPOINT_COMPARISON.md` comparing the four mandatory candidates and any additional Qwen4 checkpoints discovered through the Hugging Face API.
2. THE comparison SHALL report, for each checkpoint, the revision, shard count, Disk_Bytes, dtype composition, quantization format, quantization toolchain metadata and config differences from the base checkpoint.
3. WHEN checkpoint metadata claims a toolchain version or commit, THE comparison SHALL record the claim and whether the claim could be verified.
4. THE comparison SHALL record whether RadixArk metadata matches ModelOpt v0.48.0, commit 56e8d564db99ef02b7a8caf672c13e026a59ee4b, local-Hessian calibration, layerwise QDQ propagation, and 512 packed samples of 2048 tokens, labelling each item verified or unverified.
5. THE comparison SHALL list tensor-level differences between RadixArk and local-inference-lab by tensor group.

### Requirement 3: Header-only tensor forensics

**User Story:** As a quantization engineer, I want per-tensor forensics from headers alone, so that I can plan before downloading large weights.

#### Acceptance Criteria

1. THE Checkpoint_Inspector SHALL read checkpoint indexes, configs, quantization metadata and safetensors headers using HTTP range requests.
2. WHILE inspecting a remote checkpoint, THE Checkpoint_Inspector SHALL download no tensor data bytes.
3. THE Checkpoint_Inspector SHALL reuse `tools/recon/fetch_headers.py` and `tools/recon/inventory.py` and SHALL cache fetched headers under `recon/raw/`.
4. WHEN a header fetch fails, THE Checkpoint_Inspector SHALL retry with bounded backoff and then report the failing shard and URL.
5. THE Checkpoint_Inspector SHALL emit the Tensor_Inventory in a machine-readable format and a Markdown rendering.
6. FOR ALL checkpoints, THE sum of per-tensor storage bytes SHALL equal the sum of safetensors data-section sizes reported by the shard headers.
7. FOR ALL checkpoints, writing the Tensor_Inventory to the machine-readable format and reading it back SHALL produce an equal inventory (round-trip property).

### Requirement 4: Tensor inventory fields

**User Story:** As a quantization engineer, I want a rich per-tensor record, so that precision and residency decisions are grounded in facts.

#### Acceptance Criteria

1. THE Tensor_Inventory SHALL record, for each tensor, the name, shape, dtype and storage bytes.
2. THE Tensor_Inventory SHALL record, for each tensor, the original source tensor identity in the base checkpoint.
3. THE Tensor_Inventory SHALL record, for each quantized tensor, the quantization format, block size, weight scale tensor, weight scale_2 tensor and activation scale tensor.
4. THE Tensor_Inventory SHALL record, for each tensor, GPU residency (GPU-resident, host-resident, or unused at runtime), the runtime execution format, and the engine support status in Basalt.
5. THE Tensor_Inventory SHALL record tied or shared tensor relationships and the required padding and repacking overhead.
6. THE Tensor_Inventory SHALL record a sensitivity classification for each tensor group, labelled measured or assumed.
7. THE Tensor_Inventory SHALL report Disk_Bytes and GPU_Resident_Bytes as separate totals for each checkpoint.
8. THE Tensor_Inventory SHALL carry the verification label (verified, computed, measured, unverified) on each derived field.
9. THE FOXFIRE_Pipeline SHALL extend `docs/TENSOR_INVENTORY.md` instead of creating a parallel inventory document.

### Requirement 5: Anomaly detection

**User Story:** As a quantization engineer, I want hidden size and memory anomalies flagged, so that claimed savings are real.

#### Acceptance Criteria

1. WHEN a tensor's dtype in a candidate checkpoint is wider than in the source checkpoint without a documented reason, THE Checkpoint_Inspector SHALL flag the tensor as silent expansion.
2. WHEN two tensors in a checkpoint or runtime pack hold the same logical weight in more than one encoding, THE Checkpoint_Inspector SHALL flag a duplicate packed weight and report the extra bytes.
3. WHEN a conversion step re-encodes a tensor in a different format from the checkpoint, THE Checkpoint_Inspector SHALL flag the re-encoding and report the byte delta.
4. THE Checkpoint_Inspector SHALL report estimated temporary allocation requirements for loading and for conversion of each checkpoint.
5. THE Tensor_Inventory SHALL include the known findings already measured in `docs/TENSOR_INVENTORY.md` (Q6_K requantization of dense tensors, larger Q8_0 PLE table, INT8 `hc8` copy of hyper-connections) as flagged anomalies.

### Requirement 6: MTP preservation

**User Story:** As a quantization engineer, I want to know whether local-inference-lab retains all MTP tensors, so that speculative decoding is not silently degraded.

#### Acceptance Criteria

1. THE Checkpoint_Inspector SHALL compare the set of `mtp.` tensor names, shapes and dtypes of each candidate checkpoint against the base checkpoint.
2. THE FOXFIRE_Pipeline SHALL state in `docs/CHECKPOINT_COMPARISON.md` whether local-inference-lab retains all MTP tensors, with the tensor counts compared.
3. IF any MTP tensor is missing or changed in dtype, THEN THE Checkpoint_Inspector SHALL list the tensor and mark the checkpoint as an MTP-incomplete or MTP-modified candidate.
4. THE Export_Bundle SHALL include an MTP preservation report for every generated checkpoint.

### Requirement 7: Quantizer toolchain evaluation

**User Story:** As a quantization engineer, I want a tested comparison of quantizers, so that I choose algorithms on evidence and do not upgrade blindly.

#### Acceptance Criteria

1. THE FOXFIRE_Pipeline SHALL produce `docs/QUANTIZER_COMPATIBILITY.md` covering ModelOpt (pinned v0.48.0 and the latest release), GPTQModel, and llm-compressor.
2. THE compatibility document SHALL state, for each quantizer, support for the Qwen4 MoE architecture (per-expert modules, GDN, QSA, hyper-connections), NVFP4 W4A4, FP8, MXFP8, local-Hessian or equivalent calibration, layerwise calibration, and memory management.
3. WHEN the compatibility of a quantizer with Qwen4 is claimed, THE FOXFIRE_Pipeline SHALL back the claim with a CPU-side test (module-discovery or small-layer test) or label the claim unverified.
4. THE compatibility document SHALL compare newer ModelOpt versions against v0.48.0 on algorithms, compatibility and memory management, and SHALL record a recommendation to pin or upgrade with the evidence.
5. THE Quantizer_Toolkit SHALL stay on the pinned ModelOpt version until the document records evidence that a newer version is better and compatible.
6. WHERE GPTQModel NVFP4 Schur-Replay is available, THE compatibility document SHALL record whether the method is compatible with Qwen4 MoE.

### Requirement 8: Reproducible quantization infrastructure

**User Story:** As a quantization engineer, I want a pinned, resumable pipeline, so that any checkpoint can be reproduced independently.

#### Acceptance Criteria

1. THE Quantizer_Toolkit SHALL provide recipes for ModelOpt local-Hessian PTQ, ModelOpt AutoQuantize, NVFP4 W4A4, FP8 and MXFP8 mixed precision, GPTQModel NVFP4 Schur-Replay (where compatible), and an RTN control.
2. THE Quantizer_Toolkit SHALL pin all Python dependencies, toolchain commit SHAs and the Nix environment so that a recipe can be rebuilt from a clean checkout.
3. THE Quantizer_Toolkit SHALL support layerwise calibration with CPU and NVMe staging.
4. WHEN a quantization run is interrupted, THE Quantizer_Toolkit SHALL resume from the last completed layer checkpoint without repeating completed layers.
5. WHEN the same recipe, source revision, Calibration_Set and seed are provided, THE Quantizer_Toolkit SHALL produce byte-identical calibration sample selection and an identical Precision_Manifest.
6. THE Quantizer_Toolkit SHALL read the original BF16 checkpoint as the quantization source and SHALL fail with a descriptive error if a recipe requests requantization from GGUF while the BF16 source exists.
7. WHILE running an initial non-expert ablation, THE Quantizer_Toolkit SHALL copy RadixArk expert codes and scales into the output with bytes identical to the source.
8. THE Quantizer_Toolkit SHALL export directly to safetensors and to a Basalt pack.
9. THE FOXFIRE_Pipeline SHALL include a design study on streaming individual layers through the RTX 5090 so that full BF16 residency is not required, with peak GPU and host memory estimates.
10. THE Quantizer_Toolkit SHALL provide CPU-only tests that exercise each recipe on a reduced-size synthetic model with the Qwen4 tensor naming and expert structure.
11. THE Quantizer_Toolkit SHALL reuse conventions and utilities from `tools/recon/` and SHALL NOT duplicate them.

### Requirement 9: Candidate precision policies

**User Story:** As a quantization engineer, I want independently testable policies, so that each precision change can be attributed.

#### Acceptance Criteria

1. THE Recipe set SHALL define Policy_R0 through Policy_R7 as separate Precision_Manifests under `recipes/foxfire/`.
2. THE Precision_Manifest of each policy SHALL differ from Policy_R0 only in the tensor groups named by that policy, except where a policy is defined as cumulative and records its parent.
3. THE Precision_Manifest of Policy_R0 SHALL reproduce the RadixArk checkpoint tensor-for-tensor, byte-identical.
4. WHEN a manifest is generated, THE Quantizer_Toolkit SHALL verify that every tensor in the source is assigned exactly once.
5. THE Precision_Manifests SHALL keep routers, sensitive gating parameters, hyper-connections and sparse indexer components in BF16.
6. THE Precision_Manifests SHALL keep the GDN recurrent state in FP32 until a recorded qualification run approves a change.
7. THE Precision_Manifests SHALL keep PLE n-gram embeddings host-resident and FP8 initially.
8. WHERE the engine supports native NVFP4 attention KV, THE Precision_Manifest SHALL describe KV quantization in a field separate from the weight quantization fields.
9. THE FOXFIRE_Pipeline SHALL produce `docs/PRECISION_POLICY.md` documenting each policy, its rationale, and its expected byte delta computed from the Tensor_Inventory.
10. FOR ALL Precision_Manifests, serializing then parsing then serializing SHALL produce an equal manifest (round-trip property).
11. IF a manifest contains an unknown tensor group, format or overlapping assignment, THEN THE Quantizer_Toolkit SHALL reject the manifest with a descriptive error.

### Requirement 10: Hardware-aware sensitivity search

**User Story:** As a quantization engineer, I want precision selected by a hardware-aware objective, so that average bits per weight does not mislead me.

#### Acceptance Criteria

1. THE Sensitivity_Optimizer SHALL evaluate candidates using GPU_Resident_Bytes, measured kernel time, SM120 native Tensor Core compatibility, memory bandwidth per committed token, speculative drafting cost and acceptance, long-context recall, tool-call accuracy, code editing accuracy, and validated tasks per GPU-hour.
2. WHERE a measurement is not yet available, THE Sensitivity_Optimizer SHALL mark the term as an estimate and SHALL report which terms are measured and which are estimated.
3. THE Sensitivity_Optimizer SHALL generate candidate Packs for GPU_Resident_Bytes budgets of 24, 22, 21 and 20 GiB, and SHALL report a budget as unachievable together with the blocking constraint when no candidate satisfies the quality constraints.
4. THE Sensitivity_Optimizer SHALL compute the KV pool capacity for each Pack from `docs/VRAM_BUDGET.md` and SHALL flag Packs whose shared KV pool falls below 1,081,296 token positions.
5. THE Sensitivity_Optimizer SHALL verify that each Pack supports six concurrent agents under the VRAM budget.
6. THE FOXFIRE_Pipeline SHALL produce `docs/FOXFIRE_PACK_MATRIX.md` listing every Pack with its policies, Disk_Bytes, GPU_Resident_Bytes, KV capacity, status, and evidence labels.
7. THE Sensitivity_Optimizer SHALL reject claims that a smaller Pack is faster, or that a faster Pack yields more valid tasks, unless a measurement in the Execution_Ledger supports the claim.

### Requirement 11: Calibration data

**User Story:** As a quantization engineer, I want separate, well-defined calibration and held-out datasets, so that results are not contaminated.

#### Acceptance Criteria

1. THE FOXFIRE_Pipeline SHALL produce `docs/CALIBRATION_PLAN.md` defining the Calibration_Set and the Held_Out_Set.
2. THE Calibration_Set SHALL cover repo-level coding, structured JSON and YAML, tool calls, multi-turn agent workflows, multi-file editing, long-context retrieval with distractors, and speculative generation.
3. THE Quantizer_Toolkit SHALL record the identity of the Calibration_Set (content hash, sample count, token count, selection seed) in every Export_Bundle.
4. THE Quantizer_Toolkit SHALL pack calibration samples deterministically, with the packed sample count and sequence length set by the recipe (reference: 512 samples of 2048 tokens).
5. WHEN a sample is a candidate for the Calibration_Set, THE Quantizer_Toolkit SHALL check its content hash against the RATFIRE_Split and Held_Out_Set and reject any overlap.
6. IF an overlap with the RATFIRE_Split is detected, THEN THE Quantizer_Toolkit SHALL abort the run and report the overlapping sample identifiers.
7. THE Quantizer_Toolkit SHALL provide a leak-check test that fails when a Calibration_Set contains any Held_Out_Set sample.

### Requirement 12: Evaluation harness

**User Story:** As a quantization engineer, I want a numerical and task-level evaluation harness, so that candidates are qualified on evidence.

#### Acceptance Criteria

1. THE Eval_Harness SHALL measure layer-level output error, teacher-forced logit divergence, top-k agreement, routing changes, indexer selection changes and MTP acceptance for each Pack against the BF16 reference.
2. THE Eval_Harness SHALL evaluate deterministic sampling and recommended sampling as separate profiles and SHALL report results per profile.
3. THE Eval_Harness SHALL run task-level qualification across at least three seeds before a Pack can be marked promoted.
4. THE Eval_Harness SHALL report, for each Pack, validated tasks per GPU-hour with the seed variance.
5. IF fewer than three seeds completed for a Pack, THEN THE Eval_Harness SHALL mark the Pack as not promotable.
6. THE Eval_Harness SHALL reuse the criteria in `docs/QUALIFICATION_PLAN.md` and SHALL record any change to those criteria in the Execution_Ledger.
7. THE Eval_Harness SHALL provide CPU-only unit tests for each metric using known inputs with known expected values.
8. FOR ALL logit sets, the logit divergence of a set against itself SHALL equal zero (invariant property).

### Requirement 13: Export integrity

**User Story:** As a quantization engineer, I want every checkpoint exported with complete provenance, so that results can be audited and reproduced.

#### Acceptance Criteria

1. THE Export_Bundle SHALL contain the immutable source revisions, toolchain revisions, Calibration_Set identity, the exact Precision_Manifest, the Tensor_Inventory, SHA-256 checksums of all files, and complete tokenizer and config metadata.
2. THE Export_Bundle SHALL contain an MTP preservation report, an export and reload validation result, a numerical qualification report and a runtime benchmark report.
3. WHEN a checkpoint is exported, THE Quantizer_Toolkit SHALL reload the exported checkpoint and compare each tensor name, shape and dtype to the Precision_Manifest.
4. WHEN a Basalt pack is exported, THE Quantizer_Toolkit SHALL verify preservation of weight layout, FP4 encoding, scaling hierarchy, activation quantization and kernel dispatch against the Precision_Manifest.
5. IF any integrity check fails, THEN THE Quantizer_Toolkit SHALL mark the Export_Bundle as invalid and SHALL withhold the promoted status.
6. IF a report in the Export_Bundle has not been generated because the run requires a GPU_Experiment, THEN THE Export_Bundle SHALL mark the report as pending.
7. FOR ALL exported checkpoints, the SHA-256 checksums in the Export_Bundle SHALL match the files on disk.

### Requirement 14: Operational safety

**User Story:** As the operator of the Production_Service, I want strict guardrails, so that FOXFIRE work never disrupts Inkling.

#### Acceptance Criteria

1. THE FOXFIRE_Pipeline SHALL perform no stop, restart, configuration change or GPU use on the Production_Service on esnixi.
2. THE FOXFIRE_Pipeline SHALL perform no change to OmniRoute routes.
3. THE FOXFIRE_Pipeline SHALL NOT rent cloud infrastructure or publish a checkpoint without an Authorized_Action.
4. THE FOXFIRE_Pipeline SHALL run research, CPU-side inspection, implementation and local packaging without a GPU.
5. WHEN a step requires a GPU_Experiment, THE Quantizer_Toolkit SHALL refuse to start the step unless an Authorized_Action is recorded in the Execution_Ledger.
6. THE FOXFIRE_Pipeline SHALL be read-only toward the sibling Inkling repository.

### Requirement 15: GPU experiment preparation

**User Story:** As a quantization engineer, I want GPU experiments fully prepared, so that approved runs are cheap, safe and decisive.

#### Acceptance Criteria

1. THE FOXFIRE_Pipeline SHALL prepare each GPU_Experiment with a resource budget (GPU memory, host memory, NVMe space, wall time), a recovery mechanism, and acceptance criteria.
2. THE FOXFIRE_Pipeline SHALL rank the candidate GPU_Experiments by expected value and cost and SHALL identify the highest-value first GPU_Experiment with the rationale.
3. THE FOXFIRE_Pipeline SHALL record the ranking and each experiment's preconditions in `docs/FOXFIRE_PACK_MATRIX.md`.
4. WHEN a GPU_Experiment is prepared, THE FOXFIRE_Pipeline SHALL verify through a CPU-side dry run that all inputs resolve and all recipe steps validate.

### Requirement 16: Execution ledger and documentation

**User Story:** As a quantization engineer, I want a complete record of work and results, so that every claim is traceable.

#### Acceptance Criteria

1. THE FOXFIRE_Pipeline SHALL produce `docs/QUANTIZATION_EXECUTION_LEDGER.md` as an append-only record of each run with command, inputs, revisions, outputs, duration and outcome.
2. THE FOXFIRE_Pipeline SHALL produce `docs/QUANTIZATION_RESEARCH.md`, `docs/CHECKPOINT_COMPARISON.md`, `docs/PRECISION_POLICY.md`, `docs/QUANTIZER_COMPATIBILITY.md`, `docs/CALIBRATION_PLAN.md` and `docs/FOXFIRE_PACK_MATRIX.md`, and SHALL extend `docs/TENSOR_INVENTORY.md`.
3. THE FOXFIRE_Pipeline SHALL label each quantitative claim in the documents verified, computed, measured or unverified.
4. THE FOXFIRE_Pipeline SHALL place tooling under `tools/quantize/`, `tools/checkpoint-inspect/` and `tools/quantization-eval/`, and recipes under `recipes/foxfire/`.
5. THE FOXFIRE_Pipeline SHALL regenerate generated sections of the documents through scripts so that regeneration yields identical output for identical inputs (idempotence property).
