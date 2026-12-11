# CROWN CR-03: sparse-indexer accuracy (scaled indexer key representations)

Status of this file: implementation section written by FEAT-001 (engine, tests, screening tools). The screening results, the decision, the
#2179 verdict and the job table are added by the later steps.

## What is implemented (basalt branch `crown-idx`, base 836ce585 = LV-01 BASIN + LV-05 serving fixes)

The indexer stores one pooled key row (128 values) per four cells in each of the 10 QSA layers. Before CR-03 a state held FP32 rows (default) or
plain E4M3 codes without a scale (`--indexer-fp8`). CR-03 adds scaled and 16-bit rows behind `--indexer-repr NAME`; the default is untouched.

| `--indexer-repr` | codes | scales | row bytes | B/cell at 10 layers (`10 * row_bytes / 4 + 10`) |
|---|---|---|---:|---:|
| `fp32` (default) | FP32 | none | 512 | 1290 |
| `e4m3` (= `--indexer-fp8`) | E4M3 | none | 128 | 330 |
| `e4m3r` | E4M3 | 1 FP32 per row | 132 | 340 |
| `e4m3g2` / `e4m3g4` / `e4m3g8` | E4M3 | 2 / 4 / 8 FP32 per row | 136 / 144 / 160 | 350 / 370 / 410 |
| `i8r` / `i8g4` | INT8 | 1 / 4 FP32 per row | 132 / 144 | 340 / 370 |
| `f16` / `bf16` | IEEE half / bfloat16 | none | 256 | 650 |

`--indexer-fp32-layers L,L,...` keeps the listed QSA layers FP32 under any coded format (screening arm "selective FP32"); it is refused with
`--vram-elastic` (grouped layout, one row size per group). `--indexer-fp8` and `--indexer-repr` both set the process format; the later flag wins.

Design (fixed in the plan, implemented as written):
- A coded row is self-contained, `[codes][FP32 scales]` in `qsa_key_row_bytes(fmt, 128)` bytes. Every consumer that moves, zeroes or snapshots a
  row (snapshot page spans, partial re-zero `memset2D`, grouped/elastic interleave, spare recode, speculative pair snapshot/rollback, slot reset)
  moves the span as one unit, so a row can never pair with a scale from another write, and an all-zero row decodes to 0.
- One encoder (`qsa_key_store`, `qsa_key_format.cuh`) in every writer: `native_qsa_indexer` append / batch / commit_layers / commit_seg, the fused
  decode kernel (`qsa_dec_fused`), and the spare-row recode (`native_qsa_indexer_spare_codes`). Scale from the FP32 key `y` the append computed:
  E4M3 `amax/448`, INT8 `amax/127`, code `y / scale` (`__fdiv_rn`), E4M3 by `kv4_e4m3_code` (saturating), INT8 `rn` clamped to +-127. A zero group or one
  whose scale would be denormal stores scale 0 and codes 0; a non-finite amax is stored as the scale (the group then decodes non-finite); F16/BF16 clamp
  finite inputs to the format's largest finite value. Group max = warp max, then a shared-memory max across warps behind a named barrier (`bar.sync 1, D`).
- One decode in every reader (`qsa_pooled_row4` / `qsa_pooled_val`, templated on the format): `float(code) * scale`, one FP32 multiply, then the
  unchanged FP32 dot products in the unchanged order. So a coded score is the FP32 kernel's score over the dequantized keys, bitwise. Readers covered: the
  register decode kernel, generic, segment, tensor-core, two-pass family. The opt-in BF16 scorer and the 256-wide (Qwen4-MoE) head take FP32 and plain
  E4M3 only (they decline / refuse the other formats). The raw tail and the spare `dead` key stay FP32; the coded spare row is re-encoded from `dead`.
- Snapshot format id: FP32 0, plain E4M3 +64 (unchanged), others `64 + 128 * (ordinal - 1)`; a snapshot of one format never restores into a state of another.
- The engine start prints `indexer-repr NAME: pooled key row N B (FP32 512 B), S scale(s) a row`; the server's startup line shows `indexer-repr=NAME`
  (`indexer-fp8` for the legacy flag, `indexer-fp32-layers=...`), which is the evidence the screening harness grades arms on.

## Tests (all in the `basalt-crown-idx-tests` build; GPU programs run by `tools/crown/jobs/job_cr03_tests.sh`)
- `qsa_scores_parity`: every coded format x decode / generic / grouped stride / tensor-core / two-pass / segment entry, bitwise against the FP32 kernels over
  the host-dequantized keys; zero, constant, huge, denormal, mixed-magnitude, infinite and tied rows; error against the original FP32 keys is printed.
- `qsa_key_format_parity`: the real writers' bytes against the host reference encoder (`tests/models/qwen4exp/kernels/qsa_key_ref.hpp`), byte for byte: single
  append, batched append, layer commit with interleaved rows and one FP32 layer, the fused decode kernel, the spare-row recode with adversarial keys, and a
  speculative rollback (save the span, append more, restore, append again: same bytes as the straight run).
- `conversation_snapshot_test` (A/B/A, cross-format rejection, device copy, partial rewrite, grouped stride per format), `prompt_split_state_test` (every
  format through the real session carve: resident, streamed, elastic-grouped), `conversation_validation_test` (CPU, in the build's ctest).
- Screening tools: `cr03_mkjobs.py` (jobs from one arm table, `cr03_arms.py`), `cr03_ctxanalyze.py` (N arms vs fp32 and vs e4m3; `harness_ok` fails when an
  arm's own banner token is missing), `cr03_selmatch.py` (N-arm selection / score divergence, per-layer ranking), `cr03_memory.py` (B/cell table checked
  against `tools/leviathan/data_gpu_model.json`: 1290 / 330), `cr03_build.sh`, `cr03_ship.sh`.
