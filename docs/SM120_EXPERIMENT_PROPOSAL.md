# SM120 experiment proposal: KV profiles (NOT AUTHORIZED, NOT EXECUTED)

No GPU action in this document has been run or is authorized. Each experiment needs its own scoped authorization via
`require_authorization`; authorization of one does not cover the next. Inkling and esnixi are not touched. Commands below are
templates: the engine binary, model path and flags are frozen at preflight from the pinned Basalt revision and checked in to the
experiment record before the request for authorization.

Host requirement for all: RTX 5090 SM120, 32,607 MiB visible and idle (Inkling service stopped by its owner or a second
device; this document does not stop it), >= 120 GiB free local disk, CUDA toolkit matching the pinned Basalt build.
Production impact: any run on the production GPU displaces Inkling for its duration. Recovery: the owner restarts the Inkling
unit; experiment processes are launched under a transient unit with a hard wall-clock limit and killed on exit; the ledger holds
start and completion entries so a crashed run is detected, not resumed silently.

| ID | Purpose | Needs | Est. wall | Acceptance |
|---|---|---|---|---|
| KVX-01 | Byte-level KV-2 vs KV-3 row diff from identical captured K/V through the real CUDA writers | CUDA, adapted kernels (head_dim 256) | < 10 min | Reader decodes both; KV-3 bytes equal CPU `kv_profiles` reference (scale codes within tie tolerance); KV-3 block SSE <= KV-2 |
| KVX-02 | Writer and reader microbenchmarks, latency per row batch | as above | < 20 min | Report ns/row; KV-3 writer cost vs KV-2; reader cost identical within noise |
| KVX-03 | Capture Q/K/V of the 10 attention layers (R0 weights, 16K to 256K prompts) | R0 pack (text pack 20.06 GiB resident, measured per VRAM_BUDGET.md) | 2 h | Capture files with SHA-256; oracle attention reproducible on CPU |
| KVX-04 | Offline fidelity KV-0..KV-3 x rotation {r0,r16,r128,r256} on captured Q/K/V | CPU only after KVX-03 | 1 h | Output rel L2, attention KL, top-k overlap with CIs over >= 5 seeds/prompts |
| KVX-05 | Indexer interaction: FP8 indexer top-k agreement under each KV profile | R0 pack | 1 h | top-k overlap vs KV-0 at 16K to 256K |
| KVX-06 | MTP acceptance and rollback: force rejection at block boundaries; bytes of rolled-back rows (including scales) equal pre-write bytes | R0 pack + MTP | 1 h | Bit-exact restore; acceptance rate with CI vs KV-0 |
| KVX-07 | Long-context retrieval 16K, 32K, 128K, 256K (live), 512K (KV-1..3), 1M (KV-2/3 only) | R4 pack | 6 h | Needle accuracy with sample counts and paired CIs; 1M compared via capture-replay, not equivalence |
| KVX-08 | Per-layer sensitivity for KV-4 | KVX-04 data | CPU | Only if some layers show f6 gain and others none; else KV-4 is dropped |

Preflight (all): `nvidia-smi` shows 32,607 MiB and no foreign processes; free disk; pinned binary SHA-256 matches the record;
pack SHA-256 matches; ledger start entry written before CUDA is initialised.
Stop conditions: any NaN in a block scale, any unexpected process on the device, wall-clock limit, free VRAM < 1.5 GiB.
Pending until measured: every throughput, latency and quality figure.

KV-0 (BF16) live runs are limited to <= 256K at R4 weights; KV-1 (FP8) <= 512K; 1M is NVFP4 only (docs/KV_PROFILES.md).

## IGNITION addendum: writer-policy and fused-writer experiments (PREPARED, NOT AUTHORIZED, NOT EXECUTED)
The engine's NVFP4 KV path is documented in `docs/KV_ALLOCATION_MODEL.md` and `docs/F6_NUMERICAL_CHARACTERIZATION.md`. Facts that change the entries above: the pinned engine has only the legacy writer; it rotates K, V and Q with a 256-point Hadamard after RoPE; the indexer keys are FP32 (so KVX-05's "FP8 indexer" is not a mode this engine has). Each entry needs its own scoped authorization of its exact frozen plan (`tools/quantize/executor.py`).

| ID | Purpose | Needs | Acceptance |
|---|---|---|---|
| KVX-09 | F5: the fused f6 writer (patch 0011's `kv4_scale_search` adapted to `kv_q4.cu`, head_dim 256, contract-order error sum) against the CPU contract on dumped blocks | patch against pinned Basalt, CUDA SM120, synthetic and captured K/V blocks | scale codes, E2M1 codes and bytes **identical** to `kv_profiles.quantize_nvfp4_blocks(..., "f32fma")` on at least 10^7 blocks including the tie, zero, tiny and saturating families; any mismatch is reported with its block |
| KVX-10 | Writer cost: F0 vs F3 for 1 to 64 rows decode and 4K to 256K prefill; kernel time and achieved bandwidth | as KVX-09 | per-row ns for both; extra global-memory bytes read or written by F3 over F0 equal zero (counter-verified), or the difference is reported |
| KVX-11 | Capture of K, V (pre-quantization) and Q for the 10 attention layers on R0, to decide F4 per layer and to rank rotations | R0 pack, `--dump` hooks of the verifier | files with SHA-256; CPU can replay attention in float64 |
| KVX-12 | Reader check: decode of F0 and F3 bytes by the engine's reader equals the CPU `unpack_row_bytes` | KVX-09 outputs | exact for finite inputs |
Unchanged by this addendum: no CUDA code was compiled for, or run on, a GPU in IGNITION. KVX-09 requires writing the kernel; its design is in `docs/F6_NUMERICAL_CHARACTERIZATION.md` (section F5).
