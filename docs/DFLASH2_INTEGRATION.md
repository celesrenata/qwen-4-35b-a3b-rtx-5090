# DFlash 2 integration (OVERDRIVE phase 2, FEAT-003)

Scope: attach the pinned RadixArk DFlash 2 block drafter to our calibrated R0 pack without touching a target tensor, model the memory it adds, and prepare the qualification cells. Nothing here ran on a GPU. Evidence classes are named on every claim: **source-derived** (read from `work/upstream/basalt` at `bd262913` or from the pinned checkpoint), **measured bytes** (CPU, hashes recomputed), **engine-log claim** (a line the engine printed in Campaign O), **external claim** (a PR text or another host's numbers). No runtime dispatch, numerical correctness or performance fact about DFlash 2 exists yet; the cells in `results/wildfire/overdrive2/dflash2-cells.json` are what produces them.

## 1. The drafter and its settings

Checkpoint `RadixArk/Qwen4-35B-A3B-Dflash2` revision `cb9d9b21871526620506c9a6fb4d3f5ffff1bdc7`, verified by `python tools/wildfire/dflash2_verify.py verify work/dflash2 --json results/wildfire/overdrive2/dflash2-verify.json` (exit 0, VERIFIED, hashed): 81 tensors, 395,158,784 BF16 parameters, `model.safetensors` 790,326,352 B SHA-256 `50dd263e...dc9d`, the 81 names are exactly the converter's `wanted()` list, `fc.weight` is [2048, 10240]. **Measured bytes.**

Settings and where the engine takes them from. Every row is **source-derived**; the commits are `b26f3a34` (loader and drafter), `7896340a` (converter), `b29604b1` (range checks), and the default-drafter change `08b705d5`.

| Setting | Value | Source |
|---|---|---|
| Tapped target layers | 19, 23, 27, 31, 35 (zero-based). The drafter reads the *next* layer's block input (the hyper-connection read's mixed rows before attention), so layer l is read by layer l+1 | `tools/convert/dflash2_attach.py` `target_layer_ids`; `decode/dflash2.hpp` header comment; `Dflash2Drafter::tap_slot` |
| Layer range refusal | An index must be a non-negative integer with `index < n_layers - 1` (40 layers: 0..38), checked on the parsed magnitude before narrowing; settings outside `int` are refused, a list longer than the parser keeps is refused | `dflash2_checks.hpp` `dflash2_target_ok`, `num()` in `dflash2.cpp` (`b29604b1`); converter `0 <= t < n_layers - 1` |
| Block | 8 rows = the anchor + 7 proposals, so the verify window is 8 wide at most (`kVerifySegMaxT = 8`); the engine accepts 2..16 | `Dflash2Config::from_meta` (`block < 2 || block > 16`), `options.cpp` |
| Mask token | id 248077 `<|MASK|>`: a block is the target's embedding of the anchor, then of the mask token | `config.dflash_config.mask_token_id`, `dflash2.hpp` header |
| Sliding window | 2048 positions, every layer `sliding_attention`; the ring holds window + 64 = 2112 positions per layer so a block's own cells never cover a position the window still reads | `dflash2_attach.py` (refuses non-sliding layers), `load()` `cap_ = window + 64` |
| Selector | rank 256 (bilinear walk over predecessor and successor codebooks), top_k 16 candidates per row (limit `kLogprobMaxTop = 64`) | `dflash_config.selector_rank`, `selector_top_k`; `candidate_path` |
| Feature normalization | tap rows -> `fc` (all five taps side by side, K = 5 x 2048) -> `hidden_norm` RMS norm (eps 1e-6) -> per-layer `k_proj`/`k_norm`/RoPE and `v_proj` into the ring; the rows scored by the head go through `norm` | `dflash2.cpp` `commit`: `wg::pack`, `gemm(fc)`, `norm_pack(ln.ctx, hidden_norm_, ...)`; draft: `norm_pack(x_ + N, norm_, ...)` |
| Attention causality | `is_causal: true` in the config becomes `meta.dflash2.causal`; the block's own keys are causal when the drafter is | `gs.causal = c_.causal` in `draft()` |
| Convolutions | two-tap grouped dynamic convolution around attention and the MLP, group size 16 | `dflash_config.conv_kernel_size` (converter refuses anything but 2), `conv_group_size` |
| Shape | hidden 2048, 5 layers, 16 heads, 2 KV heads, head_dim 128 (engine requires 128), ff 6144, RoPE theta 1e7, plain RoPE over the whole head, SiLU MLP, no biases, no sinks | `from_meta`, converter refusals |
| Embedding and head | the target's own: the drafter has neither | `dflash2_attach.py` docstring; `bind(&native_head, ...)` |

