# FIREBREAK: DFlash 2 recovery (Workstream 1)

Directive: `.agents/tasks/firebreak/DIRECTIVE.md` section 2 (A to E), Required-return items 1 to 5 and the DFlash 2 part of item 9. Base commit `25d361b`. Nothing here ran on a GPU; the only builds ran on gremlin-1 (compile host); no engine binary was executed anywhere.

Evidence classes on every claim: **source** (the pinned text), **log** (a line a past run printed), **measured** (CPU, reproducible with a committed tool), **arithmetic** (derived from the first three). No runtime dispatch, acceptance or performance fact about DFlash 2 in the serve engine exists yet.

## Summary

1. The "BF16" arm ran NVFP4 because the engine's default of `--dflash2-weights` is `nvfp4` and the cell passed no flag (section 1). BF16 is implemented, was never run, and the option is not broken.
2. **The larger finding: the Campaign Q DFlash2 arm never drafted.** `basalt generate` runs a decode loop that drafts with the MTP only and fills every other window slot with token 0. DFlash2 was loaded (790 MB, NVFP4 rounding, the 774 MiB) and never called. The measured "1.7% acceptance" is prompt lookup's; the drafter's own count is **0 of 1,386** (section 2). The earliest defect is therefore not numerical and not in the feature path, and the cells that measured it were invalid for acceptance and throughput.
3. The drafter section of R0D equals the pinned checkpoint byte for byte, 81 of 81 tensors (section 3). The feature path matches SpecForge by source in the rows that can be compared and is undetermined, honestly, where the reference cannot be read (section 4).
4. An independent CPU oracle exists and reproduces the drafter's arithmetic stage by stage (section 5). It can name the earliest numerical divergence as soon as a feature dump exists; none can be named from CPU alone.
5. A new isolated candidate `UPDF` adds the missing observability and a refusal that makes the invalid cells impossible (section 7). No new pack is needed.

## 1. Required return 1: why the BF16 arm ran NVFP4

Traced end to end in `bd262913` (source; `tests/wildfire/test_dflash2_precision.py` asserts each line while `work/upstream/basalt` is present):

| Stage | Finding |
|---|---|
| CLI parsing | `flags.cpp:86-90`: `--dflash2-weights` stores the string and accepts exactly `bf16` or `nvfp4` (anything else exits 2). It is the only writer |
| Configuration default | `options.hpp:87`: `std::string dflash2_weights = "nvfp4";`. Upstream commit `a904ebd2` ("the DFlash 2 drafter's projections are NVFP4 by default"), an ancestor of `bd262913` and not of the control's `53aa09a6`. Its text: "`--dflash2-weights bf16` keeps the checkpoint's BF16" |
| Environment overrides | none: `git grep getenv` over `dflash2.cpp`, `flags.cpp`, `cli/options.cpp`, `load/sessions.cpp`, `load/weights.cpp` is empty |
| Pack metadata | not consulted: `Dflash2Config::from_meta` reads shapes, layers, targets, window, rank, top_k; there is no weight-format field |
| Loader | `sessions.cpp:421` and `weights.cpp:57` pass `dflash2_weights_of(o.dflash2_weights)`; `dflash2.hpp:40` returns Nvfp4 only for the exact string `nvfp4` |
| Runtime quantization | `Dflash2Drafter::load` (`dflash2.cpp:208-`): for NVFP4 each projection is rounded BF16 -> Q8_0 (`quantize_bf16_q8_0`) -> NVFP4 planes (`nvfp4p::from_q8`) in device memory; `fc` and the convolutions stay Q8; the selector stays BF16 |
| Kernel dispatch | `draft()` and `commit()` call `gemm(big_, ...)` and `gemm(small_, ...)` with the formats the loader set; no later switch |
| What the log says | only the NVFP4 path logs (`dflash2.cpp:412-413`, `dflash2: projections rounded at load to NVFP4 (fc and convolutions Q8)`). BF16 is silent |

Our `gen_dflash2_cells.py` arm `d8` passes no `--dflash2-weights` (only `d8w4` does), and `docs/DFLASH2_INTEGRATION.md` section 5 recorded "default bf16" from the PR 1341 text. Campaign Q v2 q-02: `df2-r0d-d8-coding8K-up` logged the NVFP4 line and equals the explicit `d8w4` arm in every counter (231 rounds, 25/1,440, 179.4 against 179.5 tok/s, 22,482 MiB peak). 36 of the 40 committed DFlash2 cells name no precision (`dflash2_repr_check.py argv`).

