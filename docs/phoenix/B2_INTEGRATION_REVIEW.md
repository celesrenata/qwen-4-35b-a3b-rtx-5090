# PHOENIX B2: source-level integration review of the two batching candidates

Owner directive: FOXFIRE CONVERGENCE Part B2 (`.agents/tasks/foxfire-convergence/directive.md`). CPU only: no GPU, no engine run, no push, no authorization recorded. Tags: **[V]** reproduced from git or source in this task; **[C]** derived from [V]; **[H]** hypothesis; **[U]** unknown (needs a GPU run or the author).

Neither candidate is numerically qualified. Both compile (BATCH-A at the delta step, built compile-only; G1 at IGNITION), and compilation says nothing about bits, batch identity or speed. Every runtime statement below that is not marked [V] is a prediction from source to be tested in a later authorized window.

## 0. Decision, as the directive states it
- Baseline (B1, unchanged): upstream `a8c99e072946458da9744423202cb2d3795cefa9`, not advanced; fallback `7e84cb3512cb79fd0ea613a5f9fc2bedef914dae`. R0 `6dd4272a...` and R0D `7782d445...` packs unchanged (nothing here reads or writes a pack).
- **Primary: UP07-BATCH-A (BA), PR #1554 head `12188917f1fd661dd59e5cf9653580fc773e1998`.** Use first after baseline qualification.
- **Fallback and minimal-change comparison: IGNITION G1, PR #1445 head `bb0270b3072124695c035294e596919919582046`.** Use if correctness, compatibility or performance results justify it.
- The two are never combined: no series, flake output or tree contains both. #1494's prompt work (UP07-BATCH-B, BB) stays separate.
- The primary choice is not re-argued here. Where this review finds a defect or an open risk in #1554 it is listed under "Gates", not as a reason to change the order.