Compiled and ran on a CPU: upstream's `qwen4exp_dflash2_checks_test` is one of the 102 `ctest -L cpu` tests that passed in the UPCPU build (FEAT-001 findings). That covers the host-side range and span checks, not the kernels.

## 2. The new pack, built as a separate artifact

The R0 pack is never opened for writing. Commands and results (exit codes in the commit message):

1. `shasum -a 256 work/packs/qwen4-radixark-nvfp4-text.basalt` = `6dd4272abd94d718be6436c9ebd5400fd3cc23f45afe9d4b64b940a0303f45aa` (44,442,523,556 B, inode 160661878, mtime 1796357971) before.
2. `/bin/cp -c R0 R0D` (APFS clone, instant, no extra blocks until written).
3. `python tools/convert/convert.py --drafter work/dflash2 --into R0D --undo-dir R0D.undo` from `work/upstream/basalt` with the main `.venv` (numpy, safetensors present; no other tool needed): exit 0, `done: ... 45241546237 bytes, 15 sections`. `append_section` writes the `dflash2` section and a new `meta` past the end of the clone and then replaces the header; `--roll-back` with the undo directory (`header.bin`, `meta.bin`) restores the clone bit for bit.
4. R0 hashed again: unchanged (same SHA-256, size, inode, mtime). R0D `7782d445f57e83cc30bf918ac26b823394cfed8b81aae50e16941c35a0952141`, 45,241,546,237 B. The `dflash2` section's table hash equals the checkpoint's `50dd263e...`.

`pack_equiv.py target-equiv R0 R0D --verify` (exit 0): every section other than `dflash2` and `meta` has equal size and table hash in both packs (13 sections: dense, dense.index, experts, experts.layout, gguf, hc8, mtp/dense, mtp/dense.index, mtp/experts, four tokenizer sections), with both files' bytes re-hashed; no section moved; `dflash2` is absent in R0 and present in R0D; the `meta` JSON differs only by the added `dflash2` key and one appended `sources` record. The test cases (`tests/wildfire/test_pack_equiv.py`, synthetic BASALTMF packs) cover equal-plus-dflash2, a requantized expert section, changed meta, an unexpected meta key, a rewritten `sources`, a missing section, `dflash2` already in A, and a lying table caught by `--verify`. Record: `results/wildfire/overdrive2/dflash2-pack.json`; identity: `identities.json` `pack.r0_dflash2`.

Pack equivalence is bytes, not behavior: the `df2-r0-*` cells (R0 vs R0D, `--drafter mtp`, same engine and flags) compare the outputs.

## 3. Which drafter is loaded, and what the inactive one costs

All **source-derived**, `qfn_run.cpp:67-76`, `sessions.cpp:394-425`, `weights.cpp:45-58`, `options.cpp:153-160`:

* The default on a pack that has both: `block = !dflash2.empty() && gpu mode != Split && (o.drafter == "dflash2" || (o.drafter.empty() && (one_card || !has_mtp)))`. The help text says dflash2 is the default on one card (`08b705d5`). So R0D with no `--drafter` runs DFlash 2. Every MTP or control cell therefore passes `--drafter mtp` explicitly, and a test asserts it for every cell of the file.
* `if (block) o.dflash2 = o.model; else if (has_mtp) o.mtp = o.model;`: exactly one drafter is loaded. `MtpDrafter::load`, its draft K/V and its plan bytes are all guarded by `!o.mtp.empty()`, and `Dflash2Drafter::load`/`plan_bytes` by `!o.dflash2.empty()`. With `--drafter dflash2` the 279 MiB MTP head (engine-log claim, Campaign O: `basalt mtp: draft layer loaded, 279 MiB of VRAM`) and the MTP draft K/V (3,552 + 705 N, measured) are **not allocated**; with `--drafter mtp` the 790 MB DFlash 2 weights, rings and lanes are not allocated. The pack file still holds both sets of weights on disk; only the device allocations differ.
* `--serve` with `--spec 0|1` clears both drafters; generate mode with `--spec 0` skips the load (`o.spec >= 2` guards). A cell with `--spec 0 --drafter mtp` loads no drafter.
* `--drafter dflash2` on R0 fails at start (`has no dflash2 section`); `--drafter dflash2` with a layer split fails; the cells never ask for either.
* Runtime confirmation needs the `df2-alloc-*` cells (load VRAM lines and nvidia-smi plateaus).

