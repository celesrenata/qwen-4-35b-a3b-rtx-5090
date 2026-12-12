# CROWN CR-03: sparse-indexer accuracy (scaled indexer key representations)

Status: complete. Implementation, screening results, decision (no representation qualifies; the default stays FP32, no flag), the #2179 verdict
(evaluated, not integrated) and the job table are below.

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
## Screening results (FEAT-002)
Engines (built from `.worktrees/crown-idx` commit `79aef18`, patch dir `patches/crown/indexer` = 6 patches, basalt `crown-idx` tip `708e3c18a`; these are the engines of the `cr03b` jobs. The current engines, after fix `ab134d641`, are listed under Selective FP32 layers below):
- `basalt-crown-idx` `/nix/store/s01d2vwnk7cj9sbi8fv9l87fyrvb1593-basalt-qwen4-crown-idx-0.7.2`, `bin/basalt` sha256 `5614a9803214aa3c2c7cfc292ea5cd09cea27ac147c6a17f1c665ef889b88555`
- `basalt-crown-idx-tests` `/nix/store/npf20h145q21wmviv2l7hjj1vd5kqz46-basalt-qwen4-crown-idx-tests-0.7.2`
- `basalt-crown-idx-dbg` (adds `patches/crown/indexer-dbg`, the selection and score traces) `/nix/store/yfh67inl2b9nv0pdkfigqczsg3a6ccf1-basalt-qwen4-crown-idx-dbg-0.7.2`, sha256 `cc5b7ef23a2b45afe95baf62d50884bce38454ebb66366a9bf5649f7f0e9abe7`
- base for the equivalence job (same flake, empty indexer dir) `/nix/store/2811dn1j1zha3qzircnld5dl3yj7vmwb-basalt-qwen4-crown-idx-0.7.2`, sha256 `78682505ffdcdcadc6e2a42d19f2dd9cc966ea6f756fd4585892bb3b6450b27d`.
  `836ce585` has tree `c1c2ea59`, the tree `CROWN_BASE.md` names for `basalt-crown-base`, so crown-idx already sits on the CROWN base and needed no rebase.

The first test run (`20261211-054217-cr03-tests`, engine `d42467f4`) was unsuccessful: `bf16` spare-row recode differed from the host reference on the
denormal key. `native_qsa_indexer.cu` builds with `--use_fast_math`, which flushes a denormal input of `fmaxf`/`cvt`. Fix `708e3c18a`: a FP32 denormal key is a
signed zero in the 16-bit formats (device and host reference). Rebuilt, re-run as `20261211-080704-cr03b-tests`: succeeded, verdict `pass` (all six programs).
`20261211-080704-cr03b-eq` (10 greedy hashes an arm, spec0 and dflash8): succeeded, `pass`: crown-idx without a flag = base, `--indexer-fp8` = base `--indexer-fp8`,
`--indexer-repr e4m3` = `--indexer-fp8`. The default (fp32) engine is unchanged.

