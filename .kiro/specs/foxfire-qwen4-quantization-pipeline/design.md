# Design Document

## Overview

Operation FOXFIRE is a CPU-only, non-disruptive pipeline that turns the existing recon tooling (`tools/recon/`) and documents (`docs/TENSOR_INVENTORY.md`, `docs/VRAM_BUDGET.md`, `docs/QUALIFICATION_PLAN.md`, `pins/PINS.md`) into a reproducible quantization system for Qwen4-35B-A3B. This design covers:

- Phase Q0 in full: a `Checkpoint_Inspector` that extends the recon scripts into a general tensor-forensics tool, plus a `Source_Registry` that verifies every named external repository/checkpoint against the Hugging Face and GitHub APIs.
- Non-disruptive preparation for Q1-Q5: a `Quantizer_Toolkit` (recipes, manifests, resumable layerwise execution), a `Sensitivity_Optimizer` (Pack generation under GPU-memory budgets), and an `Eval_Harness` (numerical + task-level qualification), none of which touch a GPU in this spec.
- Resolution of the two open design questions carried from requirements, using data already computed in `docs/VRAM_BUDGET.md` and `docs/QUALIFICATION_PLAN.md` (see "Research Findings" below) rather than new measurements.
- Ranking and preparation (not execution) of GPU experiments, with the Execution_Ledger as the single append-only audit trail.

Everything in this spec runs on `stabulous` (or any CPU host), reads remote metadata over HTTPS range requests, and never touches `esnixi` or the Inkling production service (Requirement 14).

## Research Findings

### Finding 1: Are the 20/21/22/24 GiB packs feasible for 1,081,296 positions / six agents?

Source: `docs/VRAM_BUDGET.md`, sections "What the numbers say" and "Revision after the first conversion", computed by `tools/recon/vram_budget.py` from real safetensors headers (`recon/raw/hdr_*.json`) — labelled **[C]** calculated, not yet GPU-measured.

- Device budget: 32,607 MiB = 31.843 GiB (RTX 5090, `nvidia-smi`, **[V]**).
- At the *checkpoint-declared* resident-weight sizes (RadixArk 22.138 GiB text-only, local-inference-lab 20.984 GiB), only an NVFP4-class KV cache (576 B/cell/layer, rotated) fits the 1,081,296-position target with headroom: RadixArk leaves **+3.21 GiB** (+1.61 GiB with MTP resident); local-inference-lab leaves **+4.37 GiB** (+2.77 GiB with MTP). FP8 and INT8 KV leave **negative** headroom for RadixArk (-1.30 / -1.62 GiB) and near-zero for local-inference-lab. BF16 KV only supports ~0.30-0.40M positions — nowhere near the target.
- After the **first real CPU-only conversion** of RadixArk through Basalt's converter (`logs/convert-radix-text.log`, `recon/pack_inventory_radix_text.md`, **[M] measured**), GPU-resident text weights are **20.060 GiB**, not 22.138 GiB, because the converter requantizes dense attention/embedding tensors to Q6_K/Q8_0 and adds an INT8 `hc8` copy of hyper-connections. Recomputed headroom at the full 1,081,296-position target, 10 QSA layers, six slots:
  - NVFP4 rotated KV + Basalt's current FP32 pooled index: **+4.33 GiB** free (no MTP), **+4.05 GiB** (MTP resident).
  - NVFP4 rotated + an FP8 pooled index (engine change required): **+5.29 / +5.02 GiB** free.
  - FP8 or INT8 KV remain infeasible at this pool size even post-conversion (-0.19 to -0.78 GiB with FP32 index; only marginally positive, 0.18-0.78 GiB, with an FP8 index that does not exist in Basalt yet).

**Conclusion carried into this design**: the 20/21/22 GiB Pack budgets (Requirement 10.3) are feasible **only in combination with NVFP4-class KV quantization**; they are not feasible with BF16, FP8 or INT8 KV at this pool size and slot count, regardless of which text-weight Pack is chosen. The 24 GiB budget is feasible with any KV format down to FP8 (not BF16) because it has roughly 2-4 GiB more slack than the measured-conversion case above. This is **computed, not measured on a GPU**; the `Sensitivity_Optimizer` (Components section) encodes exactly this budget arithmetic so it is re-derived from live header/KV data rather than hand-copied, and it must mark every Pack's KV-format requirement explicitly rather than assume NVFP4 KV is interchangeable with other formats. The `Sensitivity_Optimizer` SHALL therefore reject any 20/21/22 GiB Pack definition that pairs non-NVFP4-class KV with the 1,081,296-position / six-agent target, per Requirement 10.3's "report a budget as unachievable together with the blocking constraint" clause.