## 4. Capacity model

`tools/wildfire/dflash2_capacity.py` (tests: `tests/wildfire/test_dflash2_capacity.py`). Sizes read from `Dflash2Drafter::plan_bytes` and `load`:

* Weights: the 790,326,352 B section, read whole to the device (BF16). With `--dflash2-weights nvfp4` (PR 1341) the seven big projections per layer become NVFP4 planes (`rows x K / 64 x 36` B) and `fc` plus the convolutions Q8_0 (`rows x K/32 x 34`): the section becomes 421,686,352 B, **368,640,000 B (351.6 MiB) less**. PR 1341 claims 306 MiB net of the rounded formats' own workspace (**external claim**); the two are consistent (the gap is workspace, which depends on the SM count and is not derived here).
* Draft KV: 5,120 B per position (5 layers x 2 (K,V) x 2 KV heads x 128 x 2 B, 16-bit). The ring is bounded at window + 64 = 2112 positions per layer, **per session**: 10,813,440 B (10.3 MiB) per slot, independent of context length, `--batch N` slots hold N ring sets. The 2048-position window is the whole draft cache at any context.
* Feature buffers: each of two lanes holds taps (2048 rows x 5 layers x 2048 x 4 B = 83,886,080), a BF16 `act` copy (41,943,040), `ctx` (16,777,216), `kb` and `vb` (2,097,152 each) and `pos3` (24,576): 146,825,216 B per lane, 293,650,432 B for two.
* **Planner finding (source-derived, unmeasured):** `plan_bytes` counts `kTapRows x targets x n_embd x (4 + 2)` = 125,829,120 B once, plus a 64 MiB slack. `load` allocates two lanes with `ctx`/`kb`/`vb` as well: 100,712,448 B more than planned after the slack. A card with less than that margin free after planning could fail in `load` with `out of device memory for its rings and scratch`. The cells record the load VRAM lines to confirm.
* Verification workspace for width 8: `lane_workspace` (window-GEMM partials and tickets per call shape) depends on the device's SM count; not derived. The head's 2-bit screening copy of the Q8_0 head (`q80_screen`) and its top-k scratch scale with the head rows (248,320); also not derived here. Both are inside the measured load VRAM the `df2-alloc-*` cells record.
* Target side: the verify window at width 8 uses the same verifier workspace as MTP at its default `--spec 8` (`kVerifySegMaxT`), so no additional target-side allocation is predicted; unmeasured.

NVFP4 KV equations (measured, Campaign O o-05, exact over 8K-64K): main 73,575,424 + 7,310 N B, MTP draft 3,552 + 705 N B. Interaction with the native NVFP4 KV format (**source-derived**): the DFlash 2 ring is `uint16_t` (`Ring { uint16_t *k, *v }`) and no `--kv` value reaches `Dflash2Drafter`, so it does not follow `--kv`. The main KV format only changes how large the target cache is; the drafter's input is the tapped hidden state, not the KV. The MTP's draft KV is built by the engine with its own format choice (`kv_alloc.py` MTP_FALLBACK).

DFlash 2 (BF16, one session) minus MTP head and draft KV, bytes known from source/measurement (weights + rings + two lanes against 279 MiB + 3,552 + 705 N):