### Stage 0: selection and score divergence (job `20261211-080704-cr03b-s0`, succeeded, `pass`; data `tools/crown/data/cr03_stage0.json`)
Four named L6 tasks, one traced server per (arm, task), 64 verify windows. Overlap = |S_fp32 ∩ S_arm| / |S_fp32| over blocks, per layer-row.
"Whole run" pools every paired window and layer (the plan's criterion (a) metric). "First layer" is QSA layer 3 of the first window: its query and keys come
from layers no indexer has touched, so it isolates the stored key format. Score error is in units of the row's own score spread.
| arm | B/cell | whole-run mean overlap | lowest task mean | first-layer overlap | first-layer score error (rms) | whole-run score error (rms) |
|---|---:|---:|---:|---:|---:|---:|
| e4m3 | 330 | 0.866 | 0.833 | 0.9796 | 3.4e-2 | 0.29 |
| e4m3r | 340 | 0.865 | 0.831 | 0.9823 | 3.1e-2 | 0.31 |
| i8r | 340 | 0.839 | 0.812 | 0.9955 | 8.9e-3 | 0.33 |
| e4m3g2 | 350 | 0.833 | 0.805 | 0.9847 | 3.0e-2 | 0.34 |
| e4m3g4 | 370 | 0.865 | 0.831 | 0.9846 | 2.9e-2 | 0.30 |
| i8g4 | 370 | 0.870 | 0.836 | 0.9955 | 7.1e-3 | 0.31 |
| e4m3g8 | 410 | 0.862 | 0.837 | 0.9859 | 2.6e-2 | 0.34 |
| f16 | 650 | 0.837 | 0.810 | 0.9998 | 2.7e-4 | 0.34 |
| bf16 | 650 | 0.871 | 0.839 | 0.9974 | 2.1e-3 | 0.31 |
Reading: the key formats differ as expected at the first layer (f16 0.9998, bf16 0.997, INT8 0.9955, every E4M3 variant 0.980 to 0.986). By layer 7 every arm,
f16 included, diverges about as much as plain E4M3 (layer 7 score error 2.8e-2 to 5.5e-2 for every arm), and every arm's generated tokens decorrelate from
FP32's within 2 to 17 windows. A selection flip at layer 3 during the prompt read changes the hidden state, and later layers carry it. So the whole-run overlap
measures that cascade, not the format. It is 0.83 to 0.87 for every arm, and no arm, f16 included, comes near 0.995.
Per-layer divergence under e4m3 (1 - overlap): layer 35 0.242, 31 0.213, 39 0.197, 27 0.177, then 23, 19, 15, 11, 7, 3. Selective-FP32 layer list: model layers 35, 31, 39. `--indexer-fp32-layers` takes QSA ordinals (the order of the 10 QSA layers, model layer = 3 + 4 * ordinal), so the flag value is `8,7,9`. That arm is screened below.
Analyzer fix found here (`cr03_selmatch.py`, commit `be3ff90`): the select kernels pin forced blocks at 1e9. They had set the score spread (std about 5e6 on a 128K row),
so score errors read 1e-7 and the 0.95 decorrelation check always passed. The spread and the check now exclude them. Overlaps barely moved (0.79 to 0.87, still far below 0.995).

### Stage 1: reasoning-enabled retrieval (job `20261211-080704-cr03b-s1a`, wave A, succeeded, `pass`, `harness_ok` true; data `tools/crown/data/cr03_stage1a.json`)
`lv05_ctxprobe.py`, reasoning low, 6000 max tokens, seed start 2000, contexts 32768:80, 131072:60, 262144:30 (the LV-05 `ctx_think3` prompts): 170 prompts, 510 slots.
LV-05's 720 slots added the `ctx_think2` prompts, so the plan's "of 720" is 510 here.
| arm | B/cell | ok of 510 | Wilson 95% | FP32-only | arm-only | margin | McNemar p | prompt-level FP32-only / arm-only, p |
|---|---:|---:|---|---:|---:|---:|---:|---|
| fp32 | 1290 | 498 | 0.959-0.987 | | | | | |
| e4m3 | 330 | 489 | 0.938-0.973 | 12 | 3 | 9 | 0.035 | 11 / 3, 0.057 |
| e4m3r | 340 | 493 | 0.947-0.979 | 12 | 7 | 5 | 0.36 | 9 / 5, 0.42 |
| e4m3g4 | 370 | 491 | 0.943-0.976 | 12 | 5 | 7 | 0.14 | 10 / 4, 0.18 |
| f16 | 650 | 491 | 0.943-0.976 | 15 | 8 | 7 | 0.21 | 12 / 5, 0.14 |
Controls: fp32 and e4m3 reproduce LV-05 `ctx_think3` (`20261210-064733-lv05-ctx-think3`) slot for slot. All 510 answers are identical in both arms (fp32 234/177/87,
e4m3 231/173/85 by context), so the engine did not change the measurement. Against each other the coded arms are even (vs e4m3: e4m3r 11/15, e4m3g4 11/13, f16 12/14).
Each of them loses to FP32 by 5 to 9 slots, f16 too. At this size the screen does not separate an essentially exact copy (f16) from scaled E4M3.

## Decision (pre-declared rule, plan.md)
Winner = smallest B/cell meeting (a) Stage 0 mean overlap >= 0.995, (b) FP32-only minus arm-only <= 4 and McNemar p >= 0.05, (c) lifecycle tests pass,
(d) B/cell <= 650.
- (a) fails for every arm (whole-run overlap 0.83 to 0.87). (b) fails for every wave-A arm (margins 5, 7, 7, 9). (c) passes for every format (`cr03b-tests`).
- **No representation meets the rule. The default stays FP32 (no flag). CR-02 gets no indexer flag.** `--indexer-fp8` is still not recommended (p 0.035 against FP32).
- The scaled formats stay in the engine as opt-in flags: they cost nothing when unset (`cr03b-eq` pass).
- Wave B (fp32 rerun, i8r, i8g4, bf16; job `20261211-124341-cr03b-s1b`) ran as a measurement. It could not change the decision, because (a) already excludes those arms (results below).
  `e4m3g2`, `e4m3g8` are not run in Stage 1: their first-layer overlap (0.985, 0.986 at layer 3) is below every wave-B arm's. The selective-FP32 arm (`--indexer-fp32-layers 8,7,9` on e4m3, 618 B/cell) was screened in both stages after an engine fix (section below) and fails (a) and (b).
- Item 11 (winner qualification) does not apply: there is no winner.
- What the evidence says: every non-exact arm tested (nine formats, none of them FP32) diverged from FP32's selection path within 2 to 17 windows, and the Stage 0 FP32-versus-FP32 repeat (`cr03e-s0`, below) changes no block, so that divergence is not run-to-run noise. Stage 1 cannot separate f16 (7 slots behind) from scaled E4M3 (5 to 9 behind) at 510 slots. Whether only bit-exact selection can match FP32 is a hypothesis these data do not prove. The shortlist refinement below is the one design that would give exact selection. It is not implemented.

### Shortlist refinement (design only, not implemented; nothing here is established until entry-point tests and a fallback counter exist; no 4-bit indexer, no budget raise)
**Descoped to future work (2026-12-11).** Plan item 10 calls for implementing this refinement when no arm qualifies. It was descoped by the CROWN orchestrator and the owner settled it in `docs/crown/AMENDMENT_II.md` section 5: selective FP32 is not promoted, FP32 stays the numerical control, and a compressed indexer is pursued only if the winning memory envelope needs it, via controlled FP16/INT8 scoring with aligned tokens and activations. The reasons:
- FP32 stays the default, and the default already gives FP32 selection.
- The indexer does not cause the CROWN finalist's open failures, because the finalist runs the FP32 indexer.
- An exact rescore needs a new host mirror of the FP32 pooled rows, 1280 B/cell of host RAM: about 12 GiB at 36 x 256K and about 16 GiB at 12 x 1M. That memory competes directly with BASIN's pinned K/V history. It also needs a write path from every prefill and decode append, a mapped-gather rescore path, and a 4 B per-row error term (e4m3g4 rises from 370 to 380 B/cell of VRAM).
- A scaled representation only buys VRAM capacity, and the elastic-memory track handles capacity separately.
A VRAM-only variant that keeps FP32 rows for recent history only was rejected because it is not exact for older history. The design notes below stay as the starting point if the work is taken up.
Score form (`heads_score`): s_b = sum over heads h of ReLU(q_h . k_b), FP32, the forced block +1e9. ReLU is 1-Lipschitz, so a coded key k^_b gives
|s_b - s^_b| <= (sum_h ||q_h||_2) * ||k_b - k^_b||_2 + gamma_b, where gamma_b bounds the FP32 rounding of the two dot products (128 terms:
gamma_b <= 2 * 128 * u * sum_h |q_h| . |k_b|, u = 2^-24, the same bound applied in the same order).
1. Write path: each coded row also stores e_b = ||k_b - k^_b||_2 rounded up (one FP32 in the row tail: e4m3g4 144 -> 148 B a row, 380 B/cell). The writer has y and
   its code, so e_b is exact up to one upward rounding. The exact FP32 rows have no existing home: BASIN keeps K/V on the host and the indexer only in VRAM (`LV01_BASIN.md`). This needs a new host mirror of the FP32 pooled rows (512 B a row, 1280 B/cell of host memory), written from the prefill and decode append paths, plus a mapped read path for the rescore. Neither exists, and the cost estimate below does not include the mirror's write path.
2. Coarse pass: the existing coded scorer gives s^_b, plus eps_b = Q * e_b + gamma_b with Q = sum_h ||q_h||_2 (one per query row).
3. Threshold: t = the K-th largest lower bound s^_b - eps_b (K = the unchanged selection budget in blocks, the cell weights as in the top-k). Every block with
   s_b >= s_(K) has s^_b + eps_b >= t, so C = {b : s^_b + eps_b >= t} contains the true top-K and every block tied at its cutoff.
4. Exact pass: rescore C from the FP32 rows with the FP32 kernel's own arithmetic (`heads_score` order), so the scores are bitwise the FP32 path's. Then run the
   unchanged top-k over C. The tie rule depends only on (score, block index), so the selection equals FP32's exactly.
5. Fallback: if |C| exceeds the gather capacity (fixed per window, e.g. 2K), rescore every visible block from the FP32 rows. That is slow but correct and is counted.
   The raw tail, the dead key and the forced block stay as they are.
Expected cost: at e4m3g4's first-layer score error (0.03 of the row spread) the band around the cutoff is a few percent of K, so |C| is about K plus a few percent:
10 layers x |C| x 512 B of mapped host reads a token per session (about 1.5 MB at K about 300), through BASIN's GPU-initiated mapped gather.
Validation that can fail: selections bit-identical to the FP32 kernel at every entry point (qsa_scores_parity extension, adversarial ties), Stage 0
whole-run overlap exactly 1.0, Stage 1 answers identical to the fp32 arm slot for slot, and the fallback count reported.

### Selective FP32 layers (jobs `20261211-210059-cr03d-s0`, `20261211-210059-cr03d-s1`; data `tools/crown/data/cr03_stage0_selective.json`, `cr03_stage0_floor.json`, `cr03_stage1_selective.json`)
Arm: `--indexer-repr e4m3 --indexer-fp32-layers 8,7,9` (QSA ordinals 8, 7, 9 = model layers 35, 31, 39, the three most divergent under e4m3). B/cell = (7 * 128 + 3 * 512) / 4 + 10 = 618.
An engine fix came first. The arm could not start on the engine screened above: in `20261211-192839-cr03c-s0` its server died with an illegal memory access during the prompt-path warm-up.
`20261211-200058-cr03-seldiag` (compute-sanitizer memcheck) showed `cudaMemset2DAsync` invalid argument in `qsa_state_zero` and an out-of-bounds write in `append_blocks<F32>`. The session's
shared arena interleaved every layer's pooled rows at the coded (128 B) row stride, so the FP32 layers overran it. Fix: basalt `ab134d641` (crown-idx). With FP32 layers listed, each state keeps its
pooled rows in its own range. The condition only adds `g_idx_fp32_mask == 0`, so the default and uniform formats are unchanged. The patch dirs were regenerated (`indexer` 7 patches; `indexer-dbg`,
`indexer-2179`, `indexer-2179t` rebased onto the fix) and the engines rebuilt:
- `basalt-crown-idx` `/nix/store/j2rqx7gfqdax0hywcx01l0yrl2dnabqj-basalt-qwen4-crown-idx-0.7.2`, `bin/basalt` sha256 `2b2f1137924be796ba1964e505e2f03ac37b05c8ee25e6b02d8278519a7f4b30`
- `basalt-crown-idx-tests` `/nix/store/iian5y62rzvl255fnn7fak8qqy439l4f-basalt-qwen4-crown-idx-tests-0.7.2` (check phase: `100% tests passed out of 133`)
- `basalt-crown-idx-dbg` `/nix/store/i1f82n088chf586dgy7x4m284sscr2pb-basalt-qwen4-crown-idx-dbg-0.7.2`, sha256 `002fe6018e749dc596095e974ab41c3078bcb36d9563834e0462c2d7a679ba42`
- `basalt-crown-idx-2179` `/nix/store/jdzzsh59bn408s6ws71hipbvsbkhcsqr-basalt-qwen4-crown-idx-2179-0.7.2` (built, rc 0; no GPU job re-run, it is not integrated)
On this build: `cr03d-tests` pass (full lifecycle and parity suite), `cr03d-eq` pass (no flag and `--indexer-fp8` hashes equal the base `78682505`), `cr03d-seldiag` pass
(the selective arm boots on the release and dbg engines; under memcheck the one reported item is the "selective device code recompilation" API warning, not a memory error).
Stage 0 (two reps per arm). `cr03d-s0` is `unsuccessful` because its grader mis-split the `8,7,9` list (harness defect, fixed in `cr03_selmatch.py`). The clean rerun with the fixed grader,
`20261211-233041-cr03e-s0` (dbg engine `002fe601`), is the evidence for the table: gpuq state `succeeded`, verdict `pass`, 24 of 24 planned runs graded with no problem, each carrying its arm's own banner
(`indexer-fp8`; `indexer-repr=e4m3 indexer-fp32-layers=8,7,9`) and the trace files; grade in `tools/crown/data/cr03_stage0_cr03e_grade.json`. Its `stage0_rep0.json`, `stage0_rep1.json` and `floor_rep1.json` are
byte-identical (sha256 `e79a2d11`, `6587cbf2`, `b083200d`) to `cr03d-s0`'s and to the checked-in `cr03_stage0_selective.json` and `cr03_stage0_floor.json`, so the numbers below are the same in both jobs.
| arm | whole-run mean overlap | lowest task mean | first-layer overlap |
|---|---:|---:|---:|
| e4m3 | 0.8663 | 0.8330 | 0.9796 |
| selective (8,7,9) | 0.8669 | 0.8335 | 0.9796 |
| fp32 rep 1 vs fp32 rep 0 (noise floor) | 1.0000 | 1.0000 | 1.0000 |
The FP32-vs-FP32 repeat gives overlap exactly 1.0 over 2360 layer-rows with zero changed blocks. The traced server is deterministic, so every arm's divergence in Stage 0 comes from the key format, not from run-to-run noise.
Keeping the three most divergent layers FP32 does not move the whole-run overlap (0.8669 vs 0.8663), because the first coded layer (layer 3) still flips selections and the cascade follows.
Stage 1 (`cr03d-s1`, succeeded, `pass`, `harness_ok` true; the same 170 prompts, 510 slots):
| arm | B/cell | ok of 510 | Wilson 95% | FP32-only | arm-only | McNemar p | prompt-level FP32-only / arm-only, p |
|---|---:|---:|---|---:|---:|---:|---|
| fp32 | 1290 | 498 | 0.959-0.987 | | | | |
| e4m3 | 330 | 489 | 0.938-0.973 | 12 | 3 | 0.035 | 11 / 3, 0.057 |
| selective (8,7,9) | 618 | 491 | 0.943-0.976 | 12 | 5 | 0.14 | 10 / 4, 0.18 |
fp32 and e4m3 reproduce the wave A counts exactly (498, 489) on the rebuilt engine. Selective against e4m3: 10 arm-only, 8 e4m3-only, p 0.81. Selective fails (a) (0.867) and (b) (margin 7).
### Stage 1 wave B (job `20261211-124341-cr03b-s1b`, succeeded, `pass`, `harness_ok` true; data `tools/crown/data/cr03_stage1b.json`)
Same prompts and engine as wave A. The fp32 arm ran again and scored 498 of 510 again (234/177/87 by context), so the engine gives the same answers across jobs.
| arm | B/cell | ok of 510 | Wilson 95% | FP32-only | arm-only | margin | McNemar p | prompt-level FP32-only / arm-only, p |
|---|---:|---:|---|---:|---:|---:|---:|---|
| i8r | 340 | 493 | 0.947-0.979 | 13 | 8 | 5 | 0.38 | 9 / 6, 0.61 |
| i8g4 | 370 | 491 | 0.943-0.976 | 14 | 7 | 7 | 0.19 | 11 / 6, 0.33 |
| bf16 | 650 | 485 | 0.929-0.967 | 17 | 4 | 13 | 0.0072 | 16 / 4, 0.012 |
Every wave-B arm also fails (b) (margins 5, 7, 13). The decision stands: no representation qualifies, and the default stays FP32.

### Lifecycle smoke (job `20261211-080749-cr03b-boot`, succeeded, `pass`)
Every format booted resident, tiered (`--kv-resident`) and elastic (6 sessions at 262,144). Each run's engine log shows `indexer-repr NAME: pooled key row N B (FP32 512 B)`
with N = 128/132/136/144/160/132/144/256/256 for e4m3/e4m3r/e4m3g2/e4m3g4/e4m3g8/i8r/i8g4/f16/bf16. These are the formula's row bytes, so the measured
B/cell (10 * N / 4 + 10) equals the table above. No answer was garbage or missing: every miss was a near-duplicate decoy, which fp32 also picks.

### Cross-FEAT integration check (2026-12-11, after FEAT-003)
- Build: `sched.py build .worktrees/crown-idx basalt-crown-idx basalt-crown-idx-tests basalt-crown-idx-2179` (flake worktree `fe2b79a`, basalt `crown-idx` 708e3c18a,
  `crown-idx-2179` 598a70732; both pre-rebase, superseded by the identities in "Current identities" below). All three evaluate to the store paths above and build with rc 0 (gremlin-4, gremlin-3, gremlin-2). Rooting the two engine outputs was refused
  by the Gremlins' GC-root limits (`MAX_ROOTS=40`, `MAX_GB=60`), which is not a build failure.
- CPU ctest from the `basalt-crown-idx-tests` check phase (`nix log` of `ijc6pb5b...-tests.drv`): `100% tests passed out of 133`.
- Every job id in the table below was read again with `gpuq status` and its `verdict` file on esnixi: all 13 states and verdicts match the table, and so does the
  LV-05 control `20261210-064733-lv05-ctx-think3` (succeeded, `pass`).
- No flag, and `--indexer-fp8`: `cr03b-eq` gated on `bin/basalt` sha256 of `s01d2vwn` (`5614a980`) and the base `2811dn1j` (`78682505`). The current
  `basalt-crown-idx` derivation still yields `s01d2vwn`, and the #2179 dirs are not in `crownIdx`, so that result covers the current default build.
- Build reproducibility: gremlin-1 and gremlin-4 hold a different `bin/basalt` under `s01d2vwn` (sha256 `52702286`, narHash `1n161y07...` vs `0s1wqxpc...`
  on esnixi, gremlin-2 and gremlin-3). gremlin-2 and gremlin-4 hold one under the base `2811dn1j` (sha256 `a5039e37`). Same file size; `cmp` finds 4 and 3
  differing bytes, every one inside an nvcc host-stub symbol name `_GLOBAL__sub_I_tmpxft_<pid>_..._gemm/hc_fused/cvec/hc_fp8_mix.cudafe1.cpp`.
  Code and data are identical. The esnixi copies, which every gpuq job above ran and gated on, are the evidence-bound identities. The 2179 (`025d8c8e`) and dbg
  (`cc5b7ef2`) binaries agree on every node that holds them. Not done here: adding the divergent copies to `tools/infra/quarantine.tsv`.

### Current identities (after fix `ab134d641` and the patch-dir rebase)
Basalt branches (repo `basalt-up`): `crown-idx` `ab134d641` (7 commits on 836ce585), `crown-idx-dbg` `b912833c7` (2 trace commits on `ab134d641`), `crown-idx-2179` `eabc57970`
(3 commits on `ab134d641`), `crown-idx-2179t` `3c8019aaf` (1 commit on `ab134d641`). The `.worktrees/crown-idx` patch dirs are regenerated from them (flake commits `9dcebd8`, `cc3407c`,
`be9fb89`, `f9ae443`): `indexer` 7 patches, `indexer-dbg` 2, `indexer-2179` 3, `indexer-2179t` 1, and each patch has the same `git patch-id --stable` as its branch commit.
Engines: `basalt-crown-idx` `/nix/store/j2rqx7gfqdax0hywcx01l0yrl2dnabqj-basalt-qwen4-crown-idx-0.7.2` sha256 `2b2f1137924be796ba1964e505e2f03ac37b05c8ee25e6b02d8278519a7f4b30`, `basalt-crown-idx-dbg` `/nix/store/i1f82n088chf586dgy7x4m284sscr2pb-basalt-qwen4-crown-idx-dbg-0.7.2` sha256 `002fe6018e749dc596095e974ab41c3078bcb36d9563834e0462c2d7a679ba42`,
`basalt-crown-idx-2179` `jdzzsh59...` (compiled only). The `cr03d` and `cr03e` jobs ran the `2b2f1137` and `002fe601` engines; the `cr03b` and #2179 jobs ran the earlier engines named in their sections.
All 22 job ids in the table below and the LV-05 control `20261210-064733-lv05-ctx-think3` were read again on esnixi on 2026-12-12 (`state` and `verdict` files): every state and verdict matches the table; no job is queued or running.

## gpuq jobs used
| job | state | verdict | note |
|---|---|---|---|
| 20261211-054217-cr03-tests | unsuccessful | fail | bf16 denormal spare-row recode; fixed in 708e3c18a |
| 20261211-054217-cr03-eq | unsuccessful | fail | harness: argparse took `--extra ""` as an option; fixed (`--extra=`) |
| 20261211-054626-cr03-boot | unsuccessful | fail | harness: the engine line is in engine.log, and decoy misses were counted as faults; fixed |
| 20261211-061509-cr03-s0 | blocked | - | prerequisite cr03-tests unsuccessful; replaced by cr03b-s0 |
| 20261211-061518-cr03-s1a | blocked | - | prerequisite cr03-tests unsuccessful; replaced by cr03b-s1a |
| 20261211-080704-cr03b-tests | succeeded | pass | engine 5614a980 |
| 20261211-080704-cr03b-eq | succeeded | pass | default and `--indexer-fp8` hashes equal the base |
| 20261211-080704-cr03b-s0 | succeeded | pass | Stage 0 |
| 20261211-080704-cr03b-s1a | succeeded | pass | Stage 1 wave A |
| 20261211-080749-cr03b-boot | succeeded | pass | resident / tiered / elastic boots |
| 20261211-124341-cr03b-s1b | succeeded | pass | Stage 1 wave B |
| 20261211-182930-cr03-2179 | unsuccessful | fail | #2179 parity and decode A/B. Part verdicts re-read: hash pass, parity pass, ab pass, bench fail. The bench grader's line regex missed the program's `keys warm :` spacing (harness defect, fixed in `cr03_2179_bench.py`). The fixed grader on this job's own bench logs gives `harness_ok` true, so with that re-grade every part passes |
| 20261211-184625-cr03-2179-bench | succeeded | pass | #2179 kernel bench re-run and re-grade (`harness_ok` true, `gate` false) |
| 20261211-192839-cr03c-s0 | unsuccessful | fail | selective arm could not start (engine defect, fixed in `ab134d641`) |
| 20261211-192839-cr03c-s1 | failed | - | rc 143: stopped after 99 s because its selective arm could not start; its server escaped cleanup (fixed: generated jobs now kill processes by `GPUQ_JOB`) |
| 20261211-200058-cr03-seldiag | succeeded | pass | diagnostic boots and memcheck on the old engine: the selective and one-FP32-layer arms exit, e4m3 alone boots |
| 20261211-210059-cr03d-tests | succeeded | pass | lifecycle and parity suite on the fixed engine `2b2f1137` |
| 20261211-210059-cr03d-eq | succeeded | pass | no flag and `--indexer-fp8` hashes equal the base on the fixed engine |
| 20261211-210059-cr03d-seldiag | succeeded | pass | every selective boot loads on the fixed engines; memcheck shows no memory error |
| 20261211-210059-cr03d-s0 | unsuccessful | fail | Stage 0 selective and FP32 noise floor; the grader mis-split `8,7,9` (harness defect, fixed); re-graded `pass` on the job's own run tree |
| 20261211-210059-cr03d-s1 | succeeded | pass | Stage 1 selective (`harness_ok` true) |
| 20261211-233041-cr03e-s0 | succeeded | pass | clean Stage 0 rerun with the fixed grader (selective arm and FP32 noise floor); comparison files byte-identical to cr03d-s0's |

## #2179 (butterfly indexer): evaluated, not integrated
Plan item 12 compares #2179 with the winning representation. There is none, so the comparison is against the representation CROWN keeps, FP32 keys. #2179 changes only the
FP32 launch, so FP32 is the only format it can speed up. A coded key format (`pooled_fp8 != nullptr`) keeps the existing `block_scores_rg_kernel`; no cp.async stage of a coded row
was written because no coded row is the winner.

**Head.** `jesdga95/basalt#2179` head `b613f886f396378b7d8ddb032655f76998116ad5`, fetched from `patch-diff.githubusercontent.com/raw/jesdga95/basalt/pull/2179.patch` on 2026-12-11. It equals the
researched head, so it did not move. One commit, two files, 166 insertions and 66 deletions. `qsa_select.cu`: `block_scores_rg_kernel` reduces the NQ queries' 4 NQ values in one transposed xor butterfly with
no per-query branch, the two-row launch (windows of 5 to 8 rows) keeps four key rows in flight a lane through shared memory with cp.async, and `heads_score` is replaced. `qsa_scores_parity.cpp`: a width-invariance check and bench rows for 1 to 8 queries at 65K, 129K and 223K cells.

**Port.** The diff does not apply to crown-idx (a different base, and crown-idx templates the readers on the key format), so it was ported by hand onto basalt branch `crown-idx-2179`, first on `crown-idx` 708e3c18a.
`block_scores_bf_kernel<NQ, D>` is #2179's kernel for FP32 keys. The test change was commit `7e5218f83` (branch `crown-idx-2179t`, which is also the A/B baseline: same test, unported kernel). The kernel was `3784d1c67`;
`598a70732` repaired a corrupted line in it (the first Gremlin build failed at `XorTree`, no GPU job used that build). Every GPU result in this section ran on those pre-rebase builds.
After fix `ab134d641` both branches were rebased onto it: `crown-idx-2179t` is now `3c8019aaf` (test), and `crown-idx-2179` is `6a3045b59` (test), `e46bd4ce0` (kernel), `eabc57970` (repair).
Each rebased commit has the same `git patch-id --stable` as its pre-rebase commit (test `672c9d8b`, kernel `cbedd359`, repair `6aebe854`), so the only code difference is `ab134d641` itself.
That commit changes one condition in `qsa_state_init` (`pooled_rows` also requires `g_idx_fp32_mask == 0`), which is false only with `--indexer-fp32-layers`. The parity, bench and A/B runs here use FP32 keys and no FP32-layer list, so they take the same path on the rebased build.
The rebased `basalt-crown-idx-2179` (`jdzzsh59...`) was only compiled; no GPU job re-ran on it. #2179 is not integrated, so no re-run was made. The test extends #2179's check to both strides (own and 10 layers interleaved), the 65K, 129K and 223K cells, and compares the selection.
Flake attrs `basalt-crown-idx-2179`, `-2179-tests`, `-2179t-tests` (patch dirs `patches/crown/indexer-2179`, `indexer-2179t`) are opt-in and are not part of `crownIdx`, so `basalt-crown-idx` and the dir CR-02 consumes are unchanged.
Engines the jobs in this section ran (pre-rebase):
- `basalt-crown-idx-2179` `/nix/store/99qx3yk400b1fs4jm5rg0dwrn802m8i2-basalt-qwen4-crown-idx-2179-0.7.2`, `bin/basalt` sha256 `025d8c8e0539335873ed899dd845b09ac23449ee948204f98ce1ee20a32edc49`
- `basalt-crown-idx-2179-tests` `/nix/store/pj6n6y1f027kfaf1xjb0ihmx16pahma9-basalt-qwen4-crown-idx-2179-tests-0.7.2` (ctest passed in the check phase)
- `basalt-crown-idx-2179t-tests` `/nix/store/ji5b7v6npl14zy2vs69hygx2mi5jraxq-basalt-qwen4-crown-idx-2179t-tests-0.7.2`
- baseline engine `basalt-crown-idx` `/nix/store/s01d2vwnk7cj9sbi8fv9l87fyrvb1593-basalt-qwen4-crown-idx-0.7.2`, sha256 `5614a9803214aa3c2c7cfc292ea5cd09cea27ac147c6a17f1c665ef889b88555`

**Gates (i) and (ii), equivalence: pass** (`20261211-182930-cr03-2179`, `qsa_scores_parity`, from both the ported and the unported test binary). That job's verdict is `fail`, so its parts were re-read on esnixi (2026-12-11, read-only): `hash.verdict` pass, `parity.verdict` pass, `ab.verdict` pass, `bench.verdict` fail. Both parity binaries exited 0, printed the width-invariance line below and `qsa_scores_parity: OK`, had 0 `FAIL`/`DIFFERS` lines and 9 coded-format bitwise lines. The fixed bench grader (`cr03_2179_bench.py`, sha256 `c71fa27a`, the same file on esnixi and in `tools/crown/`) run on this job's own four bench logs gives `harness_ok` true and `gate` false (cold-key geomeans 0.932 at 129K and 0.925 at 223K, 10-layer stride). With the bench part re-graded every part is pass, so the job's only failure was the bench grader's regex; its parity and A/B results stand. The program's own line:
`width invariance, windows 1..8, strides ID and 10 ID, 65K/129K/223K cells: 264 score comparisons bitwise; selection from them vs the reference scores 144 / 144 identical  ok`.
Each window's scores are compared with `memcmp` against the reference kernel (`block_scores_kernel`) and each row against the row alone. The selection compares `qsa_block_topk` on those scores with `qsa_block_topk` on the reference scores
at the 65K and 129K cells only (the 223K cell is scored, not selected). The nine coded-format checks and the top-k checks also passed (`qsa_scores_parity: OK`). The unported binary passes the same line, and the job's grader fails on any `DIFFERS` or `FAIL` line.

**Gate (iii), kernel time: fail with cold keys, pass with warm keys.** Microbench rows of `qsa_scores_parity` (100 iterations, ported against unported binary, two alternating runs each, median; job `20261211-184625-cr03-2179-bench`;
rows in `tools/crown/data/cr03_2179_bench_table.txt`, summary `cr03_2179_bench.json`). Geometric mean over windows of 1 to 8 rows of ported time divided by unported time:

| cells | stride | keys cold | keys warm |
|---|---|---:|---:|
| 129K | session (10x) | 0.935 | 0.780 |
| 129K | own (1x) | 0.915 | 0.793 |
| 223K | session (10x) | 0.927 | 0.745 |
| 223K | own (1x) | 0.904 | 0.736 |

The pre-declared reading is cold keys at the session stride (the serving condition, with other decode kernels between the indexer calls), at most 0.90 at both cells. It is 0.935 and 0.927.
At 223K, cold, session stride: windows of 1 to 4 rows are unchanged (0.99 to 1.00, 27.4 to 28.9 us), windows of 5 to 8 rows take 0.85 to 0.87 (35.1 to 37.0 us become 30.6 to 31.5 us). Warm keys give 0.62 to 0.99 a row.

**Gate (iii), decode tok/s at about 128K context: fail** (`20261211-182930-cr03-2179`, `tools/crown/cr03_decode_ab.py`, data `tools/crown/data/cr03_2179_ab.json`). One prompt of 130,602 tokens (the server's `usage.prompt_tokens`), 600 greedy tokens,
decode rate from the first to the last streamed content chunk, one server boot per arm per round, 3 rounds with the arms alternating, one warm-up request each:

| mode | baseline tok/s | #2179 tok/s | mean change | baseline spread | #2179 spread |
|---|---|---|---:|---:|---:|
| native (`--spec 0`) | 311.62, 313.68, 313.47 | 313.36, 313.88, 313.85 | +0.8 (0.25%) | 2.06 | 0.52 |
| DFlash2 depth 8 | 697.72, 695.62, 698.94 | 696.68, 699.73, 705.98 | +3.4 (0.5%) | 3.32 | 9.30 |

All twelve runs produced the same output hash `c1ca0169...`: the greedy output is identical across engines, and between native and DFlash2. Each gain is inside a repeat spread (native 0.8 against 2.06, DFlash2 3.4 against 9.3).
Native decode scores one row per call, which #2179 does not change (the bench: 0.99 to 1.00).

**Verdict: rejected, not integrated.** #2179 is bitwise equivalent to the unported kernel for FP32 keys and selects identically, and it is faster in the microbench for windows of 5 to 8 rows (cold 0.85 to 0.87, warm 0.62 to 0.79).
The cold-key gain stays under the 10% bar at both cells (6.5% and 7.3% less time over windows of 1 to 8 rows) and the decode throughput gain is smaller than the repeat spread in both modes. The branch `crown-idx-2179` and the opt-in attrs
stay as an evaluation build; the default stack, `basalt-crown-idx` and the CR-02 patch dir are unchanged. Not tested: a DFlash2 deployment at much longer contexts, where the indexer is a larger share of decode time. The 223K rows bound the gain there at 13 to 15% of the indexer kernel for windows of 5 to 8 rows.