Open items this design does **not** resolve (left as recorded unknowns, not re-measured): whether Basalt keeps both the BF16 and `hc8` hyper-connection copies resident (±0.35-0.64 GiB swing), and whether `--ple-io ram` mapping of the 19-20 GiB PLE table consumes additional VRAM. Both are flagged `[U]` in `VRAM_BUDGET.md` and are Q2 GPU-gate items, not Q0 design items; the `FOXFIRE_PACK_MATRIX.md` SHALL carry them forward as caveats on every Pack row rather than silently resolve them.

### Finding 2: Does `QUALIFICATION_PLAN.md` already define seed counts and thresholds?

Yes, partially, and this design reuses rather than restates them (Requirement 12.6):

- **Seed count**: already fixed. "Recommended sampling" profile requires "multiple seeds (at least three; one is not enough, per the Inkling report)" and gate **Q9** / the task suites require this. This matches Requirement 12.3/12.5 (`at least three seeds` / `not promotable` below three) exactly — no new threshold is invented, the `Eval_Harness` only enforces the existing plan's number.
- **Thresholds**: mixed status. Some are fixed numerically but explicitly marked **[H] hypothesis**, not frozen: gate **Q3** states "mean KLD no worse than 0.02 above the reference's own quantization noise, needle within 1 of BF16 per 12 ... Thresholds are proposals [H], to be set from the first data, then frozen." Gate **Q2**'s pass condition (pool ≥ 1,081,296 positions with six slots, "or a documented smaller figure with its cause") is a concrete, already-frozen threshold. Gates Q4-Q8, Q10 state qualitative pass/fail conditions (bit-exactness, no divergence, isolation) without a single numeric threshold to tune.
- **Design decision**: the `Eval_Harness` (Components section) reads thresholds and seed counts from `QUALIFICATION_PLAN.md` as data, not as constants compiled into the tool, and records any change to a `[H]` threshold in the Execution_Ledger per the plan's own rule ("Thresholds are proposals [H] ... EXECUTION_LEDGER.md" and Requirement 12.6's "SHALL record any change to those criteria in the Execution_Ledger"). This avoids a second, drifting copy of the gate table.

## Architecture

```mermaid
flowchart TB
    subgraph Research["Source verification (Req 1-2)"]
        SR[Source_Registry] -->|HF/GitHub API| EXT[(External repos/checkpoints)]
        SR --> RESEARCH[docs/QUANTIZATION_RESEARCH.md]
        SR --> COMPARE[docs/CHECKPOINT_COMPARISON.md]
    end

    subgraph Inspect["Checkpoint_Inspector (Req 3-6)"]
        CI[Checkpoint_Inspector] -->|range requests, reuses| FH[tools/recon/fetch_headers.py]
        CI -->|reuses| INV[tools/recon/inventory.py]
        CI --> TI[docs/TENSOR_INVENTORY.md]
        CI --> ANOM[Anomaly flags]
        CI --> MTP[MTP preservation report]
    end

    subgraph Policy["Quantizer_Toolkit (Req 7-9)"]
        QC[docs/QUANTIZER_COMPATIBILITY.md]
        PM[Precision_Manifest R0..R7] --> PP[docs/PRECISION_POLICY.md]
        QT[Quantizer_Toolkit] --> PM
        QT --> RECIPES[recipes/foxfire/*]
    end

    subgraph Select["Sensitivity_Optimizer (Req 10)"]
        SO[Sensitivity_Optimizer] -->|reads| TI
        SO -->|reads| VB[docs/VRAM_BUDGET.md]
        SO --> MATRIX[docs/FOXFIRE_PACK_MATRIX.md]
    end

    subgraph Calib["Calibration (Req 11)"]
        CAL[Calibration_Set / Held_Out_Set] --> CALPLAN[docs/CALIBRATION_PLAN.md]
    end

    subgraph Eval["Eval_Harness (Req 12-13)"]
        EH[Eval_Harness] -->|reads thresholds| QP[docs/QUALIFICATION_PLAN.md]
        EH --> EXPORT[Export_Bundle]
    end

    subgraph Ledger["Execution_Ledger (Req 16)"]
        LEDGER[docs/QUANTIZATION_EXECUTION_LEDGER.md]
    end

    TI --> SO
    PM --> SO
    SO --> EH
    CAL --> QT
    QT --> EXPORT
    SR -.records.-> LEDGER
    QT -.records.-> LEDGER
    SO -.records.-> LEDGER
    EH -.records.-> LEDGER
```