| weights | sessions | positions | DFlash2 weights | rings | 2 lanes | DFlash2 known total | MTP head + draft KV | DFlash2 - MTP | main NVFP4 KV |
|---|---|---|---|---|---|---|---|---|---|
| bf16 | 1 | 8,192 | 753.7 MiB | 10.3 MiB | 280.0 MiB | 1,044.1 MiB | 284.5 MiB | 759.6 MiB | 127.3 MiB |
| bf16 | 1 | 32,768 | 753.7 MiB | 10.3 MiB | 280.0 MiB | 1,044.1 MiB | 301.0 MiB | 743.0 MiB | 298.6 MiB |
| bf16 | 1 | 131,072 | 753.7 MiB | 10.3 MiB | 280.0 MiB | 1,044.1 MiB | 367.1 MiB | 676.9 MiB | 983.9 MiB |
| bf16 | 1 | 1,572,864 | 753.7 MiB | 10.3 MiB | 280.0 MiB | 1,044.1 MiB | 1,336.5 MiB | -292.4 MiB | 11,035.2 MiB |
| bf16 | 6 | 8,192 | 753.7 MiB | 61.9 MiB | 280.0 MiB | 1,095.6 MiB | 284.5 MiB | 811.1 MiB | 127.3 MiB |
| bf16 | 6 | 32,768 | 753.7 MiB | 61.9 MiB | 280.0 MiB | 1,095.6 MiB | 301.0 MiB | 794.6 MiB | 298.6 MiB |
| bf16 | 6 | 131,072 | 753.7 MiB | 61.9 MiB | 280.0 MiB | 1,095.6 MiB | 367.1 MiB | 728.5 MiB | 983.9 MiB |
| bf16 | 6 | 1,572,864 | 753.7 MiB | 61.9 MiB | 280.0 MiB | 1,095.6 MiB | 1,336.5 MiB | -240.9 MiB | 11,035.2 MiB |
| nvfp4 | 1 | 8,192 | 402.2 MiB | 10.3 MiB | 280.0 MiB | 692.5 MiB | 284.5 MiB | 408.0 MiB | 127.3 MiB |
| nvfp4 | 1 | 32,768 | 402.2 MiB | 10.3 MiB | 280.0 MiB | 692.5 MiB | 301.0 MiB | 391.5 MiB | 298.6 MiB |
| nvfp4 | 1 | 131,072 | 402.2 MiB | 10.3 MiB | 280.0 MiB | 692.5 MiB | 367.1 MiB | 325.4 MiB | 983.9 MiB |
| nvfp4 | 1 | 1,572,864 | 402.2 MiB | 10.3 MiB | 280.0 MiB | 692.5 MiB | 1,336.5 MiB | -644.0 MiB | 11,035.2 MiB |
| nvfp4 | 6 | 8,192 | 402.2 MiB | 61.9 MiB | 280.0 MiB | 744.1 MiB | 284.5 MiB | 459.6 MiB | 127.3 MiB |
| nvfp4 | 6 | 32,768 | 402.2 MiB | 61.9 MiB | 280.0 MiB | 744.1 MiB | 301.0 MiB | 443.0 MiB | 298.6 MiB |
| nvfp4 | 6 | 131,072 | 402.2 MiB | 61.9 MiB | 280.0 MiB | 744.1 MiB | 367.1 MiB | 376.9 MiB | 983.9 MiB |
| nvfp4 | 6 | 1,572,864 | 402.2 MiB | 61.9 MiB | 280.0 MiB | 744.1 MiB | 1,336.5 MiB | -592.4 MiB | 11,035.2 MiB |


Reading the table: DFlash 2 costs about 0.7 to 0.8 GiB more VRAM than the MTP at 8K to 128K (BF16 weights), about 0.3 to 0.45 GiB more with NVFP4 projections, and its draft cache does not grow with context while the MTP's draft KV does (705 B per position). They cross at about 1.14 M positions for BF16 and one session; at 1,572,864 positions DFlash 2 uses 0.24 to 0.64 GiB less than MTP. The main NVFP4 KV (11 GiB at 1,572,864 positions) dominates there, so the drafter choice moves the 1.5 M capacity by under 6%, and below 128K it costs capacity. Per-session rings add 10.3 MiB per slot. Capacity at 128K for DFlash 2: 1,044 MiB drafter + 984 MiB main KV (one session). Not measured: the two lanes' padding, workspaces, the screen; the `df2-alloc-*` cells give the measured load VRAM to replace those terms.

## 5. PR 1341 (NVFP4/Q8 projections of the drafter) and PR 1303 (community row)

**1341** is merged and in the pin (UP). The flag is `--dflash2-weights bf16|nvfp4` (`flags.cpp`; **default nvfp4 at `bd262913`** (`options.hpp:87`, upstream commit `a904ebd2`), not bf16 as the PR 1341 text said: correction of FIREBREAK, `docs/FIREBREAK_DFLASH2_RECOVERY.md` section 1): `Dflash2Weights::Nvfp4` rounds q, k, v, o, gate, up, down to NVFP4 planes from their Q8_0 and `fc` plus the convolutions to Q8 at load, selector stays BF16 (`dflash2.hpp`), and logs `dflash2: projections rounded at load to NVFP4 (fc and convolutions Q8)`. It is reused, not duplicated. The pack and every target tensor are untouched (load-time, in device memory): `dflash2-pack.json` proves R0 unchanged and R0D target-equal. The header comment says rounding "changes the drafts" and that "the memory the rounding frees can move the expert tiers and conversation caches, and with them the output", so the cell compares output and VRAM against BF16 DFlash 2 with the same placement. Cells: `df2-r0d-d8w4-coding8K-up` (kind `dflash2-pr1341`, `qualify_after` the BF16 `d8` cell) and `df2-alloc-d8w4-*`. The 2% decode and 306 MiB figures are external claims (RTX 5080).