**Is BF16 supported by this binary?** By source yes: `Dflash2Drafter::load` with `wf == Bf16` copies the section's bytes to the device unchanged and sets `big_ = small_ = Bf16` (`dflash2.cpp:216-226`). It has never executed, so it is supported and unproven. The option is not broken, nothing in it needs repair; what was missing is a positive statement of the loaded representation and a harness that demands it.

**R0D's drafter section is not Q8_0.** It is the checkpoint's BF16 bytes (section 3). Nothing is converted at packing time. The only low-precision step is the load-time rounding above, in device memory (double rounding BF16 -> Q8_0 -> NVFP4), measured in section 3.

**Harness assertion.** `tools/wildfire/dflash2_repr_check.py`: `check --stderr FILE --want bf16|nvfp4 --engine updf` demands the new `weights requested=... loaded=...` and `dispatch ...` lines and rejects any difference, including tensor counts and device bytes; `--engine legacy` can only reject the NVFP4 line when BF16 was wanted and treats silence as `unproven`, never as BF16; `argv --cells FILE` rejects any `--drafter dflash2` cell without an explicit `--dflash2-weights` or run in generate mode. Exit 0 pass, 5 mismatch, 2 usage. Regression tests: `tests/wildfire/test_dflash2_precision.py` (the real q-02 stderr and stdout, the committed cell kept as history, the upstream source lines). Generators use `with_precision(argv, want)` (exactly one explicit flag) and `cell_assertions(want)` (the assertion strings a cell carries); `campaign.py` and the wrapper scripts are unchanged.

## 2. The generate loop never calls the block drafter

Evidence, in the order it was found.

* **Log (q-02 d8 stdout):** `window sizes T1:1 T2:13 T3:16 T4:3 T8:198` and `spectre counters non-lookup windows 198 (T>1), drafts accepted 0 of 1386; lookup windows 32, drafts accepted 25 of 54`. Of 1,440 offered drafts, 1,386 came from non-lookup windows and **none** was accepted; all 25 accepted drafts are prompt lookup's (32 lookup windows: 13 + 16 + 3 of widths 2, 3, 4). The 198 other windows are all exactly 8 wide. The MTP arm of the same prompt shows the normal shape (`T1:12 T2:120 T3:7 T4:4`, non-lookup accepted 98 of 120).
* **Source:** `load/decode.cpp` (`bd262913`) is the decode loop of `basalt generate`. It sets `const bool use_mtp = !o.mtp.empty();` (line 82) and drafts only through `mtp.draft`. The file does not mention `dflash2` or `df_on` at all. With `--drafter dflash2` the loader sets `o.dflash2` and leaves `o.mtp` empty (`qfn_run.cpp:73-74`), so `use_mtp` is false, the width is the constant `S_mtp = o.spec = 8`, and each slot is `at < oracle.size() ? oracle[at] : 0`: token id 0. `Dflash2Drafter::commit` and `draft` are called only from the serve engine (`serve/qfn_solo.cpp:136,146,174`, `qfn_session.cpp:117,165`, `qfn_read.cpp:287`). Under `--spec 8` upstream's default for a pack with a block drafter is exactly this generate path; it appears to be a latent upstream defect, not ours.
* **Arithmetic:** a window of 8 rows costs 6.19 ms (the measured width-8 verify cost); 231 rounds at 6.18 ms is 1,427 ms, the logged decode time, and 256 tokens in that time is 179.4 tok/s. A run that verifies 8 rows per window and commits 1.11 tokens per round gives the observed throughput with no drafter cost at all. The "774 MiB" is the loaded and idle drafter.
* **Reach:** `dflash2_repr_check.py argv` marks 30 of the 40 committed DFlash2 cells (`mode: generate`) as invalid for acceptance and throughput. The 10 serve cells (`dflash2-server`, `dflash2-reference`, `correctness`) are unaffected but only measure output equality and teacher-forced steps; none measured natural DFlash2 acceptance. R0D with MTP still equals R0 with MTP (the pack-neutrality result stands), and the "DFlash2 halves decode against MTP" conclusion does not: nothing was measured about DFlash2 drafts.

Answer to directive E, from artifacts that exist: DFlash2 produced **no proposals**, so there is nothing to be wrongly rejected and nothing to be wrongly proposed. Proposal quality, alignment and verification of real DFlash2 proposals remain unmeasured; the serve-mode tooling below measures them.

