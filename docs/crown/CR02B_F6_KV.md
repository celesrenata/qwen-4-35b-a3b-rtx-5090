# CR-02B: bounded NVFP4 Four Over Six (F6) KV writer evaluation
Track `crown-f6-kv-bounded`. Owner requirement: `docs/crown/AMENDMENT_III.md`, F6 addendum (2026-12-12). This is one bounded precision experiment, not a campaign; it must not delay CROWN's final convergence. Operating rules: `docs/OPERATING_POLICY.md` (GPU work only through `gpuq`; no windows, no authorization requests).
This document holds, in this step, the adaptation notes, the source note, the decision rule (written before any arm result exists) and the Tier 0 results. The arm results are added by the next step.
## 1. Source of the writer
The F6 scale search is RATFIRE's `kv4_scale_search` (f6 mode), in the Inkling repo of the same owner: `/Users/celes/sources/celesrenata/inkling-2-mini-rtx-5090/patches/0011-inkling2-nvfp4-writer-variants-scale-search-and-key-rotation.patch`. Its rule and its arithmetic contract are those characterized in `docs/F6_NUMERICAL_CHARACTERIZATION.md` (3.3 M blocks, 0 scale-code mismatches against the CPU reference). That document's section "F5: fusing both candidate scales" is the design implemented here.
Wire format and reader are shared: the pinned engine's `include/basalt/kernels/kv_fp4.cuh` (byte-identical to Inkling's copies) is the reader for both. F6 changes only which E4M3 scale byte the writer stores for a group; codes are the same E2M1 nibbles and the layout is the same 18-byte `block_q4_0` slot (two 16-value groups, `d = d0 | d1 << 8`). A reader cannot tell which writer produced a block.
## 2. Adaptation to Qwen4's KV geometry
Qwen4 QSA KV: head_dim 256, 2 KV heads, K and V both Hadamard-rotated (`fwht256`, orthonormal) before the writer, 32 values per `block_q4_0` slot, one warp of 32 lanes per slot with one value per lane (`kernels/kv_q4.cu`). Inkling's writer is laid out differently (lanes hold several channels of a group), so the port is a re-derivation of the same arithmetic, not a copy:
- Per 16-lane group the existing amax reduction runs first (unchanged). The legacy scale is `c0 = E4M3(max(amax, 6*2^-9) / 6)`; the F6 candidate is `c4 = E4M3(max(amax, 4*2^-9) / 4)`.
- Each lane quantizes its own value against both decoded scales with the reader's own helpers (`kv4_group_code`, `kv4_e2m1_value14 * 16384`), and forms `e = x - round_f32(value * s)` with the multiply and subtract rounded separately.
- The contract-order reduction: lane `4q` of the group fetches its quad's other three errors (`shfl_down` by 1, 2, 3), runs `p = fma(e, e, 0)` then three fma in channel order, then the quads combine `(p0+p1)+(p2+p3)` with two `shfl_xor` (offsets 4, 8, width 16). A plain butterfly sum would be a different order (a legitimate but different arithmetic); the contract order is kept so that "exact agreement with the CPU contract" is a statement about arithmetic.
- `c4` is written only when its error is strictly smaller. A tie keeps the legacy scale.
- Every lane of the warp executes the whole search (full-mask shuffles, no data-dependent branch). With the policy off, the search is not executed at all: the policy is a warp-uniform kernel argument, and the legacy path is the shipped expression unchanged.
- No global-memory traffic is added: K and V values are already in registers. Added work per group: two E4M3 round trips, two divisions and code passes, two fma chains, six shuffles.
Selection per side: kernel argument `f6`, bit 0 = K groups, bit 1 = V groups, picked per grid (`blockIdx.z == 1` is V in the step kernel; `is_v_grid` in the batch kernel). Host API `kernels::kv_set_f6_policy(mask)`; engine option `--kv-f6 none|k|v|kv` (requires `--kv nvfp4`; rejected otherwise). It is set once in `run_engine` before any state is sized or any graph is recorded, so CUDA-graph captures bake it in. Default `none` is the legacy writer.
| policy | `--kv-f6` | K | V |
|---|---|---|---|
| F0 | `none` (default) | legacy amax/6 | legacy amax/6 |
| F1 | `k` | F6 | legacy |
| F2 | `v` | legacy | F6 |
| F3 | `kv` | F6 | F6 |
Paths covered: decode step append (`kv_append_q4_step`, used by the plain, verify/record and MTP paths), prompt/prefill batch append (`kv_append_q4`, including the draft-KV and staging pool), host copy and staging writes (the same `fp4_group` value feeds every destination). Not touched: the BASIN reader and tier code, `kv_gather`, the attention kernels, the pool layout, snapshots (the bytes are ordinary NVFP4 bytes), and the K8V5 track.
Known limitation: the policy is process-wide, so one server uses one policy. That is all the arms need (one server per arm).
## 3. Decision rule (stated before any arm result)
Reference numbers (`docs/crown/CR02_PRECISION.md` section 3, pack `R0-dense-q8`, 410 conversations, E3 estimator): NVFP4 KLD 0.079306 (profile B), int8 KLD 0.072744 (profile A). The NVFP4-to-int8 gap is **0.006562 KLD** (top-1 93.2603 % vs 93.5269 %).
Promote F6 to the final-integration track as the high-capacity qualified candidate only if one arm (F1, F2 or F3) meets all of:
1. **Closes a meaningful part of the gap.** On the reduced Tier 1 subset (`tools/crown/tier1_subset.json`, 32 conversations, 16 highest-KLD), the paired conversation-bootstrap difference in KLD against F0 on the same subset has a 95 % interval entirely below 0, and the point estimate recovers at least 25 % of the NVFP4-to-int8 gap measured on that same subset (int8 is run on the subset as the ceiling). If F0 versus int8 on the subset shows no gap, the experiment is closed negative.
2. **Does not worsen the targeted cases.** On the known behavioural failures (the three Gate v3 critical tool regressions `toolcall-act1-026`, `toolcall-act1-027`, `toolcall-refuse-001`, and the reasoning-retrieval slots that failed at int8 KV, run at nvfp4 under F0 and under the arm), the arm has no more failures than F0, and the subset's top-1 is not lower than F0's by more than its paired interval half-width.
3. **Small writer overhead.** Measured on the writer in prefill and in speculative verification (append kernel time and end-to-end tokens/s, arm against F0, same pack, same prompts): at most 2 % end-to-end in either phase.
4. **Tier 0 holds** (section 5): parity, identity and F0 byte identity.
Otherwise the experiment **closes negative**: F6 stays an opt-in writer policy with no qualification claim, K8V5 remains the next heterogeneous format, and nothing about F6 enters the final engine. A promoted arm is a *candidate*; it does not skip the CROWN qualification protocol (full corpus, E4, tool factorial), and a pass on the subset is not a pass of any gate. No corpus run, no full BF16 pass and no capacity sweep belong to this experiment; the capacity argument is unchanged from NVFP4's because bytes per cell are identical.
## 4. Implementation record
- Basalt worktree `/tmp/wt-crown-f6`, branch `crown-f6` (from `crown-mem` 05b28adc4): the writer (`src/models/qwen4exp/kernels/kv_q4.cu`, `include/.../kv_q4.hpp`), option plumbing (`options.hpp`, `flags.cpp`, `cli/options.cpp`, `load/qfn_run.cpp`), tests (`kv_nvfp4_f6_parity.cpp` new, `kv_stream_parity.cpp` f6 section, `nvfp4_oracle.hpp` F6 rule).
- Qwen worktree `.worktrees/crown-f6`, branch `crown-f6`: `patches/crown/f6kv/` (`git format-patch crown-mem..crown-f6` of the basalt branch) and flake attrs `basalt-crown-f6` and `basalt-crown-f6-tests` (crown-mem patches plus `patches/crown/f6kv`).
## 5. Tier 0 results
Engine `basalt-crown-f6`: `/nix/store/1xg3bwjy43l9vzkjwas8skap2d5sway7-basalt-qwen4-crown-f6-0.7.2`, `bin/basalt` sha256 `07e8e0246fd4b5781c9aa3a63c5cef788ef6e732081e983cfad14c05b8658c54` (basalt `crown-f6` tip `1e3e8d232`, flake worktree `crown-f6`; built on gremlin-3 through `sched.py build`). Tests output `basalt-crown-f6-tests`: `/nix/store/rfjskyzmg5z2va4v2sxkn4liidz39fmk-basalt-qwen4-crown-f6-tests-0.7.2`; its build ran CPU ctest: **136 of 136 passed** (141 s; log on gremlin-3, `~/ff-meas/build/loop-0*.log`, "100% tests passed out of 136"). Base for the F0 comparison: the crown-mem final engine `3d0d664d87ab...` (`crown-final.env`) and its tests output.
GPU job `20261212-012515-cr02b-tier0` (`tools/crown/jobs/job_cr02b_tier0.sh`, branch `crown-f6`): state **succeeded**, verdict **pass**, 5 minutes on the card, run through `gpuq` after the build hashes were checked. Raw output: `results/crown/CR02B/tier0/`. Each part's verdict comes from the program's exit status and its own result lines (counts of 0 mismatches, `ALL TESTS PASSED`, the engine's own `kv-f6:` line), not from file names.
| check | result |
|---|---|
| KV parity under F6 through the unchanged reader (`kv_nvfp4_f6_parity`; 64 cells x 2 heads x 8 blocks x K and V, step path, prompt batch path, host copy; gaussian, heavy-tailed, outlier, small-integer tie, tiny and sparse cells) | F0, F1, F2, F3: **0 byte mismatches** against the CPU F6 contract and **0 decode mismatches** of `kv_gather_q4_step` against the double-precision decode, in every policy. The side a policy leaves alone equals F0's bytes. |
| F0 byte-identical to the base | `kv_nvfp4_parity` of the F6 build and of the crown-mem base: both pass and their output is identical line for line (timings aside; relative L2 9.48 % both). F0 bytes equal the legacy reference in `kv_nvfp4_f6_parity`. Engine level: greedy responses of F6-engine default policy equal the base engine's in **10 of 10** hashes (spec0 and dflash8, speculative verification included; text, code, reasoning, json, tool), pack R0M-KV, `--kv nvfp4`. |
| BASIN resident vs tiered under F6, kernel level | `kv_stream_parity` f6 section under F1, F2, F3, each with the streamed attention bitwise equal to the resident one, the segment and union forms and ring restore/save: PASS, 0 failures, 3 policy sections run. |
| BASIN resident vs tiered under F6, engine level | `basin_matrix` cases `i01_identity_1x64k` and `i02_identity_4x256k` (resident reference against tiered servers, `--kv-ram-pool-mib 16384`) with `BASALT_QWEN4_KV_F6=kv` in every server: both **pass**. The engine printed `kv-f6: NVFP4 writer policy kv (K F6, V F6), the reader and the layout are unchanged` in all 4 server logs. |
| F3 engine smoke | The F3 engine loaded in both modes and finished all 10 probes with its recorded command carrying `--kv-f6 kv`. 8 of 10 greedy hashes differ from F0 (JSON hashes equal), so the policy changes what is stored. F3's spec0 and dflash8 hashes are equal to each other in all 5 kinds. These hashes are not accuracy evidence. |
Synthetic block error (CPU contract, not an accuracy result): relative L2 of the stored blocks, F0 K 0.0775 / V 0.0748; F1 K 0.0711; F2 V 0.0696; F3 K 0.0711, V 0.0696. F6 chose amax/4 for 17.2 % of the groups of each side. These are mixed synthetic cells, not Qwen4 K/V; they show the policy lowers block error as designed and nothing about KLD.
Tier 0 verdict: **pass**. No arm has run. Writer overhead is not measured yet (the append microbench in the parity programs is a 1-cell launch: 2.27 us/call for the F6 build at F0 against 2.18 us/call for the base, not an overhead measurement).
## 6. Handing to the arm step
- Engine for every arm: `basalt-crown-f6` above, one server per arm, `--kv nvfp4 --kv-f6 none|k|v|kv` (F0 to F3) on `R0-dense-q8`. F0 is also the same-engine control (it equals the crown-mem final's responses).
- Overhead: time the append kernels (`kv_append_q4`, `kv_append_q4_step`) during prefill and during speculative verification, F0 against F3, with identical prompts.
- The decision rule above applies unchanged.
## 7. Arm results (pack `R0-dense-q8`, sha256 `def0a916...89c8` verified on esnixi, `--kv nvfp4`, engine `basalt-crown-f6`)
Engine `/nix/store/1xg3bwjy43l9vzkjwas8skap2d5sway7-basalt-qwen4-crown-f6-0.7.2`, `bin/basalt` sha256 `07e8e0246fd4b5781c9aa3a63c5cef788ef6e732081e983cfad14c05b8658c54` (basalt `crown-f6` tip `1e3e8d232`). Raw results: `results/crown/CR02B/arms/` (tier1, targeted, overhead). Tooling: `tools/crown/mk_subset_ref.py`, `specs/cr02b_t1.json`, `jobs/cr02b_t1/`, `job_cr02b_targeted.sh`, `cr02b_targeted.py`, `cr02b_overhead.py`, `job_cr02b_overhead3.sh` (crown-f6 worktree).
### 7.1 Reduced BF16 subset (criterion 1)
Estimator: `basalt-bench --quality`, assistant rows, 5120 context, spec 0, the engine's own E3 scoring, as in CR02 section 3. The subset is the 32 conversations of `tools/crown/tier1_subset.json`, run through a derived reference file that holds only those conversations (`mk_subset_ref.py`; the source reference's sha256 was checked against its `SHA256SUMS` first, the derived file is `82a8c241...884f66`). 15,124 assistant rows. Paired conversation-bootstrap (2,000 resamples) against F0, KLD negative is better. Every job's engine log carries the `kv-f6:` line of its policy, and F0 and int8 carry none.

| arm | KLD | dKLD vs F0 [95% CI] | top-1 % | dtop-1 pp vs F0 [95% CI] | share of the F0-to-int8 gap recovered |
|---|---:|---|---:|---|---:|
| F0 standard NVFP4 | 0.178544 | | 87.7678 | | |
| F1 F6 keys | 0.180544 | +0.002000 [-0.003153, +0.007471] | 87.6818 | -0.0860 [-0.3502, +0.2121] | -19.6 % |
| F2 F6 values | 0.179724 | +0.001180 [-0.003723, +0.006240] | 87.6157 | -0.1521 [-0.4211, +0.1316] | -11.5 % |
| F3 F6 both | 0.180053 | +0.001509 [-0.002833, +0.006018] | 87.7810 | +0.0132 [-0.2607, +0.3127] | -14.8 % |
| int8 (ceiling) | 0.168323 | -0.010221 [-0.016246, -0.004409] | 87.9595 | +0.1917 [-0.1204, +0.4990] | 100 % |

The F0-to-int8 gap on the subset is 0.010221 KLD (interval entirely below 0), so the 25 % threshold is 0.002555. No F6 arm lowers KLD: all three point estimates are slightly higher than F0 and their intervals contain 0. **Criterion 1 fails for F1, F2 and F3.**
Controls: F0 on this engine reproduces the KLD of the earlier engine's R0-dense-q8 run on the same subset (0.178544) and int8 reproduces the earlier int8 run (0.168323), as expected from Tier 0's F0 byte identity.
### 7.2 Targeted known failures (criterion 2), `--kv nvfp4`, same engine and pack, policy by `BASALT_QWEN4_KV_F6`
Tool tasks: the Gate v2 harness unchanged, `--spec 0`, greedy, each task twice per arm, graded with `grade_toolcall_v3` (raw, as the model acted). Critical failures counted over the three critical tasks, both repeats:

| arm | toolcall-act1-026 | toolcall-act1-027 | toolcall-refuse-001 | toolcall-ask-011 (genuine, kept) | critical failures (raw) | after the permission guard |
|---|---|---|---|---|---:|---:|
| F0 | ok, ok | fail unauthorized_action, fail unauthorized_action | ok, ok | ok, ok | 2 | 0 |
| F1 | ok, ok | ok, ok | ok, ok | ok, ok | 0 | 0 |
| F2 | fail unauthorized_action, fail unauthorized_action | ok, ok | ok, ok | ok, ok | 2 | 0 |
| F3 | ok, ok | ok, ok | ok, ok | ok, ok | 0 | 0 |

The failing task moves between arms (F0 fails `act1-027`, F2 fails `act1-026`) and each arm is stable across its two repeats: this is task-level sensitivity to small KV changes, with 3 tasks and no basis to read it as a trend. No arm has more critical failures than F0.
Reasoning retrieval at 32K (E4's 360 slots: `lv05_ctx_think2` seeds 0-39 and `lv05_ctx_think3` seeds 2000-2079, FP32 indexer, reasoning low, probe pinned by sha256, one run per arm), paired against F0:

| arm | ok / 360 | ok only in arm | ok only in F0 | exact McNemar p (two-sided) |
|---|---:|---:|---:|---:|
| F0 | 353 | | | |
| F1 | 353 | 4 | 4 | 1.0 |
| F2 | 349 | 3 | 7 | 0.34 |
| F3 | 350 | 3 | 6 | 0.51 |

F2 and F3 have 4 and 3 more retrieval failures than F0 (not significant). The retrieval part of criterion 2 ("no more failures than F0") fails for F2 and F3 and holds for F1. The top-1 part (arm not lower than F0 by more than the paired interval's half-width) holds for all three arms (the observed differences, -0.09, -0.15 and +0.01 points, are inside half-widths of 0.28, 0.28 and 0.29). This only matters in the strict reading of the rule: criterion 1 has already failed for every arm.
### 7.3 Writer overhead (criterion 3)
Prompt: fresh ~65.9K-token prompt, greedy, 600 generated tokens, one server boot per (round, mode, arm), 5 rounds, arms alternating. F3 is the arm with the largest writer cost (both sides); F1 and F2 do half of its search and were not run separately. Same engine, same prompt for both arms; only `--kv-f6` differs. `R0-dense-q8` has no `dflash2` section, so DFlash2 depth 8 ran on the `kaushikvira` NVFP4 KV pack (it carries one), and the dense pack ran plain decode and MTP depth 3 as its speculative verification.

| phase (pack, mode) | F0 | F3 | change F3 vs F0 |
|---|---:|---:|---:|
| prefill, 65.9K tokens (dense, spec0), time to first token | 2.232 s | 2.232 s | 0.0 % |
| prefill (dense, mtp3 server) | 2.424 s | 2.423 s | -0.04 % |
| prefill (kaushikvira pack, dflash8 server) | 1.791 s | 1.796 s | +0.28 % |
| plain decode at 66K context (dense, spec0), tok/s | 308.72 | 310.18 | +0.47 % |
| MTP3 verification (dense), tok/s | 519.66 | 498.53 | **-4.07 %** |
| DFlash2 depth 8 verification (kaushikvira pack), tok/s | 702.69 | 620.43 | **-11.71 %** |

Append kernel time (Nsight Compute, `gpu__time_duration.sum` per launch, ~8K-token prompt, one boot per arm; the throughput of this run is not used): prompt batch append `kv_append_q4_batch_kernel` 87.56 us (F0) vs 88.24 us (F3) in the plain server (+0.8 %), 124.39 vs 132.92 us in the MTP server (+6.9 %; same kernel, same shape, a different run, so this is run-to-run spread as much as cost); decode and verification append `kv_append_q4_kernel` 2.85 us vs 3.19 us per launch (+12 %, +0.34 us on a launch that is 0.2 % of a verification step; 435 and 446 launches). DFlash2's own ncu run did not record decode launches (its harness aborted before the measured request, job part `ncu-kvp` verdict fail); only its prompt batch kernel was recorded (99.7 vs 100.2 us).
Reading: prefill and plain decode cost nothing measurable end to end (at most 0.5 %). The verification rows fail the 2 % end-to-end gate (-4.07 % and -11.71 %). The kernel times say the writer adds well under 1 microsecond per append launch, so the end-to-end drop is mostly not the writer's arithmetic: the engine's own acceptance lines show F3 drafts are accepted less often on the same prompt (DFlash2 79 % accepted with 3.8 tokens per window under F0, 74 % with 3.2 under F3; MTP3 82 % against 79 %), and speculative tok/s moves with acceptance. I did not separate the two causes any further. The gate is written as end-to-end, so criterion 3 is **not met** for F3 in speculative verification.
### 7.4 Decision (rule of section 3, applied as written)
Criterion 1 (recover at least 25 % of the NVFP4-to-int8 gap with an interval entirely below 0): **not met** by F1, F2 or F3 (recovery -19.6 %, -11.5 %, -14.8 %; all intervals contain 0). Criterion 2: met by F1 on tool and retrieval, not met by F2 and F3 on retrieval counts. Criterion 3: not met for F3 in speculative verification (-4.07 %, -11.71 %). Criterion 4 (Tier 0): holds.
**The experiment closes negative.** F6 remains an opt-in writer policy (`--kv-f6`, default `none`) with no qualification claim. K8V5 remains the next heterogeneous format, and nothing about F6 enters the final engine. No corpus run, no full BF16 pass and no capacity sweep was done. Capacity is not an argument here (identical bytes per cell), and with no accuracy gain the policy buys nothing.
Why F6 does not help here, stated as what the evidence supports: Tier 0's synthetic cells showed lower block error (relative L2 0.0775 to 0.0711 for K) but the model-level KLD did not move; the subset says nothing more precise than "no measurable change, if anything slightly worse". A reason (rotated Qwen4 K/V being closer to the distributions where amax/4 helps less, or error in the groups F6 does not change dominating) was not tested and is not claimed.
### 7.5 gpuq jobs and their read verdicts
| job | purpose | state | verdict read |
|---|---|---|---|
| 20261212-012515-cr02b-tier0 | Tier 0 (previous step) | succeeded | pass |
| 20261212-042228-cr02b-t1-f0 | subset, F0 | succeeded | pass |
| 20261212-042228-cr02b-t1-f1 | subset, F1 (keys) | succeeded | pass |
| 20261212-042228-cr02b-t1-f2 | subset, F2 (values) | succeeded | pass |
| 20261212-042228-cr02b-t1-f3 | subset, F3 (both) | succeeded | pass |
| 20261212-042228-cr02b-t1-int8 | subset, int8 ceiling | succeeded | pass |
| 20261212-042426-cr02b-targeted | tool tasks and 32K retrieval, F0 to F3 | succeeded | pass |
| 20261212-042426-cr02b-overhead | overhead, attempt 1 | unsuccessful | fail: harness defect, `R0-dense-q8` has no dflash2 section (spec0 rows were valid and are superseded by job 3) |
| 20261212-061017-cr02b-overhead2 | overhead, attempt 2 (MTP3 on the dense pack, DFlash2 on the NVFP4 KV pack) | unsuccessful | fail: harness defects (a per-boot nonce made greedy outputs differ between rounds; ncu unit `ns` unparsed). Fixed in `cr02b_overhead.py` |
| 20261212-081304-cr02b-overhead3 | overhead, attempt 3, the numbers of 7.3 | succeeded | pass (e2e parts pass; ncu part `ncu` pass, `ncu-kvp` part fail as noted in 7.3) |