**1303** is merged as a data file, not code: `docs/community/runs/qwen4-35b-a3b/e9d9f84496d1.json` (submitter Giveen, commit `9de6226b27`, RTX 5090 475 W, 247 GiB RAM, Core Ultra 9 285K, NVFP4, `kv int8`, `engine_args: --gpu 0 --max-context 66661 --kv int8`): decode 783.8 tok/s (conv 507.7, struct 1040.2, prose 403.8), acceptance 74.6 / 96.2 / 66.4 %, mean draft length 2.1 / 6.6 / 1.4, prefill 15,243 tok/s at 16K and 18,102 at 64K. These numbers are **external claims about another host**. The preset is `basalt-bench --community` (preset `community-1`): fixtures `data/bench/{conv,struct,prose}.ids` (conv 1200 new at T 0.6, struct 8192 new greedy, prose 1200 new at T 0.6), a 16,384 and a 65,536 token prefill, each in a fresh engine process, drafting at the engine default (which on R0D is DFlash 2). The community mode takes only `--model --submitter --community-dir --fixtures --logs` and refuses a row when experts would be read from the SSD (it may refuse on this host). The reproduction cells `df2-pr1303-{community,mtp,dflash2}-up` run `bin/basalt-bench` of the UP store path (SHA-256 `df4b69ba...` recorded in `identities.json`), tagged secondary; the non-community cells pass the same engine args after `--` plus `--drafter mtp|dflash2`. The headline metric stays validated tasks per GPU-hour; struct-fixture tokens/s is never reported as coding throughput. The fixtures are the upstream repository's `data/bench` (not committed here); the cells name `${FOXFIRE_REPO_ROOT}/third_party/upstream-bench-fixtures`, which FEAT-009 stages from `work/upstream/basalt/data/bench`.

## 6. Qualification cells

`results/wildfire/overdrive2/dflash2-cells.json`, generated by `tools/wildfire/gen_dflash2_cells.py` (drift-tested), 85 cells, all validate through `o2_cells.py`. Engine key UP only: FEAT-001 decided no repin and no UP2; UP135 (CUDA 13.5, FEAT-005) is listed in `pending_engine_keys` and the generator emits the same cells for it when `identities.json` has it. Every cell is a comparison cell with the four PR 1337 controls and declares its workload (prompt ids SHA-256, prompt tokens, max new, end reason, `--spec`, `--drafter`, prompt lookup; `max_verify_width` 1 for `--spec 0`); the verify width cap of the other arms is source-derived (`normalize_speculation_options`: lookup on and spec >= 2 gives `min(spec + 2, 8)`, lookup off gives `spec`) and asserted as an upper bound on the draft log's largest W.

| Family (kind) | Cells | Question |
|---|---|---|
| `dflash2-arm`, `dflash2-pr1341` | 53 | engine UP x pack R0D x arms `s0`, `mtp2` (Campaign O: cap 4), `mtp4`, `mtp8`, `mtp2nl`, `mtp8nl`, `d8`, `d6`, `d4`, `d2`, `d8nl`, `d4nl`, `d2nl`, `d8w4` at coding 8K (14 arms); core arms `s0 mtp2 mtp8 d8 d4` at coding 32K, coding 128K (`--kv nvfp4`), structured 8K, reasoning 8K, tools 8K, conversation (51 tokens); `s0 mtp8 d8` at structured/reasoning/tools 32K. MTP vs DFlash2 per workload class and context (group `sel-<class>-<ctx>`), supported depths (`depth-coding-8K`), lookup off/on |
| `dflash2-pack-neutrality` | 3 | R0 vs R0D with `--drafter mtp`: the added section does not change MTP or no-spec outputs |
| `dflash2-kv` | 3 | `--kv nvfp4` against fp16 per arm at 8K (NVFP4 KV and the fixed 16-bit ring) |
| `dflash2-alloc` | 12 | `s0`, `mtp8`, `d8`, `d8w4` x {8K fp16, 128K nvfp4, 128K fp16}: load VRAM lines and nvidia-smi plateaus; whether `--drafter dflash2` removes the MTP head and draft KV |
| `correctness` | 2 | `df2-tf-up-c256-t1/t8`: FEAT-001's teacher-forced protocol (control's 128 ids) at window 1 with `--drafter mtp` against window 8 with `--drafter dflash2` |
| `dflash2-server`, `-reference` | 9 | FEAT-002 harness on R0D: seq-long-then-short, spec-rejection (natural), spec-rejection-forced (`--spec-corrupt 3`), eos, cache-reuse, cancel-slot-reuse, six-sessions, long-retrieval; reference = same engine `--spec 0 --drafter mtp`, one fresh server per request |
| `dflash2-pr1303` | 3 | secondary community-preset reproduction (section 5) |