Directory layout (new, additive to the existing tree):

```
tools/checkpoint-inspect/   # Checkpoint_Inspector: source_registry.py, inspect.py, anomalies.py, mtp_diff.py
tools/quantize/             # Quantizer_Toolkit: manifest.py, recipe_runner.py, calibration.py, export.py
tools/quantization-eval/    # Eval_Harness: metrics.py, qualify.py, seeds.py
recipes/foxfire/            # r0.yaml .. r7.yaml Precision_Manifests
docs/QUANTIZATION_RESEARCH.md
docs/CHECKPOINT_COMPARISON.md
docs/PRECISION_POLICY.md
docs/QUANTIZER_COMPATIBILITY.md
docs/CALIBRATION_PLAN.md
docs/FOXFIRE_PACK_MATRIX.md
docs/QUANTIZATION_EXECUTION_LEDGER.md
docs/TENSOR_INVENTORY.md    # extended, not replaced
```

All CPU-only tools are Python 3, consistent with `tools/recon/*.py`, and are wired into the Nix flake (`flake.nix`, `nix/checks.nix`) as flake checks, matching the existing `tools/recon` pattern of `refresh.sh` + direct script invocation.

## Components and Interfaces

### Source_Registry (`tools/checkpoint-inspect/source_registry.py`)

- Input: a static list of named sources (Requirement 1.4) with user-supplied descriptions.
- For each source, calls the Hugging Face Hub API (`/api/models/{repo}` or `/api/datasets/{repo}`) or GitHub API (`/repos/{owner}/{repo}`, `/repos/{owner}/{repo}/pulls/{n}`) to fetch existence, default branch/revision SHA, and metadata; reuses the HTTP session/retry conventions of `tools/recon/fetch_headers.py`.
- Output: a `SourceRecord` list (status: `exists` | `missing` | `differs`, canonical URL, revision SHA, discrepancy note) serialized to JSON under `recon/foxfire/source_registry.json` and rendered into `docs/QUANTIZATION_RESEARCH.md`.
- Appends new pins to `pins/PINS.md` (Requirement 1.5) rather than writing a second pin file; a pin-mismatch check (Requirement 1.6) is a small helper (`verify_pin(name, expected_sha)`) imported by any tool that consumes a pinned input, including the existing `tools/recon/*` scripts going forward.
- On a single source's API failure, records the discrepancy and continues (Requirement 1.3) — failures are per-source, never fatal to the batch.

### Checkpoint_Inspector (`tools/checkpoint-inspect/inspect.py`)