`tools/wildfire/dflash2_repr_check.py drafted --stdout FILE --spec N` detects this signature (all non-lookup windows full width, none accepted) and exits 5; it classifies the real q-02 stdout as never drafted and the MTP arm as drafted.

## 3. Required return 2a: the drafter tensor audit

`python tools/wildfire/dflash2_audit.py audit --pack work/packs/qwen4-radixark-nvfp4-text-dflash2.basalt --also-read-only work/packs/qwen4-radixark-nvfp4-text.basalt --checkpoint work/dflash2 --target-dir work/models/radixark-nvfp4 --out results/wildfire/firebreak/dflash2-pack-audit.json` exited 0, `PASS`, in 14 s. R0 and R0D inode, size and mtime unchanged by the audit. Per tensor (all 81, in the JSON):

| Check | Result |
|---|---|
| Names and mapping | the 81 names in `meta.dflash2.tensors`, in the checkpoint header and in the expected table are the same set |
| Dtype | BF16 for all 81 (the converter refuses anything else) |
| Shapes | equal in meta, checkpoint and the expected table written from SpecForge's modules (nn.Linear `[out, in]`; `base_kernel [2, taps, hidden]`; `kernel_projection [2*taps*groups, hidden]` = `[512, 2048]`; codebooks `[248320, 256]`; `fc [2048, 10240]`) |
| Orientation and transposition | the `(rows, K)` the engine's loader passes (`dflash2.cpp:309-337`, encoded as `engine_consumption`) equals each matrix's reference `[out, in]`; square matrices (`q_proj`, `o_proj`) cannot be told apart by shape, so equality of bytes to the checkpoint (below) plus that call are the evidence |
| Offsets, ordering, alignment | meta offset = section-relative start of the data in the checkpoint file for all 81; order by offset equal; all offsets even; section on a 2 MiB boundary |
| Bytes | per-tensor SHA-256 of the pack range equals that of the checkpoint range, **81 of 81**; the whole section equals the checkpoint file (`50dd263e...dc9d`) and the pack's stored table hash. The conversion is lossless: no BF16 tensor was rounded when packing |
| Meta settings | `target_layers [19,23,27,31,35]`, block 8, mask 248077, window 2048, causal, heads 16, kv 2, head_dim 128, ff 6144, theta 1e7, eps 1e-6, conv group 16, rank 256, top_k 16: all equal to the checkpoint's config |
| Attention, FFN, selector, norms | covered by the above: `q/k/v/o`, `gate/up/down`, `hidden_projection`, both codebooks, `input_layernorm`, `post_attention_layernorm`, `q_norm`, `k_norm`, `hidden_norm`, `norm` are each tensor-equal |
| Target dependencies | the drafter has no embedding or head; it binds to the target's `token_embd.weight` and `output.weight`, **Q8_0** in R0 against the checkpoint's BF16: relative Frobenius error 0.0055 (embedding) and 0.0056 (head), max abs 0.0010 and 0.0015; on 8 random probe vectors the head's top-1 agrees 8 of 8 and the top-16 overlap is 16.0 and 15.6 of 16 (logit RMS 0.79, max abs logit difference 0.038). Source-derived: `bind()` requires the native table and a Q8_0 head |
| Quantized reconstruction (`--dflash2-weights nvfp4`) | 35 projections rounded BF16 -> Q8_0 -> NVFP4 (replicating `loader.cpp` and `nvfp4_planes.cu` in numpy): relative Frobenius error 0.0948 to 0.0955 per matrix after double rounding against 0.0946 to 0.0954 for direct BF16 -> NVFP4 (double rounding adds at most 0.0002); the two results differ from each other by 0.038 to 0.044 relative; the 11 `fc` and convolution matrices in Q8_0: 0.0054 to 0.0068 |

`tests/wildfire/test_dflash2_audit.py`: equal tensors pass; one flipped byte, a swapped pair of tensors, a transposed shape, a wrong target id, a non-BF16 dtype, a missing/extra name and an unaligned offset each fail with a named finding (16 tests).

## 4. Required return 2b: the feature path

`docs/DFLASH2_FEATURE_PATH_AUDIT.md`: one row per directive item with Basalt `file:line`, SpecForge `file:line` and a verdict. Zero-based layer numbering, feature order, concatenation layout, projection and normalization, position and token alignment match by source. The hyper-connection definition of the tapped state and the prefix restoration are UNDETERMINED: SpecForge does not define the hyper-connected case, and the SGLang tap source the checkpoint names (`radixark/sglang-day0-qwen4@e5465283`) is unreachable. The non-expert quantization question cannot be decided on a CPU; the audit gives the drafter's sensitivity curve and names the GPU measurement that closes it. Upstream's own history (`891bfb62`) records the current tap definition as the validated one (53% to 97% drafts kept on structured output), which makes it the leading candidate for correct.