Acceptance items and where each is evidenced:

* *Auxiliary feature extraction and layer selection*: source-derived (section 1), host checks in the UPCPU test, and at runtime only through acceptance on the `d*` cells at 8K to 128K (a wrong tap makes acceptance collapse); the engine has no tap dump, so there is no direct runtime check, said plainly.
* *Feature normalization, draft window and KV state*: source-derived; runtime proxy is acceptance beyond the 2048 window (8K, 32K, 128K cells against the short conversation cell) and the six-sessions and cancel-slot-reuse server cells (per-slot rings).
* *Rejection and rollback, EOS*: `df2-srv-spec-rejection-*`, `df2-srv-eos-up`: token-exact to the non-speculative reference of the same engine and pack.
* *Target sampling equivalence*: `d*` cells compared with the `s0` cell of the same engine and pack; a first difference is classified with the teacher-forced pair, never assumed (FEAT-001: UP differs from the control at index 20; cause undetermined, see docs/UPSTREAM_DIVERGENCE.md).
* *NVFP4 KV*: the `dflash2-kv` cells and the 128K cells.
* *Spec-counter parsing*: the draft-log line writers (`session_engine.cpp:1039`, `batch_round.cpp:352`) print `W T accepted from_sfx pre window post [confidences]`, the format `spec_counters.parse_draft_log` already reads; the DFlash 2 path has no separate writer, so `spec_counters.py` is unchanged. The one difference: `report.cpp` prints the `mtp ... ms/round drafting` line only for the MTP, so for DFlash 2 the draft log's `pre_ms` is the only runtime figure for drafting latency.
* *Complete round and committed tokens*: each speculative cell records round duration (pre + window + post) and committed tokens per round (accepted + 1). Throughput requirement as a computed field: tokens/s = committed per round / round seconds; 412 tok/s at a 5.02 ms round needs 2.068 committed per round, 600 tok/s needs 3.012. These are requirements, not predictions.

est_s and worst_s of the cells are assumptions (nothing ran); the file's total is about 1.6 h estimated and 5.2 h worst case, dominated by the server reference (one start per request) and the PR 1303 bench cells.

## 7. Design notes: adaptive depth and workload-dependent drafter selection (later candidates, no code)

* Depth: the engine already sizes each window by the drafts' joint chance against a per-request threshold (`--spec` is the cap). A DFlash 2 block always costs one drafter forward for 7 proposals regardless of how many are verified, so the useful knob is the verify width, not the drafting depth. Candidate: choose the cap from the measured cost per width W (draft log `window_ms` by W) and the acceptance by position. The `depth-coding-8K` cells give those curves.
* Selector: the community report (PR 1303 text, external) that DFlash 2 loses to MTP at long context is the hypothesis the `sel-*` groups at 8K, 32K and 128K test. If it holds, a per-request selector would pick MTP past a context threshold. Both drafters cannot be resident without paying 0.75 GiB (section 4); selection at server start per route or per model deployment, not per request, avoids that, and per-request selection would need both loaded or a reload. No such feature exists upstream: `--drafter` is fixed at start.
* Candidate for a later step only after the cells show a workload where each wins.

## 8. Not reached

* Every runtime fact: dispatch, acceptance, round time, VRAM plateaus, equivalence (all need a window).
* Lane workspace and screen bytes (SM-count and kernel-constant dependent).
* A direct runtime check of the tapped layers and normalization (no engine dump).
* `UP135` cells (FEAT-005 has not produced the engine).
* Long conversation corpus: only the 51-token multi-turn prompt exists.
