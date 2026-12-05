# HAWKEYE: indexer key cache inventory (before any storage-format change)

FIREBREAK Workstream 2, directive section 6. CPU only; nothing here was run on a GPU and no engine source was changed. The directive asks for an exhaustive list of the
indexer writers, readers, cache snapshots, restoration paths and serialization layouts **before** a storage-format change is attempted, so that a change does not touch
only the main writer and leave a snapshot path incompatible.

Evidence class: **source-derived** (eligibility and layout read from the sources of `work/upstream/basalt` at bd262913, engine UP, and `third_party/basalt` at 53aa09a6,
engine A). Nothing in this document is compiled-availability, runtime-dispatch or measured evidence. Every line below comes from `tools/wildfire/hawkeye_inventory.py`
(`results/wildfire/firebreak/hawkeye-inventory.json`); `tests/wildfire/test_hawkeye_inventory.py` regenerates it when `work/upstream` is present and fails on a difference,
on an unclassified site, and on a layout fact whose source pattern is gone.

## 1. What the cache is

The 10 QSA layers of the 40 carry an indexer (`docs/IDX_MTP_WORKSTREAMS.md` "Layout and allocation, from the source"; `docs/HAWKEYE_ALLOCATION.md`). Per layer and sequence:

| buffer | layout | role |
|---|---|---|
| `idx_pooled` | `(max_cells / idx_block + 2)` rows of `idx_dim = 128` float32 (512 B a row, 128 B a cell); one row per `idx_block = 4` cells; the last used row is the **spare** (a copy of `dead`) | the pooled keys the scoring kernels read |
| `idx_tail` | `(idx_block - 1) x idx_dim` floats = 1,536 B | the raw keys of the block being filled |
| `idx_dead` | `idx_dim` floats = 512 B, constant for the sequence | the spare slot's key; `pooled[n_bid]` holds it while a block is open |
| `idx_block_pos` | one int32 | rotary position of the last completed block |
| `idx_pooled_rows` | int64 | rows of `idx_pooled` (the drafter's ring state keeps 2) |

A row is written once per block, when the block completes (its fourth key arrives), into the row of the block's first cell, after the mean, the norm and the rotation. With a VMM KV arena (`--serve`, elastic) the pooled rows
are an arena array that pages with the K/V; otherwise a plain array. Every KV storage mode (FP16, Q8, Q4, rotated, hybrid, K8V5, host-streamed) shares the same FP32 `idx_pooled`:
the snapshot view of each mode ends with `st.idx_pooled` (`conversation_snapshot.cpp`, the `pools` helper).

## 2. Classification

Roles: **writer** (the append, commit and fused post kernels and their call sites), **reader** (scoring kernels and call sites), **binding** (pointer hand-off of the four buffers to a
kernel; the type of the pointer matters, the site does not compute), **snapshot** (copying the live state into a snapshot, a pair snapshot or a stored conversation blob),
**restoration** (zeroing on slot reuse, restoring from a snapshot, rolling back after a rejected window, rebuilding the spare row), **serialization** (blob and image layouts,
sizes and row counts), **allocation** (size formulas and carving). Comment-only lines are not sites (`comment_mentions` in the JSON). The classification is by rules on file, enclosing
function and line text; the enclosing function is found by a column-0 heuristic (a few functions of `decode/layer.cpp` have bodies folded onto long lines, and two lines are named by
override). A wrong attribution would show as a diff when the tool is rerun, it is not hidden.

## 3. Checklist: a storage-format change must touch these places

<!-- BEGIN GENERATED: hawkeye-checklist -->
A storage-format change of the indexer keys must touch these 108 places (296 code lines) in bd262913 (engine UP), plus 11 test files.

**allocation** (8)

| done | file | function | lines | what |
|---|---|---|---|---|
| [ ] | `include/basalt/models/qwen4exp/decode/layer.hpp` | `<declaration>` | 248, 250, 251, 252, 253 | state declaration |
| [ ] | `include/basalt/models/qwen4exp/decode/verify.hpp` | `<declaration>` | 492, 712 | declaration |
| [ ] | `src/models/qwen4exp/decode/layer.cpp` | `KvPlan (struct)` | 455 | size formula or carve |
| [ ] | `src/models/qwen4exp/decode/layer.cpp` | `kv_plan` | 461, 465 | size formula or carve |
| [ ] | `src/models/qwen4exp/decode/layer.cpp` | `qsa_state_bytes` | 510 | size formula or carve |
| [ ] | `src/models/qwen4exp/decode/layer.cpp` | `qsa_state_init` | 673, 724, 725, 726, 727, 728 | size formula or carve |
| [ ] | `src/models/qwen4exp/decode/layer.cpp` | `qsa_prompt_layout` | 929, 930, 931, 932, 933 | size formula or carve |
| [ ] | `src/models/qwen4exp/decode/verify/pipeline.cpp` | `Verifier::pair_snapshot_bytes` | 23 | pair snapshot size |

**writer** (20)

| done | file | function | lines | what |
|---|---|---|---|---|
| [ ] | `src/models/qwen4exp/decode/layer.cpp` | `qsa_layer` | 1214, 1215 | decode append call |
| [ ] | `src/models/qwen4exp/decode/verify/record_qsa.cpp` | `Verifier::WindowRecorder::qsa` | 70, 211, 212 | verify-window append |
| [ ] | `src/models/qwen4exp/kernels/native_qsa_indexer.cu` | `native_qsa_indexer_append` | 60, 62, 63, 64 | append or commit kernel |
| [ ] | `src/models/qwen4exp/kernels/native_qsa_indexer.cu` | `native_qsa_indexer_commit_layers` | 67, 69, 70, 71 | append or commit kernel |
| [ ] | `src/models/qwen4exp/kernels/native_qsa_indexer.cu` | `native_qsa_indexer_append_batch` | 81, 83, 84, 85 | append or commit kernel |
| [ ] | `src/models/qwen4exp/kernels/native_qsa_indexer_body.inc` | `append_one` | 19, 72, 74, 75 | append or commit kernel |
| [ ] | `src/models/qwen4exp/kernels/native_qsa_indexer_body.inc` | `append` | 81, 85 | append or commit kernel |
| [ ] | `src/models/qwen4exp/kernels/native_qsa_indexer_body.inc` | `commit_layers` | 95, 99, 100 | append or commit kernel |
| [ ] | `src/models/qwen4exp/kernels/native_qsa_indexer_body.inc` | `commit_seg` | 115, 121 | append or commit kernel |
| [ ] | `src/models/qwen4exp/kernels/native_qsa_indexer_body.inc` | `append_first` | 165, 186 | append or commit kernel |
| [ ] | `src/models/qwen4exp/kernels/native_qsa_indexer_body.inc` | `append_blocks` | 192, 217, 220, 221 | append or commit kernel |
| [ ] | `src/models/qwen4exp/kernels/native_qsa_indexer_body.inc` | `native_qsa_indexer_append` | 273, 274, 283, 292, 296 | append or commit kernel |
| [ ] | `src/models/qwen4exp/kernels/native_qsa_indexer_body.inc` | `native_qsa_indexer_commit_layers` | 301 | append or commit kernel |
| [ ] | `src/models/qwen4exp/kernels/native_qsa_indexer_body.inc` | `native_qsa_indexer_append_batch` | 339, 340, 353, 356, 364, 367 | append or commit kernel |
| [ ] | `src/models/qwen4exp/kernels/qsa.cu` | `indexer_key_append_kernel` | 159, 200, 221, 223, 226, 238 | reference append kernel |
| [ ] | `src/models/qwen4exp/kernels/qsa.cu` | `indexer_key_append` | 722, 723, 725, 726, 727, 728 (+3) | reference append kernel |
| [ ] | `src/models/qwen4exp/kernels/qsa_dec_fused_body.inc` | `indexer_append_row` | 95, 138, 140, 141 | append or commit kernel |
| [ ] | `src/models/qwen4exp/kernels/qsa_dec_fused_body.inc` | `kv_post_dev` | 289, 290, 296, 297 | append or commit kernel |
| [ ] | `src/models/qwen4exp/kernels/qsa_dec_fused_body.inc` | `kv_post_seg_kernel` | 352, 360 | append or commit kernel |
| [ ] | `src/models/qwen4exp/prefill/qsa.cpp` | `Prefill::Run::Chunk::qsa` | 88, 92 | prefill append |

**binding** (18)

| done | file | function | lines | what |
|---|---|---|---|---|
| [ ] | `include/basalt/models/qwen4exp/kernels/native_qsa_indexer.hpp` | `native_qsa_indexer_append_batch` | 35, 36, 46, 48, 49 | kernel interface declaration |
| [ ] | `include/basalt/models/qwen4exp/kernels/native_qsa_indexer.hpp` | `native_qsa_indexer_commit_layers` | 60 | kernel interface declaration |
| [ ] | `include/basalt/models/qwen4exp/kernels/native_qsa_indexer.hpp` | `native_qsa_indexer_append` | 64, 66 | kernel interface declaration |
| [ ] | `include/basalt/models/qwen4exp/kernels/qsa.hpp` | `kv_gather` | 212, 215, 216 | kernel interface declaration |
| [ ] | `include/basalt/models/qwen4exp/kernels/qsa.hpp` | `indexer_key_append` | 244, 245 | kernel interface declaration |
| [ ] | `include/basalt/models/qwen4exp/kernels/qsa.hpp` | `qsa_index` | 262 | kernel interface declaration |
| [ ] | `include/basalt/models/qwen4exp/kernels/qsa.hpp` | `qsa_index_step` | 327 | kernel interface declaration |
| [ ] | `include/basalt/models/qwen4exp/kernels/qsa_dec_fused.hpp` | `<file scope>` | 39, 40, 41 | kernel interface declaration |
| [ ] | `include/basalt/models/qwen4exp/kernels/qsa_seg.hpp` | `<file scope>` | 47, 48, 49 | kernel interface declaration |
| [ ] | `include/basalt/models/qwen4exp/kernels/qsa_select.hpp` | `qsa_block_scores` | 27 | kernel interface declaration |
| [ ] | `include/basalt/models/qwen4exp/kernels/qsa_select.hpp` | `qsa_block_scores_wide` | 36 | kernel interface declaration |
| [ ] | `include/basalt/models/qwen4exp/kernels/qsa_select.hpp` | `qsa_block_scores_tc` | 41 | kernel interface declaration |
| [ ] | `include/basalt/models/qwen4exp/kernels/qsa_select.hpp` | `qsa_two_pass_keys` | 71 | kernel interface declaration |
| [ ] | `include/basalt/models/qwen4exp/kernels/qsa_select.hpp` | `qsa_block_scores_two_pass` | 73 | kernel interface declaration |
| [ ] | `src/models/qwen4exp/decode/layer.cpp` | `<using-declaration>` | 432 | type alias |
| [ ] | `src/models/qwen4exp/decode/verify/batch_sessions.cpp` | `Verifier::init_slots` | 123, 124, 125 | per-slot buffers for the batched kernels |
| [ ] | `src/models/qwen4exp/decode/verify/lifecycle.cpp` | `Verifier::init` | 248 | per-slot buffers for the batched kernels |
| [ ] | `src/models/qwen4exp/kernels/qsa_dec_fused_body.inc` | `take_slot` | 340 | per-slot buffers |

**reader** (26)

| done | file | function | lines | what |
|---|---|---|---|---|
| [ ] | `src/models/qwen4exp/decode/layer.cpp` | `qsa_layer` | 1237 | decode scoring call |
| [ ] | `src/models/qwen4exp/decode/verify/record_qsa.cpp` | `Verifier::WindowRecorder::qsa` | 284 | verify-window scoring call |
| [ ] | `src/models/qwen4exp/kernels/qsa.cu` | `qsa_index_kernel` | 250, 270 | reference scoring kernel |
| [ ] | `src/models/qwen4exp/kernels/qsa.cu` | `qsa_index_step` | 609, 618 | reference scoring kernel |
| [ ] | `src/models/qwen4exp/kernels/qsa.cu` | `qsa_index` | 741, 754 | reference scoring kernel |
| [ ] | `src/models/qwen4exp/kernels/qsa_select.cu` | `block_scores_kernel` | 33, 44 | scoring kernel |
| [ ] | `src/models/qwen4exp/kernels/qsa_select.cu` | `block_scores_tc_kernel` | 184, 216 | scoring kernel |
| [ ] | `src/models/qwen4exp/kernels/qsa_select.cu` | `block_scores_seg_kernel` | 600 | scoring kernel |
| [ ] | `src/models/qwen4exp/kernels/qsa_select.cu` | `block_scores_rg_kernel` | 658, 689, 704 | scoring kernel |
| [ ] | `src/models/qwen4exp/kernels/qsa_select.cu` | `qsa_block_scores` | 1018, 1023, 1027, 1044, 1047, 1052 (+4) | scoring kernel |
| [ ] | `src/models/qwen4exp/kernels/qsa_select.cu` | `tc_device_ok` | 1105 | scoring kernel |
| [ ] | `src/models/qwen4exp/kernels/qsa_select.cu` | `qsa_block_scores_tc` | 1117, 1126, 1130 | scoring kernel |
| [ ] | `src/models/qwen4exp/kernels/qsa_select.cu` | `tp_keys_stage` | 1291, 1296 | scoring kernel |
| [ ] | `src/models/qwen4exp/kernels/qsa_select.cu` | `tp_keys_kernel` | 1318, 1320 | scoring kernel |
| [ ] | `src/models/qwen4exp/kernels/qsa_select.cu` | `tp_score1_stage` | 1327, 1361 | scoring kernel |
| [ ] | `src/models/qwen4exp/kernels/qsa_select.cu` | `tp_score1_kernel` | 1398, 1403 | scoring kernel |
| [ ] | `src/models/qwen4exp/kernels/qsa_select.cu` | `tp_rescore_stage` | 1644, 1663 | scoring kernel |
| [ ] | `src/models/qwen4exp/kernels/qsa_select.cu` | `tp_rescore_kernel` | 1708, 1713 | scoring kernel |
| [ ] | `src/models/qwen4exp/kernels/qsa_select.cu` | `tp_full_stage` | 1720, 1752 | scoring kernel |
| [ ] | `src/models/qwen4exp/kernels/qsa_select.cu` | `tp_full_kernel` | 1807, 1812 | scoring kernel |
| [ ] | `src/models/qwen4exp/kernels/qsa_select.cu` | `qsa_two_pass_keys` | 1923, 1930, 1932 | scoring kernel |
| [ ] | `src/models/qwen4exp/kernels/qsa_select.cu` | `qsa_block_scores_two_pass` | 1936, 1956, 1961, 1964, 1969 | scoring kernel |
| [ ] | `src/models/qwen4exp/kernels/qsa_select_wide.cu` | `block_scores_wide_kernel` | 38, 49 | scoring kernel |
| [ ] | `src/models/qwen4exp/kernels/qsa_select_wide.cu` | `block_scores_seg_wide_kernel` | 69 | scoring kernel |
| [ ] | `src/models/qwen4exp/kernels/qsa_select_wide.cu` | `qsa_block_scores_wide` | 79, 83, 88, 90 | scoring kernel |
| [ ] | `src/models/qwen4exp/prefill/qsa.cpp` | `Prefill::Run::Chunk::qsa` | 117, 126, 130, 133, 156 | prefill scoring call |

**snapshot** (8)

| done | file | function | lines | what |
|---|---|---|---|---|
| [ ] | `src/core/conversation_store.cpp` | `ConversationStore::write_job` | 1382, 1393, 1394, 1395, 1398, 1452 (+2) | write conversation blobs (RAM and file cache) |
| [ ] | `src/models/qwen4exp/conversation/conversation_snapshot.cpp` | `conversation_kv_capture_bytes` | 192, 193 | KV image capture |
| [ ] | `src/models/qwen4exp/conversation/conversation_snapshot.cpp` | `conversation_kv_save` | 227, 228, 230, 231, 235 | KV image capture |
| [ ] | `src/models/qwen4exp/conversation/conversation_state.cpp` | `conversation_checkpoint_save_layers` | 214, 225, 226, 227 | tail, dead, block_pos regions |
| [ ] | `src/models/qwen4exp/conversation/conversation_state.cpp` | `conversation_snapshot_bytes` | 270 | tail, dead, block_pos regions |
| [ ] | `src/models/qwen4exp/decode/layer.cpp` | `qsa_state_copy_cells` | 1013, 1014, 1016, 1017 | state copy between sequences |
| [ ] | `src/models/qwen4exp/serve/qfn_slots.cpp` | `QfnEngine::running_bytes` | 153 | slot running-state regions |
| [ ] | `src/models/qwen4exp/serve/qfn_slots.cpp` | `QfnEngine::slot_running_state` | 184, 185, 186 | slot running-state regions |

**restoration** (14)

| done | file | function | lines | what |
|---|---|---|---|---|
| [ ] | `src/core/conversation_store.cpp` | `ConversationStore::load_bytes` | 772 | read conversation blobs |
| [ ] | `src/core/conversation_store.cpp` | `ConversationStore::load` | 847, 857, 858, 859, 861, 862 (+8) | read conversation blobs |
| [ ] | `src/models/qwen4exp/conversation/conversation_snapshot.cpp` | `valid` | 107 | KV image restore or check |
| [ ] | `src/models/qwen4exp/conversation/conversation_snapshot.cpp` | `conversation_kv_validate` | 254, 255, 257, 258 | KV image restore or check |
| [ ] | `src/models/qwen4exp/conversation/conversation_snapshot.cpp` | `conversation_kv_restore` | 295 | KV image restore or check |
| [ ] | `src/models/qwen4exp/conversation/conversation_snapshot.cpp` | `conversation_kv_copy` | 313, 314, 321 | KV image restore or check |
| [ ] | `src/models/qwen4exp/conversation/conversation_snapshot.cpp` | `conversation_kv_verify` | 356 | KV image restore or check |
| [ ] | `src/models/qwen4exp/conversation/conversation_state.cpp` | `conversation_checkpoint_validate` | 150 | conversation state restore |
| [ ] | `src/models/qwen4exp/conversation/conversation_state.cpp` | `conversation_checkpoint_restore` | 244 | conversation state restore |
| [ ] | `src/models/qwen4exp/decode/layer.cpp` | `qsa_state_zero` | 868, 869, 871, 872, 873 | slot reuse reset |
| [ ] | `src/models/qwen4exp/decode/verify/commit.cpp` | `Verifier::capture_commit` | 132, 134, 137 | commit after accept (re-append kept rows) |
| [ ] | `src/models/qwen4exp/decode/verify/pipeline.cpp` | `Verifier::pl_qsa_copy` | 95, 97, 108, 109 | pair snapshot save or restore (rollback) |
| [ ] | `src/models/qwen4exp/decode/verify/record_qsa.cpp` | `Verifier::WindowRecorder::qsa` | 71, 188 | tail snapshot before a window |
| [ ] | `src/models/qwen4exp/serve/qfn_slots.cpp` | `QfnEngine::slot_running_restored` | 211 | rebuild spare pooled row |

**serialization** (14)

| done | file | function | lines | what |
|---|---|---|---|---|
| [ ] | `include/basalt/core/conversation_cache.hpp` | `<declaration>` | 256, 257, 259 | store or blob layout |
| [ ] | `include/basalt/core/conversation_store.hpp` | `<declaration>` | 43, 123 | store or blob layout |
| [ ] | `include/basalt/model/adapter.hpp` | `<declaration>` | 340 | store or blob layout |
| [ ] | `include/basalt/models/qwen4exp/decode/conversation_snapshot.hpp` | `<declaration>` | 40 | snapshot image layout |
| [ ] | `src/models/qwen4exp/conversation/conversation_snapshot.cpp` | `<file scope>` | 17, 18 | snapshot image layout |
| [ ] | `src/models/qwen4exp/conversation/conversation_snapshot.cpp` | `layout` | 42, 54, 61, 66 | snapshot image layout |
| [ ] | `src/models/qwen4exp/conversation/conversation_snapshot.cpp` | `pools` | 92, 94, 96, 99, 100 | snapshot image layout |
| [ ] | `src/models/qwen4exp/conversation/conversation_state.cpp` | `geometry_key` | 17 | state size and segment layout |
| [ ] | `src/models/qwen4exp/conversation/conversation_state.cpp` | `checkpoint_targets` | 65, 67, 68 | state size and segment layout |
| [ ] | `src/models/qwen4exp/conversation/conversation_state.cpp` | `conversation_state_sizes` | 119, 120, 122, 126 | state size and segment layout |
| [ ] | `src/models/qwen4exp/conversation/conversation_state.cpp` | `state_segments` | 167, 168, 169 | state size and segment layout |
| [ ] | `src/models/qwen4exp/conversation/conversation_state.cpp` | `size_parts` | 177 | state size and segment layout |
| [ ] | `src/models/qwen4exp/conversation/conversation_state.cpp` | `conversation_checkpoint_bytes` | 186 | state size and segment layout |
| [ ] | `src/models/qwen4exp/serve/qfn_session.hpp` | `<declaration>` | 53 | store or blob layout |

**tests that encode the current layout**

- [ ] `tests/core/checkpoint_transfer_test.cpp`
- [ ] `tests/core/conversation_snapshot_test.cpp`
- [ ] `tests/core/conversation_store_test.cpp`
- [ ] `tests/core/conversation_validation_test.cpp`
- [ ] `tests/core/prompt_split_state_test.cpp`
- [ ] `tests/models/qwen4exp/kernels/dec_commit_parity.cpp`
- [ ] `tests/models/qwen4exp/kernels/qsa_dec_fused_parity.cpp`
- [ ] `tests/models/qwen4exp/kernels/qsa_parity.cpp`
- [ ] `tests/models/qwen4exp/kernels/qsa_scores_parity.cpp`
- [ ] `tests/models/qwen4exp/kernels/qsa_seg_parity.cpp`
- [ ] `tests/models/qwen4exp/kernels/qsa_two_pass_parity.cpp`
<!-- END GENERATED: hawkeye-checklist -->

## 4. What a main-writer-only change leaves incompatible

If only the append kernels (`native_qsa_indexer*`, `qsa_dec_fused*`, the reference `indexer_key_append`) wrote a new row type, these would read or copy bytes of the old type:

1. **Scoring**: every kernel in `qsa_select.cu`, `qsa_select_wide.cu`, the two-pass key-norm kernels (`tp_keys`) and the reference `qsa_index*` read `pooled + b * 128` as float4 or float. The tensor-core kernel splits each FP32 operand into TF32 hi and lo (3xTF32); a narrower row needs a different split or a convert in registers.
2. **The decode call sites** (`qsa_layer` in `decode/layer.cpp`), the verify window recorder (`record_qsa.cpp`), prefill (`prefill/qsa.cpp`) and the batched slot structs (`qsa_seg.hpp`, `qsa_dec_fused.hpp`) all pass `float*` pooled pointers.
3. **Snapshots and rollback**: `qsa_state_copy_cells` copies `(r1 - r0) * idx_dim * 4` bytes; the pair snapshot (`pipeline.cpp` `pl_qsa_copy`) copies `kPairRows * idx_dim` 32-bit words per layer; the word-copy list works in `int32` words, so a 1-byte or 4-bit row changes both the byte count and the copy granularity. `qsa_state_zero` zeroes `pooled_rows * idx_dim * 4` bytes.
4. **Conversation snapshots**: the image of a layer records `pooled_rows` and the live layer must match (`conversation_kv_validate`); the byte size of a layer in the image is computed from `idx_dim * 4`.
5. **The conversation store (RAM and file cache)**: blob kind 4 has row size `idx_dim * 4` and `rows = prefix / row_cells + 1`; `meta[5]`, `meta[6]` are the stored row count and `idx_dim`. A changed row type needs a format version bump and old files refused, otherwise a stored FP32 row is read as the new type. `disk_row_cells()` (`qfn_session.hpp`) returns `idx_block`.
6. **Sizing**: `kv_plan`, `qsa_state_bytes`, the prompt layout (`qsa_prompt_layout`), `Prefill` layout and sizes, `pair_snapshot_bytes`, and the allocation model of `docs/KV_ALLOCATION_MODEL.md` / `tools/wildfire/alloc_breakdown.py` (its tests fail on a one-byte difference, which is intended).
7. **The tests** in the last list of section 3 encode the FP32 layout.

Two facts that bound a change: the **tail and dead rows stay FP32** in the design of `docs/IDX_MTP_WORKSTREAMS.md` (2 KiB per layer; the `+1e9` tie break depends on `dead` being exact), so the snapshot of those regions need not change; and the **spare row** is written in two places (the append kernel, and `slot_running_restored` / `conversation_checkpoint_restore`, which copy `dead` into `pooled[row]`), both of which must write the new type.

## 5. The pin differs from upstream in a few sites

The same tool scans `third_party/basalt` (53aa09a6). Differences that matter if a change is applied to both: the append entry points have no `rope_pos_device` argument at the pin; the snapshot views at the pin have no K8V5 branch with the same shape; `prompt_split_state_test.cpp` lists regions with a 3-field instead of a 4-field initializer; `qfn_session.hpp` does not define `disk_row_cells` at the pin. The JSON carries both trees.

## 6. Status

* Inventory complete for the Qwen4 indexer cache (scan roots: `include/basalt/models/qwen4exp`, `src/models/qwen4exp`, `tests/models/qwen4exp`, `tests/core`, the conversation store, cache header and model adapter). Kernels of other models (deepseek41, ernie55, glm5next, hy4flash) have their own indexers and are not in scope.
* **No storage-format change has been made or started.** The profiles IDX-1..4 of `docs/IDX_MTP_WORKSTREAMS.md` remain designs; each needs its own engine candidate and authorization.
* Not established by this inventory (needs runtime evidence): which scoring kernel variant each shape dispatches to at runtime, and whether any path bypasses the sites listed (the scan is by symbol; a path that reaches the buffers through a raw offset without one of the listed names would be missed, which is why the test also checks the layout facts against the source).
