# PHOENIX A2: upstream reference

Date 2026-12-13. Basalt clone `/Users/celes/work/basalt-up`, `origin` = `github.com/jesdga95/basalt`.

## Release and main
- Latest tag: **v0.7.3** `fc721dec25adfb0ea7fb1dcbc2bd05c6508599af` (2026-12-10). Still the latest on 2026-12-13.
- Main pinned for PHOENIX: **`cd902c868f0fd4c909e325a3002ba929ee2e254a`** (2026-12-13 19:50 +0100, "docs: use WEBP instead of GIF in README (#2584)"), 420 commits after v0.7.3 and 630 after RC2's base `c696074aa` (v0.7.2). Diff v0.7.3..main: 1,081 files, +175,453 / −144,578.
- Flake attrs (branch `phoenix2` of this repo, worktree `.worktrees/phoenix2`): `basalt-phx-u073` (v0.7.3) and `basalt-phx-main` (main). Both are pristine upstream source with packaging-only changes (below).

## Upstream acquisition queue status (GitHub API, 2026-12-13)
All open, none merged: #2361, #2545, #2509, #2511, #2553, #2434, #2418. Nothing in the queue can be taken as "already merged"; each remains a port.
Merged since RC2's base and already carried locally (now free on main): #2194, #2219, #2232, #2251, #2252, #2253, #2284, #2385, #2387, #2123 (`LOCAL_PATCH_INVENTORY.md`).