## 1. Exact upstream commits and artifact identity [V]
| | BA, PR #1554 | G1, PR #1445 |
|---|---|---|
| PR head | `12188917f1fd661dd59e5cf9653580fc773e1998` | `bb0270b3072124695c035294e596919919582046` |
| commits that carry the code | `d75951779600c5c5df7e1e6d051084f2b7d69428` (batch windows for rotated 4-bit K/V) then `12188917f1fd661dd59e5cf9653580fc773e1998` (tests) | `85bfcc797b4deca2caadc49c91e9c0fe2970cdc2`, then merge commit `bb0270b3...` (parents `85bfcc79...` and upstream 0.7.0 `a4c46abf8a0b1fc7850bba8bcd31e68de764b027`; message "both sides' new test targets kept") |
| merge-base with the pin | `c4beef52cc8b6f3e45e8ce0faedee0588e83eaf2` (49 pin commits later, all 12 touched files byte-identical in the pin) | `a4c46abf8a0b1fc7850bba8bcd31e68de764b027` (116 pin commits later) |
| how it reaches the pin | cherry-pick of the two commits, in order, onto `a8c99e07`: clean | **not** a clean cherry-pick: `85bfcc79` alone stops with a conflict in `CMakeLists.txt` (the test-target insertion context moved in 0.7.0..pin). The artifact is the net diff of the PR's own merge commit over the pin: `git merge-tree --write-tree a8c99e07 bb0270b3` gives tree `a0cbeda4ce9b05f010267bbd9fe84d5be7e9327e`, clean |
| local patch | `patches/basalt/0031-qwen4exp-batch-windows-rotated-4bit-kv-pr1554.patch` | `patches/basalt/0030-qwen4exp-nvfp4-batch-windows-pr1445.patch` |
| reproduced identity | `git diff a8c99e07 <cherry-pick head>` re-hashed in this task: SHA-256 `a61d341cfaee062b345af40eaae5e7b39ad115ff332067b69811d999820c07ac`, equal to the patch file | `git diff a8c99e07 a0cbeda4... -- . ':!docs'` re-hashed: SHA-256 `10a51c7832d24b4123af4775bc7f6dab2cac8c800dc6d59610a5b61d1536f7a5`, equal to the patch file (2 documentation files excluded: `docs/architecture/continuous.md`, `docs/models/qwen38-flash-next.md`) |
| size | 12 files, +214/-82 | 11 files, +272/-13 |
| author | vadimxpzl-gif (outside contributor) | Phillis |
The local cherry-pick commit ids (`b79bf5ae...` in the delta report; `29c0e7f0...` and `07d1b433...` in this task's scratch clone) depend on committer data and are informational. The patch SHA-256 is the identity.

## 2. Patch-number collision (0030) and how it was resolved
Both candidates had been given the number 0030 on separate branches (G1 in `phoenix`, BA in `phoenix-delta`). The file names differ, so git merged without a textual conflict, but two different patches would share one number in `patches/basalt`, and `series.up07-r0d-g1` and `series.up07-batch-a` would both read as "0030 plus the R0D set".

Resolution [V]:
- **G1 keeps 0030.** The nix derivation of every G1 output includes the patch's store path name, so renaming G1's patch would change the drvPaths of `basalt-up07-r0d-g1` and `-cpu-tests` (`kp3x22r9...`, `8kafasxy...`), which IGNITION recorded and must stay.
- **BA's patch is renumbered to 0031** (`git mv`, content byte-identical, SHA-256 `a61d341c...` unchanged). BA was never part of a recorded identity inside this repository (its flake outputs existed only in a scratch copy on gremlin-1, `UP07-BATCH-A-flake-outputs.diff`), so BA is the one that moves.
- **Consequence, stated plainly:** BA's drvPath changes. The delta report's compile-only build (`basalt-up07-batch-a` drv `2nwmsssd...`, bin sha `ff5222a9...`, store path `0skm5dnq...`) was built with the patch named `0030-...` and listed first in the series. Its recorded outputs stay as history; the repository's BA drvPaths are now `c7wvaqij...` (engine), `r9gljslp...` (cuda135), `gicvcqyy...` (cpu-tests), listed in `B3_INTEGRATION_RECORD.md`. The new drvs have not been built. Whether the compiled binary is byte-identical to the earlier build is [U] until it is rebuilt (the patch name and its position in the series should not reach the object code, but only a build shows it). Rebuild is a compile-only job.
- **BA's series order changed:** the batch patch is last in `series.up07-batch-a`, where G1's patch sits in `series.up07-r0d-g1` (the delta had it first). Reason: attribution (section 3). Patch application was replayed for the new order with `patch -p1` against a pristine `a8c99e07` tree: every hunk applied, with no fuzz and no offset message.
- `series.up07-r0d` itself is unchanged.

## 3. Attribution: the comparison differs by the intended implementation only [V]
1. **Series.** `series.up07-r0d-g1` and `series.up07-batch-a` (new order) list the same five R0D patches (0004, 0020, 0021, 0022, 0023) in the same order and then one batching patch. `diff` of the two lists is the one line. No other patch is present in either (0010, 0003, 0005, 0008 are not carried).
2. **Source, mechanical.** The two final source trees were built by applying each series with `patch -p1` to a clean `a8c99e07` tree. Compared with `diff -rq` (excluding `.git`), BA and G1 differ in exactly **17 files**, the union of the two PRs' code files: 6 touched by both, 6 only by #1554 (`qsa_dec_attn.hpp`, `mtp/forward.cpp`, `fwht256.cuh` (new), `qsa_dec_attn_body.inc`, `qsa_dec_attn.cu`, `qsa_seg_parity.cpp`), 5 only by #1445 (`CMakeLists.txt`, `flags.cpp`, `qsa_decode_attn_body.inc`, `qsa_decode_attn.cu`, `qsa_seg_q4_parity.cpp` (new)). No other file differs. So the local patches contribute identically to both.
3. **Each tree equals its independent reference.** BA's tree equals the tree of a clean cherry-pick of #1554's two commits plus the R0D patches; G1's tree equals the tree of the `git merge-tree` of #1445's head over the pin (documentation excluded) plus the R0D patches. `diff -rq` is empty in both cases. The local patch files therefore add nothing beyond the upstream change.
4. **Local patch interaction.** The R0D patches touch `CMakeLists.txt`, `load/decode.cpp`, `load/qfn_run.cpp`, `decode/verify/{batch_capture,batch_execution,capture,commit,execution,pipeline,sampling,lifecycle,record_layer}.cpp`, `serve/batch.cpp`, `serve/qfn_solo.cpp`, `program/serve/{batch_round,session_engine}.cpp` and new files. Only `CMakeLists.txt` is shared with a candidate (#1445's test target; 0020, 0022 and 0023 add other targets). Application showed no offset, so no hunk moved.
5. **Build parameters.** Both outputs come from the same `mk` call shape (`upstreamSrc07`, `version = "0.7.0"`, `jobs = fastJobs`), differing only in `pname` and the series. The cuda135 and cpu-tests variants have the same parameters as R0D's.
6. **Patch 0010.** Not carried by either series. 0010 (Four Over Six KV writer) edits `qsa_dec_fused_body.inc`, `qsa_dec_fused.cu`, `kv_q4.cu` and `kv_q4.hpp`: the NVFP4 writer that both candidates' batch windows reach through `take_slot` and the segment K/V post. Adding it to either series would change the writer under test and could not be attributed to the PR. `git apply --check` of 0010 succeeds on both final trees [V], so it can be added later as its own cell.
7. **Not attributable to the PR, and kept out of the comparison:** #1494 (separate, BB); the 0.7.1 and main kernel commits (pin not advanced); #1568's fix (already in the pin).
8. **What attribution cannot give.** The two PRs differ in more than the batch-admission decision (section 5): #1554 also changes solo and MTP rotated-cache merges, #1445 does not. A performance or identity difference between BA and G1 therefore reflects the whole implementation difference, which is the intended comparison, not only batching. A solo-path difference must be read against the R0D baseline cell, not only against the other candidate.

## 4. What each patch changes, side by side
| area | #1554 (BA) | #1445 (G1) |
|---|---|---|
| admission `kv_has_batch_kernels` | `int8`, `k8v5`, `q4_0`, `nvfp4` in any residency, `fp16` resident | `int8`, `k8v5`, `fp16` resident, and `q4_0`, `nvfp4` **only when `kv_resident == 0`** |
| `init_slots` guard | `kv_rot && !k8v5 && !q4` is allowed; `kv_hybrid` and `kv_mode > 1` still refused | `kv_rot && !k8v5 && !(q4 && kv_mode == 0)`: a streamed rotated 4-bit slot is refused |
| segment slot fields | `k_q4`, `v_q4`, `kv_fp4` added to `QsaSegSlot`; `pools()` and `take_slot` pass them | same fields, same use |
| segment attention kernel (batched window) | the existing `qsa_dec_attn_seg` (the v2 chunk and merge kernels) gets modes 5 (Q4_0) and 6 (NVFP4) | a new launcher `qsa_decode_attn_seg_q4` over the older `attn_chunk_kernel<4,true>` / `<2,true>` plus `attn_merge_kernel` |
| rotation back and the gate | in the merge: `fwht256_regs` (new `fwht256.cuh`), then the sigmoid gate, then the q8_1 rows, all in the merge kernel (`AttnArgs.rot`, `rotate_out`); merge shared memory +256 floats (1 KiB) in every mode | unchanged: the caller rotates back (`fwht256_inplace_cuda`) and `native_qsa_gate_apply` gates, as the pin's solo path does |
| solo window path | changed (section 5) | unchanged |
| MTP drafter | changed (section 5) | unchanged |
| query rotation | one `fwht256_inplace_cuda` launch over `T * NH` rows (was one launch per row) in both the window recorder and the MTP drafter | `qp.rot` extended to the batch case; rows go through the same fused prelude as INT8 |
| fused prelude for a batch window | the pin's `fused_q4` path (resident, mode 0) writes the segment K/V post; `fused_pre` stays off for q4 | `q4_batch` turns `fused_pre` on for q4 in a batch window and `qb` (multi-row GEMVs) with it |
| tests | `qsa_seg_parity` extended to modes 5 and 6; `kv_batch_test` | new `qsa_seg_q4_parity`, new CMake target; `kv_batch_test` |

## 5. Review by topic

### 5.1 Solo and MTP merge path changes
- **#1445: none.** Its record and admission changes are all reached through `v_.batch_rec_` (`q4_batch`) or `kv_has_batch_kernels`. The solo window recorder and the MTP drafter are unchanged by source reading [C]; the only other edits are a comment in `flags.cpp` and a new test target.
- **#1554: changed, and this is the largest open risk [C].** For a resident or streamed `q4_0` / `nvfp4` cache in a solo window, `gated_merge` was `!kv_rot && ...` (so false) and is now `!kv_hybrid && qsa_dec_attn_supported(...)`. The merge therefore now rotates each head back and gates in one kernel, where the pin ran the chunks and an ungated merge, then `fwht256_inplace_cuda`, then `native_qsa_gate_apply`. The un-rotation is `fwht256_regs` with the 1/16 scale applied on load, which the author states has the same butterflies and stage order as `fwht256_kernel`; the final arithmetic (merge division, then rotation, then sigmoid gate and q8_1 quantisation) is no longer split across kernels. Bitwise equality with the pin's solo NVFP4 result is [U]. The author's own KLD pair shows a non-zero paired delta (-0.000020 +/- 0.000446, contributor-reported on an RTX 5070 Ti), consistent with a solo path that is not bitwise, and the author attributes it to summation order.
- **MTP drafter under #1554:** the `!st_.kv_rot` guard on the fused gated attention is removed, so rotated pools take `qsa_dec_attn(..., rotate_out = st_.kv_rot)`. The drafter's proposals under NVFP4 can therefore change bit for bit, which moves acceptance. R0D's MTP references (312.7 and 474.7 tok/s, per the delta report) are the comparison.
- K8V5 (`kv_rot` true, `k8v5` pools) is unaffected: `kv_mode_of` returns -1 for K8V5 pools (no `k_q`, `k_pool` or `k_q4`), so `qsa_dec_attn_supported` is false and the old ungated route stays [C].

### 5.2 Batched NVFP4 eligibility
- Batch windows need `kv_has_batch_kernels` (decides `turns` in `serve/verify.cpp:181`, and window sizing in `load/cache_size.cpp:329`) and then `Verifier::init_slots`.
- With every expert and the KV resident (our R0/R0D configuration, `--kv nvfp4`, no `--kv-resident`): both candidates admit NVFP4 and Q4_0 to shared windows. The pin refuses (slots take turns).
- With `--kv nvfp4 --kv-resident N > 0` (a streamed rotated cache): **#1445 refuses cleanly and the slots take turns, as in the pin. #1554's `kv_has_batch_kernels` says yes, `turns` is false, and `init_slots` then reaches the pin's unchanged guard "a batch window's FP16 K/V must be resident (drop --kv-resident)"** because a q4 slot has neither `kv_int8` nor `kv_k8v5`. `serve/verify.cpp:188` logs `slots, stage 1: ...` and returns 1, so `basalt serve` would not start in that configuration. Fails closed, with a misleading message, and loses a configuration that works today [C from source, not run]. Whether the production configuration uses `--kv-resident` with NVFP4 is [U]; if it does not, this has no effect on the R0/R0D plan.
- Mixed formats in one server do not arise: one `--kv` per server.

### 5.3 Segmented attention
- **#1554** extends the existing `qsa_dec_attn_seg` (the v2 kernels the solo window path already uses for rotated pools through `qsa_dec_attn`). Batched and solo therefore run the same chunk kernel family for q4, and its parity test (`qsa_seg_parity`, now modes 5 and 6, random packed pools, S = 1, 2, 5, 8) compares the segment chain with per-slot `qsa_dec_attn` [V from the test source]. The contributor reports it bitwise on their GPU; not run here (GPU).
- **#1445** adds a separate `qsa_decode_attn_seg_q4` and `qsa_seg_q4_parity` proves it bitwise against `qsa_decode_attn_batch` run once per segment [V from the test source]. In the pin's solo window path a resident rotated cache uses `fused_q4`, (when `qsa_dec_fused_supported`) hence `chunk_attn`, hence **`qsa_dec_attn` (v2)**, not `qsa_decode_attn_batch` [V, `record_qsa.cpp` after the pin: `chunk_attn = gated_merge || (fused_q4 && qsa_dec_attn_supported(pools, s))`]. So G1's batched kernel is bitwise to a kernel that the solo path does not use for this pool, and whether `qsa_decode_attn_batch` and `qsa_dec_attn` agree bit for bit on modes 5 and 6 is [U]. Batch identity (a slot batched with others equals the same slot alone) is therefore not established by G1's parity test; it needs `batch_identity.py` on R0D.
- Both lean on the same slot table (`QsaSegTable`, per-row slot index), which already serves INT8 and K8V5.

### 5.4 GDN recurrent-state isolation
Neither patch touches any GDN file, state layout or commit path [V: no GDN path in either file list]. Both only add rotated-pool pointers (`k_q4`, `v_q4`, `kv_fp4`) to the per-slot QSA table. Isolation of each slot's recurrent state in a shared window is therefore the pin's (per-slot backing `4524b6c0...`, GDN verification `469f58d2...`, `3d7434bc...`), identical for INT8, K8V5 and the new modes, and not attributable to either PR [C]. It is not demonstrated for NVFP4 batches here. The test is batch identity at 2, 8, 16 and 64 slots on R0D with every expert resident, including requests of different lengths so slots sit at different recurrent offsets.

### 5.5 Streamed versus resident cache paths
- Resident (`kv_mode == 0`): both candidates reach the segment attention. In the K/V post, `take_slot` is extended identically (same changed lines; only the position differs).
- Streamed (`kv_mode == 1`): #1445 excludes it by admission; #1554 admits it in `kv_has_batch_kernels` but `init_slots` refuses it (5.2). The streamed segment resolve (`kv_stream_resolve_seg`) is not extended by either patch to copy q4 pools, and `batch_stream_` counts only INT8 and K8V5 streamed slots. Consequently no streamed NVFP4 batch path exists in either candidate. The delta report's "streamed NVFP4 untested [U]" is, by source, "refused" ([C], not run).
- For a batch window with a streamed q4 slot reaching the per-token append path (neither `fused_pre` nor `fused_q4`), the append would use one session's state for all rows. The `init_slots` guard prevents that in both candidates; no change should remove that guard.

### 5.6 Speculative rollback
- The rotated caches store one block per (cell, head) (`kv_q4_bytes_per_cell`, 144 B per cell and head for Q4_0), so a rejected draft row's cell is overwritten by a later append; reads are limited by the step table. Rollback needs the indexer tail snapshot and the recurrent state restore, both unchanged and both slot-indexed (`tail_snap_b_`, filled per slot by `init_slots`; in the K/V post it is written through `kp.tail_snap`) [C].
- Neither patch changes commit, snapshot or restore code. What is new is only that rotated-cache rows from several slots are written by the segment K/V post in one launch.
- Not demonstrated for any mix of accepted lengths across slots on NVFP4. The test is batch identity with speculation on (MTP and, when its gate passes, DFlash2), with slots forced to different acceptance lengths; compare each slot with the same slot run alone.

### 5.7 Fused attention gating
- **#1554** moves the gate for rotated pools into the merge (5.1): this is the new fusion and the source of the solo risk. In a batch window it is the only gating path for q4 (`gated_merge` is true, and `seg_mode` 5 or 6 is passed with `st.kv_rot` as `rotate_out`); the `fwht256_inplace_cuda(attn_)` after the attention is skipped when `chunk_attn` or `gated_merge` is true, so there is no double rotation [C from the condition `(kv_rot || kv_hybrid) && !chunk_attn && !gated_merge`].
- **#1445** leaves the gate outside: the batched q4 attention writes the rotated-domain output, the caller rotates it back and gates, as the solo window does.
- The hybrid K8V4 format stays on the old route in both.

### 5.8 Other source-level notes [C]
- Merge shared memory grows by `HD` floats (1 KiB) in every mode under #1554 (`mbytes` in both merge launches). The opt-in attribute is set once per device with the larger size. Occupancy and the 48 KiB boundary effect are [U].
- PDL: both patches add or change kernels that are launched through `launch_pdl`. The `pdl_order` audit on BA (CUDA 13.3) printed 335, equal to R0D [V, delta report]. That count is not an audit of the new merge's loads under CUDA 13.5 (see `PDL_AUDIT_DISCREPANCY.md`).
- Indentation in #1554's `qsa_dec_attn_body.inc` and `mtp/forward.cpp` hunks is irregular (compiles; cosmetic).

## 6. Gates before either candidate is called qualified
Order of cells, per the directive: baseline R0D qualification first; BA next; G1 only if BA's results (or the findings above) justify the minimal-change alternative.
| gate | applies to | what must hold |
|---|---|---|
| `qsa_seg_parity` (modes 5, 6, S = 1, 2, 5, 8) | BA | bitwise on the RTX 5090 (contributor-reported only on a 5070 Ti) |
| `qsa_seg_q4_parity` | G1 | bitwise on the RTX 5090 |
| `qsa_dec_attn_parity` | BA | bitwise |
| solo identity at 1 session, NVFP4 KV, against the R0D baseline | BA (required), G1 (should be identical; confirm) | token stream and logits equal, or the difference measured against the baseline's own run-to-run variation |
| MTP at 1 session, against the 312.7 and 474.7 tok/s references | BA (required) | acceptance and throughput not worse |
| `tools/batch_identity.py` at 2, 8, 16, 64 slots, all experts resident, speculation on | both | each slot equals its solo run; slots at different lengths and different acceptance |
| `--kv nvfp4 --kv-resident N` start-up | BA | the start-up refusal in 5.2 is known; decide whether the configuration is needed |
| KLD on R0 and R0D (not `hc_bf16`/`dense_i8` pack of the contributor) | both | paired delta not worse than noise |
| throughput, fairness, context capacity | both | measured; contributor numbers do not transfer |
Do not read BA's or G1's compile-only status, 117 of 117 host tests or SASS counts (106 `sm_120` and 10 `sm_120a` cubins, 704 `OMMA.SF.16864...E2M1`) as qualification. The host tests run `kv_batch_test` only; the kernels' parity tests need a GPU.

## 7. What was run in this review
Git operations on a scratch clone of the research repository (`/tmp/phx-delta/basalt.git`, read-only use); `patch -p1` replays of both series on a clean pin tree; `diff -rq` comparisons; patch hash re-derivation. No build, no GPU. Commands and exit codes are in the commit message of the commit that adds this file, and the file list that supports section 3.2 is `.agents/tasks/foxfire-convergence/phoenix/b2-attribution-files.txt`.