## 5. Required return 3 and 4: the numerical oracle

`tools/wildfire/dflash2_oracle.py` (numpy, written from the SpecForge modules, not from Basalt's kernels; 29 tests in `tests/wildfire/test_dflash2_oracle.py`, including a brute-force loop for attention and both convolutions, window and causal masks, determinism, float32 against float64, stage-order schema, and injected divergence at each of five stages reported as the earliest stage).

* `fixtures`: deterministic seeded taps `[rows][5][2048]`, token history ending at the anchor, position ids, the draft attention mask, selector inputs and a draft K/V prefix.
* `forward`: 55 named stages (tap norms, `fc`, `hidden_norm`, per layer: input norm, convolution input, rotated q, attention output, residual, post norm, convolution input, FFN output, residual; final norm, selector projection, top-k ids and values, selector scores, selector path, first token), logits through the target head (BF16 from the checkpoint).
* `compare`, `replay-defs`, `attach-target`, `sensitivity`, `shift-scan`: against a patch-0014 dump, per feature definition, against the proposal log, under tap noise, and as the shift scan.
* Real-weights self-check (`results/wildfire/firebreak/dflash2-oracle-selfcheck.json`, exit 0): every stage finite, reruns bit-identical, float32 against float64 at most 2.1e-4 relative.

**Earliest numerical divergence: none can be identified, and the plan does not pretend otherwise.** A comparison needs the engine's taps and stages from a run of the serve engine, and no such run exists: the only DFlash2 runs on record never called the drafter (section 2). What the CPU established: the drafter's arithmetic is reproducible independently and deterministic, its weights are the checkpoint's, and the feature definition is the one upstream validated. The earliest defect found is functional, before any stage: no proposals were made.

## 6. Required return item 9 (DFlash2 part): CPU test results

See the commit message for the verified exit codes of this workstream's runs. Test files: `test_dflash2_precision.py` (precision matrix, never-drafted signature, cell history, upstream source lines, audit-document rows), `test_dflash2_audit.py`, `test_dflash2_oracle.py`, `test_proposal_analysis.py` (source-distinct counters, forced and corrupted windows never natural, classification, the engine's golden line), and in the candidate engine `qwen4exp_dflash2_report_test` (`ctest -L cpu`).

## 7. Required return 5: corrected candidate and pack identities

**Pack: none.** The R0D drafter section equals the checkpoint, the target sections equal R0's (`dflash2-pack.json`), and the defects found are not in the pack. R0 (`6dd4272a...`) and R0D (`7782d445...`) are untouched and stay immutable. No `R0D2` was built.

**Engine: `UPDF`**, a new isolated flake output, UP's source `bd262913` plus `series.upstream-dflash2` = 0004 (unchanged), then:

* `0012-qwen4exp-dflash2-loaded-representation.patch`: the device-free header `dflash2_report.hpp`; `Dflash2Drafter::load` counts the tensors by representation and the device weight bytes, checks them against the request (returns false with a reason on a mismatch) and logs `dflash2: weights requested=... loaded=... big=... small=... tensors bf16=n q8=n nvfp4=n section_bytes=N device_weight_bytes=N` for **either** precision; the first `draft()` logs `dflash2: dispatch big=... small=... selector=bf16`; `basalt generate` refuses `--drafter dflash2` with speculation on (`qfn_run.cpp`), because its loop cannot drive it. The existing NVFP4 line is unchanged. CPU test `qwen4exp_dflash2_report_test` with golden lines.
* `0013-qwen4exp-proposal-log.patch`: `BASALT_QWEN4_PROPOSAL_LOG=<file>`, one JSON line per verified window in the serve loop (`session_engine.cpp window_timing`) and the generate loop, with `source` = mtp, dflash2, lookup, forced_oracle (teacher-forced and `--spec-oracle` windows) or placeholder (a slot nobody filled), the `corrupted` flag of `--spec-corrupt`, proposals, the verifier's rows, accepted count, reject row, committed tokens and verification row indices. Existing draft-log and report lines are untouched.
* `0014-qwen4exp-dflash2-feature-dump.patch`: `BASALT_QWEN4_DFLASH2_DUMP=<dir>`, `..._DRAFTS=<n>` (default 4): tap rows of session 0 as committed, and the drafter's stage tensors for the first n calls, as `.npy` for the oracle. Skipped, with a message, when the stream is capturing: dump cells use `--no-capture`. Not captured: `fc_out`, `hidden_norm_out`, the top-k stages, and the hyper-connection streams.