## Relevant architectural changes on main (from source)
- KV formats: `--kv k8v5`, `k8v4`, `int8`, `nvfp4` are upstream; K8V5 prompt attention is still the older gather kernel (mode 7), not the v3 warp kernel (`ACCURACY_FACTORIAL.md`).
- KV streaming: main extends `--kv-resident` streaming (`cc48d62c6`: streamed q4_0/nvfp4 slots share batch windows, parallel resolve, PDL with the copy); it has no host pool, demand commit, ledger or CR-08 shared host chunks (CROWN's BASIN/CR-07/CR-08 stay non-redundant).
- QSA prompt scoring: the same cascade as v0.7.2 (BF16 MMA scorer, two-pass from 16,384 blocks, 3xTF32, FP32); the indexer header's batch-append invariance claim is unchanged.
- Serving: `basalt serve` runs `basalt doctor` checks first (driver and NVML via `dlopen`, cuBLAS 13 via `dlopen`, the Python environment against `uv.lock` exactly, the port, the model files) and refuses to start on any problem.
- Build: CMake syncs a uv `.venv` at configure (`cmake/python_env.cmake`, `-DBASALT_PYTHON_ENV=OFF` leaves it to the caller); `requirements.txt` is replaced by `pyproject.toml` + `uv.lock`.

## Packaging changes needed to run upstream under Nix (not engine changes)
1. `-DBASALT_PYTHON_ENV=OFF` (the sandbox has no network) and an install phase that copies `pyproject.toml`/`uv.lock` (`flake.nix` `phxNoUv`).
2. RUNPATH of `bin/basalt` gains `/run/opengl-driver/lib` and the CUDA 13.5 cuBLAS lib directory (upstream `dlopen`s NVML, the driver and `libcublasLt.so.13`; first build `bnd40p18…` refused to start: "no NVIDIA driver was found", "cuBLAS 13 did not load").
3. `patches/phoenix/packaging/0001`: `serve/doctor.py` accepts other versions of the locked packages when `BASALT_PYTHON_VERSIONS=any` (the serve environment has every package at a newer patch version, for example numpy 2.5.4 against 2.5.3; missing packages still fail).

| attr | store path | `bin/basalt` sha256 | status |
|---|---|---|---|
| basalt-phx-main (first build) | `bnd40p18…` | `d60363af…` | refuses to start (preflight); jobs `20261213-113938` (eq, passed by a weak grader with neither mode loaded, grader fixed), `-113939` (corpus, unsuccessful); the other four cancelled before running |
| basalt-phx-main | `/nix/store/ni2i5m87f35qnzipbbhn69xdpdyx77nl-basalt-qwen4-phx-main-0.7.3-cd902c8` | `159babea8ba0e017570c64de14452db4d1aa376f96b5700afa1890bfbd628503` | measured below |
| basalt-phx-u073 | `p1bck0x3…` | `cae4715d…` | built; not measured (main is the foundation candidate) |

## Measurements (pristine main against the deployed configuration, both R0M-KV, production line `--prefill 8192`)
Jobs: smoke `20261213-124424` (pass), D3 `-124426`, corpus `-124427/-124428/-124429`, stream `-124431`, mtbench `-124432` (all succeeded/pass); deployed-profile references: CR-15 Rp r1 to r3, A2 `Rp-corpus-r4` `20261213-113940`, `Rp-stream` `20261213-113945`. Raw: `results/phoenix/A2/`.

| measure | deployed (rc2 + `--prefill 8192`) | upstream main | ratio |
|---|---:|---:|---:|
| corpus validated | 147, 147, 147, 147 | 143, 144, 144 | −3 to −4 |
| corpus wall s | 334.3, 334.4, 333.0, 335.1 | 383.2, 375.9, 381.7 | 1.14 |
| tasks/GPU-h (median) | 1,582.6 | 1,358.2 | 0.858 |
| single-stream accepted tok/s | 703.5 | 753.3 | **1.071** |
| aggregate tok/s at 2 / 4 / 6 | 820.2 / 1,170.5 / 1,287.4 | 882.5 / 1,181.1 / 1,331.6 | 1.08 / 1.01 / 1.03 |
| prefill tok/s 32K / 100K | 37.8K / 36.8K | 39.7K / 38.0K | 1.05 / 1.03 |
| DFlash2 acceptance (single) | 74.0 % | 66.8 % | |
| mtbench | 22/22, decode 574 tok/s | 22/22, decode 413 tok/s, TTFT p95 0.207 s | 0.72 decode |
| greedy identity vs incumbent (D3, 70 rows) | 70 equal | 21 equal, 49 "differs, valid", 0 fail | numerics changed |

Per task against Rp r1: upstream gains 9 and loses 12 to 13 tasks (the same 9 gained in every run). Corpus validation was graded by `t2_taskdiff.py`.

Reading:
- Upstream's kernels are faster: +7.1 % single-stream, +1 to +8 % aggregate, +3 to +5 % prefill. Its numerics differ (49 of 70 greedy hashes) and its DFlash2 acceptance is lower on these probes.
- Upstream's serving loses on the corpus: wall +14 %, the same signature as an engine without the local one-part prompt read (`PROMPT_WHOLE`, patch c072w): B1's P00 without that flag also ran 398 to 402 s at 143 to 145. Upstream main reads a prompt beside running slots in 8,192-row parts.
- Upstream does not carry BASIN host tiering, CROWN elastic memory or prefix-reuse sharing (`LOCAL_PATCH_INVENTORY.md`): pristine main cannot be the default under the governing directive whatever its speed.

Next (A3 step 1): `basalt-phx-main-w` = main + the c072w port (`patches/phoenix/main-c072w`), to see whether upstream's faster kernels plus the deployed prompt scheduling beat the deployed engine on validated productivity.

## A3 step 1 pre-registration (before any `basalt-phx-main-w` job)
Question: does upstream main with the production one-part prompt read (U+W) give headroom over the deployed engine on validated productivity?
Jobs: corpus x3 and mtbench at the production line (`--prefill 8192`, `PROMPT_WHOLE=1`), same runner as A2.
- **Proceed with the full subsystem port** (BASIN, CROWN elastic memory, prefix reuse, AS-04 gates; `LOCAL_PATCH_INVENTORY.md` order) only if U+W's median tasks/GPU-h is above 1.02 x the deployed median (1,582.6) and its validated counts are not significantly worse (median >= 146, and McNemar against Rp r1 p >= 0.05 in every run).
- Otherwise the modernization is recorded as offering no measured net headroom on this workload at this pin, and the port is not started in this tranche (the inventory and the pinned attrs stay for the next upstream release).

## A3 step 1 results (U+W = `basalt-phx-main-w` `/nix/store/0zyc9d9n6b7siqjcifivn06p0j984x6c-…`, sha256 `fc17a80f3541c35dd7a6202aef9d252fdbed22ac7ee2b39b23d58ddedc0a47c6`; jobs `20261213-134834` smoke, `-134835/-134836/-134838` corpus, `-134837` mtbench; all succeeded/pass)

| measure | deployed | pristine main | U+W |
|---|---:|---:|---:|
| corpus validated | 147 x4 | 143, 144, 144 | **144, 144, 144** |
| corpus wall s | 333.0 to 335.1 | 375.9 to 383.2 | **320.4, 320.6, 322.3** |
| tasks/GPU-h (median) | 1,582.6 | 1,358.2 | **1,617.0 (1.022 x)** |
| mtbench | 22/22, decode 574 | 22/22, decode 413 | 22/22, decode 415.7, TTFT p95 0.210 s |
| busy SM clock median | about 2,752 MHz | | 2,617 to 2,632 MHz |
Paired against Rp r1: U+W gains the same 9 tasks and loses the same 12 in all three runs (McNemar p 0.66).

The one-part prompt read recovers all of main's corpus loss and turns it into +2.2 % productivity, but main's changed numerics validate 3 tasks fewer (deterministically, 144 in every run). **Decision (rule declared above): validated median 144 < 146, so the full subsystem port is not started in this tranche.** Main also decodes mtbench 28 % slower than rc2 (415.7 against 574 tok/s; not profiled). The pinned attrs (`basalt-phx-main`, `basalt-phx-main-w`), the packaging fixes and `LOCAL_PATCH_INVENTORY.md` remain as the base for the next upstream release.

## Tranche II: numerical attribution (pre-registered before any U+W−r job)
The eight commits named in the tranche II addendum (50e06f2, 93c829a, d42bd1a, c595b83, 0a68123, 8f2bb38, 40c4079, 8383c39; dated 2026-12-03 to 12-06) are all ancestors of rc2's base `c696074aa` (v0.7.2): rc2 already has them, so none separates rc2 from U+W.
Among the 625 non-merge commits rc2 lacks, `80b9e531f` (2026-12-09, "NVFP4 decode experts on CUDA0 run on the tensor-core tiles whichever tier holds the window's other experts") changes verify-window expert arithmetic on a single card whenever the all-resident graph is off: before it, those windows ran NVFP4 experts with the q8_1 (INT8-activation) dot; after it, on the FP4 tiles. Decode windows beside a prompt read (expert-cache slots lent) are exactly that case, which is the corpus's regime at six workers and fits U+W losing tasks only under concurrent load.
**Candidate U+W−r** = U+W + revert of `80b9e531f` (clean revert, 2 files). Jobs: smoke, corpus x3, stream. Rule (the A3 step-1 rule, unchanged): proceed with the subsystem port only if the median tasks/GPU-h > 1.02 x the deployed median (1,582.6) and the validated median >= 146 with McNemar against Rp r1 p >= 0.05 in every run. If U+W−r restores 147 but loses the speed, the speed came from the reverted change, and the port is not pursued this tranche.
**U+W−r result (2026-12-13).** Engine `/nix/store/vb312dccg911yl0l96x330wljab9cvj6-basalt-qwen4-phx-main-wr-0.7.3-cd902c8` (`bin/basalt` `ce59392a…6449`), R0M-KV, production line. Smoke pass; corpus r1 **144/185**, r2 **144/185** (wall 319.7 s on r2), the same validated task set as W r1 to r3 (9 only-W, 12 only-Rp; McNemar p = 0.66 vs Rp r1). **Rejected** (validated < 146). r3 and the stream job were cancelled once the mechanism was clear: both of `80b9e531f`'s changed conditions are inactive on this configuration (`tile_type` only changes when the all-resident graph is off, and the glue change only applies with experts in RAM, `vram < 0`); the engine log shows `100% VRAM resident: zero-doorbell graph` and `10240 resident experts`. The revert is a no-op here.
**What the evidence now localizes.** Fp (0.7.2 + c072 + the PROMPT_WHOLE patch, no other rc2 patch) validated the same 147 tasks as Rp in CR-15 (3/3 runs). So the 3-task gap between RC2 and U+W comes from upstream commits after 0.7.2 (630 commits to cd902c8, 158 first-parent commits touching qwen4exp or kernels), not from rc2's local patches. Task outcomes are deterministic per engine at the task level (Rp 147 x4 and W 144 x3 with identical sets, although only about 44/185 reply bytes repeat between runs), so a single corpus run discriminates a bisection point. Attribution A/B (`job_qsa_ab.sh`, rc2 vs U+W at spec 8 and spec 0, six frozen greedy requests) is queued to separate the prompt path from the decode/verify path before any bisection.
**Attribution A/B and bisection (2026-12-13).** `job_qsa_ab.sh`, six frozen greedy requests sent one at a time (`qsa_ab_client.py`), R0M-KV, production line; a point "equals rc2" when all six replies are byte-identical.
- rc2 at spec 8 equals rc2 at spec 0 (6/6). U+W differs from rc2 on 5/6 at both spec 8 and spec 0 with identical prompt token counts, and the 52-token JSON request differs at its first token: the change is in the base forward path, not in speculation or templates. The incumbent build `oc-c072w` (0.7.2 + W) equals rc2 (6/6).
- First-parent bisection of c696074aa..cd902c8 with the PROMPT_WHOLE port (the 0.7.2 patch where main's does not apply): commits 155 / 310 / 465 equal U+W; code commits 21 / 42 / 63 equal rc2; between 63 and 155, `cc48d62c6` equals rc2 and `641cb6f0d` equals U+W. Six commits remain; four are peer-card or prompt-split changes that a single card does not run. **The candidate is `631600e40` (2026-12-10, "NVFP4 verify and batch windows on the tensor-core attention")**: NVFP4 KV decode windows, solo and batched, move from the scalar FP32 chunk kernel `attn_chunk_v2<6>` to the tensor-core `verify_attn`, which decodes each 32-value block to FP16 tiles for the MMAs. Production runs `--kv nvfp4`, so every decoded token's attention changes; its own message reports the old path 5 to 8 % slower in batch decode, consistent with U's higher decode rate.
- Test (pre-registered here, before its runs): **U+W+a** = U+W with both NVFP4 dispatches in `qsa_dec_attn` and `qsa_dec_attn_seg` sent back to `attn_chunk_v2<6>` (`patches/phoenix/main-nvfp4-chunk-attn`, the fallbacks still exist in main). Attribution is confirmed if U+W+a's six replies equal rc2's. Then corpus x3 + stream under the unchanged rule (median > 1.02 x 1,582.6 tasks/GPU-h, validated >= 146 in every run, McNemar p >= 0.05 vs Rp r1 in every run); if it passes, the subsystem port proceeds with this one compatibility change.
**Attribution confirmed** (`job 20261213-192839-phx-wa-ab`): U+W+a (`/nix/store/33sagvshn225s4b2zpgapaibg88i05s5-basalt-qwen4-phx-main-wa-0.7.3-cd902c8`, `bin/basalt` `ea9f00b0…5556`) replies byte-identical to rc2 on 6/6. With the bisection (every point from commit 155 on equals U+W, every point up to `cc48d62c6` equals rc2), `631600e40`'s NVFP4 decode attention is the one change in the base path that separates U+W from RC2 on these requests.
**U+W+a result.** Corpus **147, 147, 147** (the same task set as Rp, McNemar p = 1.0; 71,896 completion tokens, Rp's exact count), wall 330.1 / 330.9 / 330.7 s: **tasks/GPU-h 1,603.0 / 1,599.2 / 1,600.3, median 1,600.3 = 1.011 x Rp**. Stream: single 737.4 (1.048 x), aggregate 866.6 / 1,196.9 / 1,340.0 (1.057 / 1.023 / 1.041 x), prefill at 32K/100K 38.5 to 39.5K vs 36.8 to 38.2K. **Rule: not met** (median 1.011 x is not above 1.02 x). One compatibility change recovers RC2's behaviour exactly, but upstream main without `631600e40`'s kernel is only 1.1 % more productive on the corpus than RC2, and main lacks the local subsystems the monster depends on (CROWN elastic memory and prefix reuse, BASIN resident bypass, AS-04 gates; `LOCAL_PATCH_INVENTORY.md`, all conflicting). The port is not started. U+W's own corpus advantage came partly from shorter generations (62,024 vs 71,896 completion tokens), not only from engine speed.