- Thin orchestration layer over the existing `tools/recon/fetch_headers.py` (range-request header fetch, cached under `recon/raw/`) and `tools/recon/inventory.py` (`load`, `summarize`, `cat` classification). No weight bytes are read (Requirement 3.2); only `safetensors` header JSON, `config.json`, `model.safetensors.index.json` and any `quantization_config` are fetched.
- Extends `inventory.py`'s per-tensor record with the fields Requirement 4 needs that are not yet columns in `TENSOR_INVENTORY.md`'s generated table: source-tensor identity (base-checkpoint name a candidate tensor derives from), explicit `weight_scale` / `weight_scale_2` / `input_scale` tensor names (already visible per-tensor in the headers, now surfaced per-row instead of only in aggregate), GPU/host/unused residency, Basalt engine support status (cross-referenced against `third_party/basalt-patched`'s known tensor-name handling), tied/shared relationships, and a `verified | computed | measured | unverified` label per derived field (Requirement 4.8).
- `anomalies.py` implements three detectors directly over the per-tensor records of a (source, candidate) pair:
  - *silent expansion*: candidate dtype byte-width > source dtype byte-width for the same logical tensor, no documented reason tag.
  - *duplicate packed weight*: more than one tensor name maps to the same logical weight identity (via the source-tensor-identity field) in the same pack.
  - *re-encoding*: dtype or quantization format differs between source and candidate for the same logical tensor; reports the byte delta.
  - These generalize the already-measured findings in `TENSOR_INVENTORY.md` (Q6_K requantization, larger Q8_0 PLE table, INT8 `hc8` copy) as instances of "re-encoding" and "duplicate packed weight" respectively (Requirement 5.5), so the known cases become regression examples for the detectors rather than hand-written prose.
- `mtp_diff.py` compares `mtp.*` tensor sets by name/shape/dtype between base and candidate (Requirement 6.1-6.3), emitting an `MtpReport` consumed both by `docs/CHECKPOINT_COMPARISON.md` and by every `Export_Bundle` (Requirement 6.4).
- Output machine-readable format: JSON Lines, one record per tensor, matching the existing `recon/raw/hdr_*.json` shape plus the new fields — chosen over a binary format so `diff`/`grep` keep working, consistent with the rest of `recon/raw/`. `gen_inventory_md.py` is extended (not replaced) to render this into `docs/TENSOR_INVENTORY.md`.

### Quantizer_Toolkit (`tools/quantize/`)

- `manifest.py` defines the `Precision_Manifest` schema: a mapping from tensor-group name (reusing `inventory.py`'s `cat()` categories) to `{format, block_size, scale_layout, residency}`, plus a `parent` field for cumulative policies (Requirement 9.2). Policies R0-R7 are YAML files under `recipes/foxfire/` that this module loads, validates (every source tensor assigned exactly once; Requirement 9.4) and diffs against R0.
- R0 is defined as a pass-through manifest asserting byte-identical reproduction of the RadixArk checkpoint (Requirement 9.3) — enforced by a checksum comparison against `recon/raw/hdr_radix.json`, not by regenerating bytes.
- Fixed invariants encoded directly in the R0-R7 schema validator, not left to each recipe author to remember: routers, gating, hyper-connections and the QSA indexer pinned to BF16 (9.5); GDN recurrent state pinned to FP32 unless a recorded qualification run overrides it (9.6); PLE n-gram table pinned host-resident FP8 initially (9.7); a separate `kv_format` field distinct from weight quantization fields (9.8).
- `recipe_runner.py` executes a manifest against a BF16 source checkpoint (refusing GGUF re-quantization when a BF16 source exists, Requirement 8.6) with per-layer checkpointing to local disk so an interrupted run resumes from the last completed layer (8.4) and reruns are deterministic given the same seed (8.5). This is prepared and unit-tested on a small synthetic Qwen4-shaped model (8.10) but not executed against the real 105 GiB checkpoint in this spec, since that needs GPU time.
- `calibration.py` implements the deterministic packing and the leak checks described under Calibration below.
- `export.py` writes safetensors and a Basalt pack (8.8), and on export reloads and diffs every tensor name/shape/dtype against the manifest (13.3) and, for Basalt packs, checks layout/FP4 encoding/scaling/activation-quant/kernel-dispatch preservation (13.4) using `tools/recon/pack_inventory.py`'s existing section-table reader.

### Sensitivity_Optimizer (`tools/quantize/pack_select.py`, invoked standalone)

- Reuses `tools/recon/vram_budget.py`'s formulas directly (same KV-format byte table, same GDN-state formula) rather than re-deriving them, so the Finding 1 numbers above and the tool's output never drift apart.
- For each of the four GPU_Resident_Bytes budgets (24/22/21/20 GiB) and each candidate KV format, computes `weights + KV(main+index) + GDN_state` against `31.843 GiB - reserve` for reserve in `{1.5, 2.5, 3.5}` GiB (matching `VRAM_BUDGET.md`'s existing reserve table), and marks a Pack `unachievable` with the blocking term named (e.g. `"KV: needs 10.63 GiB, only 9.4 GiB free after weights"`) when no combination clears the bar — directly satisfying 10.3's "unachievable ... with the blocking constraint."
- Flags any Pack whose selected KV format yields fewer than 1,081,296 positions for six slots (10.4, 10.5) using the same arithmetic.
- Does not accept "a smaller Pack is faster" style claims without an Execution_Ledger measurement backing them (10.7) — this is enforced by the `FOXFIRE_PACK_MATRIX.md` generator refusing to print a speed/throughput column for any Pack that has no corresponding ledger entry; it prints `pending` instead.

### Eval_Harness (`tools/quantization-eval/`)

- `metrics.py`: layer output error, teacher-forced logit divergence (KLD), top-k agreement, routing/indexer selection change, MTP acceptance — pure functions over tensors/logit arrays, independent of any live model, enabling CPU-only unit tests with known inputs (12.7).
- `qualify.py`: reads seed count and thresholds from `QUALIFICATION_PLAN.md`'s gate table (parsed, not hand-copied — see Finding 2) rather than hardcoding `3` seeds or the `0.02` KLD margin; marks a Pack `not promotable` if fewer than the plan's minimum seed count completed (12.5).
- Separate deterministic vs. recommended-sampling profiles are first-class parameters to every metric call, never conflated (12.2).

### Export_Bundle writer

Produced by `tools/quantize/export.py`; bundles source/toolchain revisions, Calibration_Set identity, the Precision_Manifest, the Tensor_Inventory snapshot, SHA-256 checksums of every file, tokenizer/config metadata, the MTP preservation report, and (marked `pending` until a GPU_Experiment runs) the export/reload validation, numerical qualification and runtime benchmark reports (13.1, 13.2, 13.6).

## Data Models

```python
# tools/checkpoint-inspect/inspect.py
@dataclass(frozen=True)
class TensorRecord:
    name: str
    shape: tuple[int, ...]
    dtype: str
    storage_bytes: int
    source_tensor: str | None          # identity in the base checkpoint
    quant_format: str | None           # e.g. "nvfp4", "fp8_e4m3", "q6_k", None if unquantized
    block_size: int | None
    weight_scale: str | None           # tensor name
    weight_scale_2: str | None
    activation_scale: str | None
    residency: Literal["gpu", "host", "unused"]
    engine_format: str                 # runtime execution format in Basalt
    engine_supported: bool
    tied_to: str | None
    sensitivity: Literal["measured", "assumed"]
    verification: Literal["verified", "computed", "measured", "unverified"]

@dataclass(frozen=True)
class SourceRecord:
    name: str
    status: Literal["exists", "missing", "differs"]
    canonical_url: str
    revision: str | None
    discrepancy: str | None

@dataclass(frozen=True)
class AnomalyFlag:
    kind: Literal["silent_expansion", "duplicate_packed_weight", "re_encoding"]
    tensor: str
    source_tensor: str | None
    byte_delta: int
    note: str

@dataclass(frozen=True)
class MtpReport:
    checkpoint: str
    base_tensor_count: int
    candidate_tensor_count: int
    missing: list[str]
    dtype_changed: list[tuple[str, str, str]]  # name, base_dtype, candidate_dtype
    status: Literal["complete", "incomplete", "modified"]

# tools/quantize/manifest.py
@dataclass(frozen=True)
class TensorGroupSpec:
    group: str                          # matches inventory.py cat()
    format: str
    block_size: int | None
    scale_layout: str | None
    residency: Literal["gpu", "host"]
    kv_format: str | None = None        # separate from weight format, per Req 9.8

@dataclass(frozen=True)
class PrecisionManifest:
    policy: str                         # "R0".."R7"
    parent: str | None                  # cumulative-policy base, if any
    groups: tuple[TensorGroupSpec, ...]

    def to_json(self) -> str: ...
    @staticmethod
    def from_json(s: str) -> "PrecisionManifest": ...

# tools/quantize/pack_select.py
@dataclass(frozen=True)
class Pack:
    budget_gib: int                     # 24, 22, 21, 20
    policy: str
    kv_format: str
    reserve_gib: float
    gpu_resident_bytes: int
    disk_bytes: int
    kv_positions: int
    status: Literal["achievable", "unachievable"]
    blocking_constraint: str | None

# tools/quantization-eval/qualify.py
@dataclass(frozen=True)
class PackQualification:
    pack: str
    seeds_completed: int
    seeds_required: int                 # read from QUALIFICATION_PLAN.md
    promotable: bool
    metrics: dict[str, float]
    thresholds_source: Literal["frozen", "hypothesis"]
```

Serialization: `TensorRecord`/`SourceRecord`/`AnomalyFlag`/`MtpReport` persist as JSON Lines under `recon/raw/` and `recon/foxfire/`, consistent with existing files. `PrecisionManifest` persists as YAML under `recipes/foxfire/` (human-editable, diffable) with a canonical JSON round-trip used only for the equality check in Requirement 9.10 and automated validation.

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system — essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Header-sum equals data-section-sum

For any set of fetched safetensors headers for a checkpoint, the sum of per-tensor storage bytes computed from the header SHALL equal the sum of the safetensors data-section sizes reported by the shard headers.

**Validates: Requirements 3.6**

### Property 2: Tensor inventory round-trip

For any Tensor_Inventory produced by the Checkpoint_Inspector, writing it to the machine-readable (JSON Lines) format and reading it back SHALL produce an inventory equal to the original.

**Validates: Requirements 3.7**

### Property 3: Precision manifest round-trip

For any valid Precision_Manifest, serializing to JSON, parsing, and serializing again SHALL produce byte-identical JSON on both passes (and an equal `PrecisionManifest` object after the second parse).

**Validates: Requirements 9.10**

### Property 4: Manifest tensor assignment is a partition

For any generated Precision_Manifest and any source tensor-name set it targets, every source tensor SHALL appear in exactly one tensor group of the manifest — no tensor missing, none assigned twice.

**Validates: Requirements 9.4**

### Property 5: Malformed manifests are rejected

For any manifest containing an unknown tensor group, an unknown quantization format, or two groups whose tensor-name patterns overlap, the Quantizer_Toolkit's validator SHALL reject the manifest with a descriptive error, and SHALL accept the same manifest once the defect is corrected.

**Validates: Requirements 9.11**

### Property 6: Self-divergence is zero

For any logit tensor set produced by the Eval_Harness's generators, the logit divergence (KLD) of the set against itself SHALL equal zero.

**Validates: Requirements 12.8**

### Property 7: Documentation generation is idempotent

For any fixed set of input headers, manifests and ledger entries, regenerating a generated document section twice in a row SHALL produce byte-identical output on both runs.

**Validates: Requirements 16.5**

### Property 8: Anomaly detectors fire exactly on their trigger condition

For any synthetic (source, candidate) tensor pair constructed so that the candidate's dtype is strictly wider than the source's with no documented-reason tag, the Checkpoint_Inspector SHALL flag `silent_expansion`; for any pair with no such widening, it SHALL NOT flag `silent_expansion`. The analogous property holds for `duplicate_packed_weight` (two tensors in a pack mapping to the same logical weight identity) and `re_encoding` (dtype/format differs between source and candidate for the same logical tensor), each flagged if and only if its trigger condition holds.

**Validates: Requirements 5.1, 5.2, 5.3**

### Property 9: Deterministic calibration selection

For any fixed recipe, source revision, Calibration_Set and seed, running the Quantizer_Toolkit's calibration sample selection twice SHALL produce an identical sample list and an identical resulting Precision_Manifest.

**Validates: Requirements 8.5**

### Property 10: Calibration/held-out overlap is always caught

For any Calibration_Set candidate list and Held_Out_Set/RATFIRE_Split with a deliberately injected overlapping sample, the leak check SHALL fail and report the overlapping identifiers; for any pair with no overlap, the leak check SHALL pass.

**Validates: Requirements 11.5, 11.6, 11.7**

### Property 11: Pack budget arithmetic is consistent with its inputs

For any combination of text-weight bytes, KV format, reserve and slot count, the Sensitivity_Optimizer SHALL mark a Pack `unachievable` if and only if `weights + KV(main+index) + GDN_state > device_bytes - reserve`, and SHALL name the first term that, zeroed out, would make the budget fit as the blocking constraint.

**Validates: Requirements 10.3**

## Error Handling

- **Header fetch failures** (Requirement 3.4): `fetch_headers.py`'s existing bounded-backoff retry is reused; after exhaustion, the Checkpoint_Inspector records the failing shard URL and HTTP status in the Source_Registry/Tensor_Inventory output and continues with the remaining shards/sources, never aborting the whole run for one failure.
- **Source verification failures** (1.3): a missing or differing source is a data row (`status: missing|differs`), not an exception; the registry build continues.
- **Pin mismatches** (1.6): any tool importing `verify_pin()` raises a descriptive `PinMismatchError` naming the expected and actual SHA before doing any further work with that input.
- **Malformed manifests** (9.11): `manifest.py` raises `ManifestValidationError` listing every offending tensor group/format/overlap found, not just the first.
- **GGUF-vs-BF16 source conflict** (8.6): `recipe_runner.py` raises `SourceSelectionError` naming the BF16 path that should have been used instead.
- **Interrupted quantization runs** (8.4): `recipe_runner.py` treats a missing/partial layer checkpoint directory as the normal resume case, not an error; corruption of a layer checkpoint (hash mismatch) is the actual error case and raises `LayerCheckpointCorruptError` naming the layer.
- **Export integrity failures** (13.5): `export.py` marks the whole Export_Bundle `invalid` and withholds `promoted` status; it does not attempt partial promotion.
- **GPU_Experiment without authorization** (14.5): any toolkit entry point that would require a GPU checks the Execution_Ledger for an `Authorized_Action` record first and raises `AuthorizationRequiredError` if absent, before allocating any resource.
- **Read-only boundary toward Inkling** (14.6): tools that reference `inkling-2-mini-rtx-5090` paths open them read-only; no tool in this spec writes into that sibling repository.

## Testing Strategy

**Unit tests** (CPU-only, run via the existing Nix flake checks):
- `Source_Registry`: mocked HF/GitHub API responses for the "exists", "missing" and "differs" cases (1.1-1.3).
- `Checkpoint_Inspector`: known small header fixtures with hand-computed expected `TensorRecord`s, including the already-measured anomalies (Q6_K requantization, larger PLE table, `hc8` copy) as fixed regression examples (5.5).
- `mtp_diff.py`: fixtures with a deliberately removed or dtype-changed MTP tensor, asserting `incomplete`/`modified` status (6.3).
- `recipe_runner.py`: synthetic reduced-size Qwen4-shaped model exercising each recipe (8.10), plus the resume-from-interruption path (8.4) and the GGUF-vs-BF16 refusal (8.6).
- `export.py`: round-trip export/reload comparison against a small manifest (13.3), and checksum-mismatch injection to verify `invalid` marking (13.5, Property-adjacent but example-based since there's one well-defined failure mode per check).
- `Eval_Harness` metrics: known logit arrays with known expected KLD/top-k agreement (12.7).

**Property-based tests** (minimum 100 iterations each, using Hypothesis for Python, matching the project's Python-first tooling):
- Implement Properties 1-11 above as one Hypothesis test each, generating synthetic header sets, tensor-name sets, manifests, logit arrays and calibration/held-out sample-ID sets as appropriate.
- Each test is tagged with a comment of the form `# Feature: foxfire-qwen4-quantization-pipeline, Property N: <property text>` directly above the test function, and references the corresponding design property in its docstring.
- Properties 1, 2, 3, 6, 7 are straightforward round-trip/invariant/idempotence tests over pure functions and need no mocks.
- Properties 4, 5, 8, 9, 10, 11 generate structured synthetic inputs (tensor-name sets, manifests, tensor pairs, sample-ID lists, budget tuples) via Hypothesis strategies built from the real `inventory.py` category vocabulary, so generated cases stay representative of real tensor names without requiring network access or GPU.

**Integration / example-based tests** (1-3 examples, not property-based, per the PBT-applicability guidance):
- Live HF/GitHub API calls against the real pinned sources (Requirement 1.2) — network-dependent, run outside the main CPU-only unit test pass, result recorded in the Execution_Ledger.
- One real conversion-tool run (already captured in `logs/convert-radix-text.log`) is reused as a fixture rather than re-run per test.
- `docs/*.md` generation: snapshot comparison against a known-good rendering for a fixed fixture set, catching formatting regressions that a property test wouldn't (content/formatting is not a "for all inputs" property).

**Why PBT is not used for every requirement**: requirements that are purely document-content, one-shot external-API verification, or operational guardrails (Requirements 1, 2, 6.2, 6.4, 7, 13.1, 13.2, 14, 15, 16.1-16.4) do not have a meaningful universal "for all inputs" statement over our own code — they are integration checks against real external state or fixed-content assertions, and are covered by the example-based/integration tests above instead.