Unset, `UPDF` dispatches as `UP` in `--serve`.

Identity (`results/wildfire/firebreak/identities.json`, `drv-identities.json`; compiled on gremlin-1 with CUDA 13.3, never run):

| Item | Value |
|---|---|
| Flake outputs | `basalt-upstream-dflash2` (`mk { ... jobs = fastJobs; }`) and `basalt-upstream-dflash2-cpu-tests` |
| drv | `/nix/store/fcyp2a42jw0qmvbglnq147bvn4ldzn4c-basalt-qwen4-upstream-dflash2-0.6.2.drv` (tests: `k4n4q471nyg96gj108f9lbxwxvjlvmqg`) |
| Existing derivations | all 26 existing package drvPaths equal before and after the flake edit (additions only; `drv-identities.json` `unchanged: true`) |
| Store path | `/nix/store/n16jakycdq8khp5x42zw68j25r4cql7c-basalt-qwen4-upstream-dflash2-0.6.2` (976.4 MiB closure) |
| `bin/basalt` SHA-256 | `1aa0d213d6e15c1901b73439494f069c26e66f3939c513f4fd08a52c0a6c4aa5` (`bin/basalt-bench` `3622a777...87cc`) |
| NAR | `sha256-O6fAvJQ9UtyuwvmFhRQ/rRAlg5/LjTUBGPbB4tLkEC8=`, 247,456,360 bytes; closure manifest `results/wildfire/closure/upstream-dflash2-closure-manifest.txt` (18 paths, `check` against `nix path-info -r` exit 0) |
| sm_120 evidence | `cuobjdump -lelf` 104 cubins (100 `sm_120`, 4 `sm_120a`) and 100 PTX, **every cubin byte-identical to UP's** (`updf-cubin-sha256.txt`, the same 104 SHA-256 lines): the patches add host code only. The new log strings, the two environment names and the refusal text are in the binary (`strings`) |
| CLI table | `results/wildfire/cli-options/engine-UPDF.json`: equal to UP's engine and server flags (142 and the same server table); the patches add no flag |
| esnixi | not staged here. Staging, `nix-store --verify-path` and the NAR comparison against the closure manifest belong to the Campaign F staging pass; no copy to esnixi and no execution anywhere was done in this workstream |

CPU tests of the candidate (compile host, no GPU): `nix build .#basalt-upstream-dflash2-cpu-tests` exit 0, `ctest -L cpu` **100% tests passed out of 103**, including `qwen4exp_dflash2_report_test` (golden lines of the representation, dispatch and proposal-log records, the representation check and the `.npy` header); store path `/nix/store/qb08y75ws3g2vlka71lknh9ij3bf7c52-basalt-qwen4-upstream-dflash2-cpu-tests-0.6.2`, results in `results/wildfire/firebreak/updf-cpu-tests.txt`. These tests do not exercise the drafter on a device; what the new log lines say at runtime is unproven until F-01.


## 8. Required return 10 (input to the next GPU request)

Diagnosis before performance, all in `--serve` (the generate loop cannot run DFlash2):

* **F-01 loader verification** (no tokens needed beyond a few): `UPDF`, R0D, `--serve --drafter dflash2 --dflash2-weights bf16` and again with `nvfp4`; assert with `dflash2_repr_check.py check --engine updf`; one UP-versus-UPDF output-equality cell with the variables unset.
* **F-02 first-draft diagnostic**: one short and one 8K prompt through the server with `BASALT_QWEN4_PROPOSAL_LOG` and `BASALT_QWEN4_DFLASH2_DUMP`, `--no-capture`, greedy, BF16 weights; then offline `attach-target`, `compare`, `replay-defs`, `proposal_analysis.py` and the tap noise-floor cells (prefill chunk 256 against 1024, width 1 against 8). The classification decides whether F-03 and F-04 run.
* **F-03 and F-04** (BF16 and NVFP4 acceptance and throughput) only after F-02, in `--serve`, with the novel-code workloads of Workstream 2, never the copy-heavy prompt.
* No cell may rely on a default precision, a generate-mode DFlash2 run, or a counter that mixes sources.
