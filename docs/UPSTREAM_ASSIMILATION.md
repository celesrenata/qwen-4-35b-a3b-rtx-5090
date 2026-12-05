# Upstream assimilation (OVERDRIVE amendment 01)

Scope of this revision: FEAT-001 (pin, delta, correctness gate). Candidate engine, DFlash2 registration and HC analysis are later sections/features.
Evidence classes used below: **source-derived** (read from commits/diffs), **CPU-tested** (a test ran on a scratch extract), **GPU cell** (planned, not run).
Nothing here was run on a GPU. The R0 pack, the 13.3 control and the 13.5 candidate are untouched.

## 1. Pins (`pins/upstream.lock`)

| Row | SHA |
|---|---|
| our engine pin (unchanged, `pins/basalt.lock`) | `53aa09a656f1d754ac9bdcc9ed01a174c100c1ac` |
| upstream `HEAD` (main, 2026-12-04 23:48 UTC) | `bd2629131020bb88677af5a065a3d0046126d9ba` |
| PR #1263 merge | `052c8070b06a70b4288e078ddf3a7dcefef3966b` (PR head `c658d57b3105b565ffa4828362d78f5da157254b`, an ancestor of the merge) |
| `4dbca9ce` | `4dbca9ceb6e9578f4a7b2d20bc2d9c5a25036694` (docs-only: "Qwen4-35B-A3B's speed with the fused hc read") |
| `8f2bb38` | `8f2bb38dd90a7b54abc652deaf2902bef7b7eac5` (hc8 read in two launches sized per token count) |
| `6fac3cc` | `6fac3ccdd1a358151f4d9a179124b62e4527cb15` (wide window's hc8 read in one launch pair) |
| `7896340` | `7896340aa5da08617007d084a39271390af7a5df` (convert: `--drafter` attaches a DFlash 2 drafter) |
| `b26f3a3` | `b26f3a34bf338c90c0c524edb4dd1913ee46ed45` (DFlash 2 block drafter, `--drafter dflash2`) |

HF revisions (model-info sha; no weights downloaded): `jesdga/Qwen4-35B-A3B-Basalt` `5ce31031…`, `kaushikvira/Qwen4-35B-A3B-nvfp4-basalt` `82f9c4ad…`,
`RadixArk/Qwen4-35B-A3B-Dflash2` `cb9d9b21…`, `RadixArk/Qwen4-35B-A3B-NVFP4` `7d83fac3…` (the exact target revision, matches `pins/PINS.md`). Full 40-hex values are in the lock; `tools/wildfire/upstream_delta.py lock` validates them.
The branch identity for the candidate is `foxfire/upstream-assimilation` (recorded in the lock; the engine build is a later feature).

## 2. Delta `53aa09a6..bd262913`

178 commits in total (34 of them reach the PR #1263 merge). The 87 touching qwen4exp, spec or serve paths are listed in `docs/UPSTREAM_COMMITS_53aa09a6_bd262913.txt` (regenerate: `upstream_delta.py log <clone>`).
Groups relevant to FOXFIRE (source-derived from commit messages and diffs; nothing built):
- Qwen4-35B-A3B enablement: 2048-wide fused hc read (`14ce5c12`), GDN mid chain (`a9e55be2`), fused window path (`828a8296`), batch windows segmented recurrence (`f6f13abe`), hc8 wide-window tiling (`8f2bb38d`, `6fac3ccd`, `82e932df`).
- Speculation: DFlash 2 drafter (`b26f3a34`, default drafter on one card `08b705d5`), MTP draft-head 2-bit copy (`52355628`, `57b47a91`), window cost priors (`55e1c869`, `575c3c89`).
- Serve: Qwen4 dialect uses Qwen's own encoder (`e149df0c`), shared-system-prompt reuse (`c97d9d66`), GPU pool mode (`a1d3a8fa`).
- Correctness fixes: section 4.

Note: `08b705d5` makes DFlash 2 the **default** drafter upstream. Our decision stays MTP default (amendment 6); the engine candidate must pin the drafter selection explicitly.

## 3. Our patches against the pin (`git apply --check` in scratch `git archive` extracts, each initialised as its own git repo)

| Patch | on old `53aa09a6` | on pin `bd262913` | Class |
|---|---|---|---|
| 0001 F32 PLE scale (PR1257) | clean | fails (`tools/convert/model_sections.py:712`) | **superseded**: upstream converters carry F32 n-gram/PLE scales (`de4fbc0d`, `fe30bfa9`; `model_sections.py` now accepts "one BF16 or F32 value") |
| 0002 authoritative Qwen4 encoder | clean | fails (`serve/server.py:384`) | **superseded in intent, conflicts in text**: upstream `e149df0c` renders the Qwen4 dialect with Qwen's encoder (`serve/models/qwen4.py`, `serve/tests/test_qwen4_encoder.py`). Whether 0002's opt-in adapter adds value must be decided by running upstream's encoder tests against `encoding_qwen4.py` (not done) |
| 0003 opt-in native FP4 prefill | clean | clean | **complements** (new `fp4_policy.hpp`; upstream `3536659f` touches the same prefill area but not this file) |
| 0004 spectre counters | clean | clean | **complements** (`load/decode.cpp`; applies although upstream changed the file) |

All four stack in order on the pin only for 0003 and 0004; 0001/0002 need drop or rebase. Stacked-apply of the surviving set is checked when the candidate series is built (later feature).

## 4. Correctness gate (reported defects)

Method: search `53aa09a6..bd262913` by message and by diff for each claim, then test on CPU where the code is header-only. `4dbca9ce` is docs-only and contains no fix. Matrix command: `python3 tools/wildfire/upstream_gate.py matrix`.

| Id | Reported defect | Fixing commit(s) located | Status | Evidence |
|---|---|---|---|---|
| D1 | prefix/conversation-cache restore: stale solo checkpoint mounted onto trimmed KV | `51303567` | **fixing commit located; API differs on old pin; defect not reproduced** | fixed `prompt_parts_test` fails to compile on the old pin (`merge_prefix_checkpoints` absent), passes on the fixed head. The test checks the merge rule, not a restore on a real KV. The `kv_valid_` guard is deepseek41-only |
| D2 | cache reuse: long shared system prompt not reused in new chats | `c97d9d66` | **fixing commit located; API differs on old pin; defect not reproduced** | `root_boundary` signature differs on the old pin (compile error), fixed head passes. A reuse/latency defect |
| D4 | KV corruption on consecutive requests of differing length | none attributable; candidates `5fddcd97` (PLE window cleared in `zero_slot`), `b2381867` (M-RoPE range released on trim to 0), `ecbc548c` (prompt-split elastic KV copy), `1c15c2ce` (adaptive-copies worker race) | **gpu-cell** | no CPU reproduction; cells `seq-long-then-short`, `seq-short-then-long`, `six-sessions`, `cancel-slot-reuse` |
| D5 | incorrect windowed-attention causal masking | none found in the range by message or diff | **not-reproducible-cpu** | cannot be claimed fixed or absent; cells `long-retrieval`, `seq-long-then-short` against a per-token reference |
| D6 | fixed verify array overrun / more than 8 verify rows | related: `8f2bb38d`, `6fac3ccd`, `82e932df` (windows wider than one 8-token tile), `fafc1e01` (bf16 GEMV >8 rows), `9c51e137` (solo vs batch bits) | **gpu-cell** | the original overrun is not reproducible without the kernels; cells `verify-rows-gt8`, `spec-rejection`, `six-sessions` |
| D7 | cross-sequence / indexer contamination | `f16feaf7` (segment rotary positions of indexer appends, "Refs #1326"), `9c970028` (commit rotation by window offset), `22d2323f` (image offset applied once), `9c51e137` | **gpu-cell** | parity tests (`qsa_seg_parity`, `dec_commit_parity`) need a GPU; cells `six-sessions`, `verify-rows-gt8`, `long-retrieval` |

No defect is claimed verified: none was reproduced as a failure on the old pin. D1/D2 only have a fixing commit located. D1/D2 evidence is that a test written for the fix cannot build against the old pin; it is not a behavioural failure of the old code. `tests/upstream/test_gate.py` asserts this matrix when the clone exists (skipped with a reason otherwise).
Not pursued: `3536659f` (prefill `chunk_plan` tail bug, not on the owner's list); its test needs `split_hand_rows`, absent from the pin, so no old-vs-fixed result exists.
GPU qualification plan: `results/wildfire/upstream/gate-cells.json` (cells and order; correctness cells before concurrency cells). Not run. EOS handling and cache reuse have cells too.
The pin must not be promoted for serving until those cells pass.

### 4.1 Phase 2 (OVERDRIVE phase 2, FEAT-001): D1-D7 resolution

Added, nothing above rewritten. Table: `python3 tools/wildfire/upstream_gate.py phase2` writes `results/wildfire/overdrive2/upstream-gate-phase2.json` (ancestor check of every commit of `DEFECTS` against bd262913, plus the D5 source reading). There is no D3 in the owner's list. Statuses are evidence labels, never a claim about the GPU: `resolved-cpu` = fixing commit in the pin and a CPU test of the fixed API passes on the pin; `fix-located` = fix in the pin, no CPU reproduction; `gpu-cell` = qualified only by a GPU cell.

| Id | Phase 2 status | Evidence class | Cells (FEAT-002 server cells reuse the ids of `gate-cells.json`) |
|---|---|---|---|
| D1 | resolved-cpu | compiled + CPU-tested on bd262913 (`prompt_parts_test` through the scratch g++ matrix of section 4; the fixing commit `51303567` is an ancestor) | cache-reuse, seq-long-then-short |
| D2 | resolved-cpu | same (`c97d9d66`); a reuse/latency defect. For D1 and D2, resolved-cpu means ancestor check plus CPU unit test only: no GPU restore-path evidence, and no Q plan schedules the cells | cache-reuse |
| D4 | gpu-cell | source-derived: all four candidate commits are in the pin; `5fddcd97` is PR 1349 | seq-long-then-short, seq-short-then-long, six-sessions, cancel-slot-reuse, **reused-slot-ple-1349** (new: solo decode then batched prefill on a reused slot, PLE state token-exact against a fresh slot) |
| D5 | fix-located | source-derived. `gqa_attn.cu` `row_lo`/`row_hi` are unchanged since 53aa09a6 and give [max(min_pos, pos0+t-window+1), pos0+t+1) for causal rows. The host `gqa_window_attn_segs` changed from `causal = 0` to `causal = g.causal` and `block = g.block && !g.causal`; only the DFlash 2 drafter sets `causal` in qwen4exp. numpy reference: `tools/wildfire/mask_reference.py`, shows that `causal = 0` lets row 0 of a T>1 window see the later rows and changes its attention output | long-retrieval, seq-long-then-short |
| D6 | gpu-cell | source-derived; PR 1293 lifts the device-planned window to 16 rows, but the tail is off when every expert is resident, so the cell needs a not-all-resident configuration | verify-rows-gt8, spec-rejection, six-sessions |
| D7 | gpu-cell | source-derived; `qsa_seg_parity` and `dec_commit_parity` are GPU tests | six-sessions, verify-rows-gt8, long-retrieval |

CPU unit tests of the pin: flake output `basalt-upstream-cpu-tests` (= `engineUpstream` with `withTests`) built on gremlin-1: store path `/nix/store/d4icavbp5rx3jhpb4vnw697fccxgkizs-basalt-qwen4-upstream-cpu-tests-0.6.2`, `bin/basalt` SHA-256 `05c08c48e7a37e661a78989c222c0eb88a6026a9a901fc4a24d7a3a8aa565587`, build 617 s, `ctest -L cpu` 102 of 102 passed in 94 s (includes `chunk_plan_test`, `qwen4exp_dflash2_checks_test`, `qwen4exp_slot_read_test`, `qwen4exp_kv_batch_test`, `ple_bf16_parity`, `ple_q5_1_parity`, `batch_window_test`). Evidence class: compiled + CPU-tested on bd262913. The section 4 note on `3536659f` (chunk_plan test needs `split_hand_rows`) is closed: PR 1227 is in the pin and `chunk_plan_test` passes. `prompt_parts_test` is not in the ctest `cpu` label; its result is the scratch matrix's.

## 5. Candidate engine `basalt-upstream-assimilation` (FEAT-002)
**Decision: adopt the upstream revision wholesale (`bd262913`) and re-apply only 0004.** From section 3: 0001 is superseded (upstream converters carry F32 scales), 0002 conflicts in text and is superseded in intent by upstream's own Qwen4 encoder (`e149df0c`), 0003 complements but is a separate opt-in candidate (`series.fp4`) that stays out so this candidate changes one variable (the engine revision), and 0004 (spectre counters) applies cleanly and is needed for SPECTRE counters. The flake output replaces the control patch list; it does not stack on it. There is no 0005 in the tree. Selective backport onto `53aa09a6` was rejected: the upstream fused hc read (`hc_fused_a3b.cu`, `mid_chain_a3b.cu`), the batch-window GDN path and DFlash2 are 30+ commits of coupled changes.
- Files: `patches/basalt/series.upstream` (one line: 0004), `flake.nix` (source fetched with `builtins.fetchTree` by `head` SHA plus `narHash`, output `basalt-upstream-assimilation`, pname `basalt-qwen4-upstream-assimilation`; `nix/basalt.nix` and the CUDA 13.3 package set unchanged). `flake.lock` is deliberately byte-identical (SHA-256 `d15ff893…`, recorded by the control identity pins); a first attempt that added a flake input changed it and was reverted, and the rebuild produced the same store path and binary hash. The control derivations (`basalt`, `basalt-spectre-candidate`) evaluate on gremlin-1 to `r1kzd12b…-basalt-qwen4-0.6.2.drv` and `ab82d96s…-spectre-candidate` drv paths.
- Build: `ssh gremlin-1`, repo copy `~/foxfire-overdrive`, `nix build .#basalt-upstream-assimilation -L` exit 0 (build log shows `applying patch ...0004-qwen4exp-spectre-counters.patch`). Store path `/nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2`, `bin/basalt` SHA-256 `91d60ed11deef05c25f1241d3b792dcdbb13ec00155fab7f1769d5dda8e4f90b` (also in `pins/upstream.lock`). Built only, never executed here. The binary is not copied to esnixi (no staging in this feature).
- Not done: upstream CPU tests (`withTests`/`basalt-cpu-tests` equivalent for the new rev) and `nix flake check` were not run; the control output and its hashes are untouched.
- Evidence class: compiled. Runtime dispatch (that the fused a3b hc read is selected for this pack), numerical equality and performance are **not measured**; they are Campaign O cells.

### 5.1 Pack compatibility verdict: no repack needed for the base engine path
Method: (a) header and section table of `work/packs/qwen4-radixark-nvfp4-text.basalt` read with `tools/wildfire/pack_equiv.py table`: magic `BASALTMF`, version 2, 14 sections, SHA-256 prefix `6dd4272a` unchanged; (b) the loader's requirements read from upstream source (`qfn_run.cpp`): `dense`, `dense.index`, `experts`, `experts.layout`, `hc8` required, all present; MTP needs `mtp/dense`, `mtp/dense.index`, `mtp/experts`, present; (c) format drift `53aa09a6..bd262913` in `model_file.hpp`/`model_file.cpp`: one added optional range `dflash2`; the `BASALTH8` hc8 table is untouched upstream (`hc8.py`, `test_hc8.py` unchanged by name; version field `1` in the pack header of the hc8 section); (d) without a `dflash2` section the drafter selection falls to MTP (`block = !srcs.dflash2.empty() && ...`), so the R0 pack on the candidate runs MTP, the same default as the control.
Not proven here (needs the engine on a GPU or a CPU load test): that the meta keys the new geometry code reads are present in R0's `meta`. That is a Campaign O smoke condition, not a claim.
Observation: R0 has no `mtp/draft_vocab` section (optional in both revisions). Upstream's doc states a pack without it drafts over the whole 248,320-row head and is slower. A pack with the draft vocabulary would be a separate artifact and a separate variable; it is not planned in this feature.
`tools/wildfire/pack_equiv.py compare A B [--verify]` is the proof method for any future artifact (repack or drafter attach): it compares `experts`, `experts.layout` and `mtp/experts` (expert tensor bytes plus their scales and layout) by size and stored SHA-256, and with `--verify` recomputes the bytes. Tested on synthetic packs (`tests/wildfire/test_pack_equiv.py`). The R0 pack was only read.
**Artifact plan for DFlash2 (not executed):** `python3 tools/convert/convert.py --drafter work/dflash2 --into <NEW.basalt> --undo-dir <UNDO>` on a **copy** of R0 (44.4 GB; the copy is a new, independently hashed artifact, name `qwen4-radixark-nvfp4-text.dflash2.basalt`). Upstream's `append_section` moves no other section, so `pack_equiv compare R0 NEW --verify` must report `EQUAL` for the three expert sections before the artifact is accepted, and the new pack hash is recorded as its own identity. Never `--into` the R0 file. With that section present the candidate defaults to DFlash2 on one card, so every cell must pass `--drafter mtp` or `--drafter dflash2` explicitly.

## 6. DFlash2 registration (`pins/dflash2.lock`, `tools/wildfire/dflash2_verify.py`)
Checkpoint `RadixArk/Qwen4-35B-A3B-Dflash2` revision `cb9d9b21871526620506c9a6fb4d3f5ffff1bdc7`, downloaded to `work/dflash2/` (gitignored): `model.safetensors` 790,326,352 bytes SHA-256 `50dd263ecee4e8e8ec26c1a7c3d3b9630450305483c35cad2f4b60cb7ad3dc9d` (equals the Hugging Face LFS oid), `config.json` `62812584…`, `README.md` `dce531bc…`.
`dflash2_verify.py verify work/dflash2` (exit 0): **81 tensors, 395,158,784 BF16 parameters**, every dtype BF16, the 81 names equal the set upstream's converter reads (6 global + 5 layers x 15), `fc.weight` shape `[2048, 10240]`, draft KV 5,120 B/token. Hash check against the lock passes.
Upstream integration (source-derived from `7896340` and `b26f3a3`, not run): `convert.py --drafter DIR --into PACK` stores the safetensors whole as section `dflash2` and records `meta.dflash2` (tensor offsets, block 8, mask token 248077, target layers 19/23/27/31/35, window 2048, causal, 16 q / 2 kv heads, head_dim 128, selector rank 256, top-k 16, two-tap grouped convs of group 16). Embedding and head are the target's. The windows and prompt chunks tap the stream mean of the completed target layers (each as the next layer's block input, the hc read's mixed rows); each kept row joins the drafter context (fc, hidden_norm, per-layer K/V into a ring of the sliding window), and a draft is one causal block from the anchor (anchor + 7 tokens) through five layers, scored by the target head and walked by the selector. Its draft chances feed the same draft-length rule as MTP. Selection: `--drafter dflash2|mtp`; with a `dflash2` section present and one card, DFlash2 is the **default** (`08b705d5`); with several cards MTP is the default and DFlash2 refuses `--gpu-mode split`. FOXFIRE keeps MTP default by passing `--drafter mtp` and by not attaching the section to R0. Upstream's own numbers (their host, not ours): structured output 1,028 vs 666 tok/s, conversation 500 vs 474, prose 363 vs 394; issue 1256 reports MTP faster at 96K (364.7 vs 340.4 tok/s). Unmeasured on this hardware. Memory cost beyond the 0.8 GB weights: draft KV 5,120 B/token times the ring window (2048 tokens) is about 10 MiB; the expert-cache VRAM trade-off (issue 1256) is not quantified.
