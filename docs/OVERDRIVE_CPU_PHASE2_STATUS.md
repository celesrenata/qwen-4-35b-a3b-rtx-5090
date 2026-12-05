# OVERDRIVE CPU phase 2: status (DRAFT written by FEAT-009; the staging step completes it)

Branch `overdrive-cpu-phase2` (base `427b198`), nothing pushed. Every item below was done on the CPU: no GPU, engine, `ncu`, `nsys` or microbenchmark ran on esnixi, `inkling2-rtx` was not touched (FEAT-009 read `systemctl show` only: `ActiveState=active`, `MainPID=2318374`, equal to `results/wildfire/overdrive2/prod-start.json`), no authorization is recorded, no window ran. Engine builds ran on gremlin-1 as a compile host only (sm_120 pinned; its GPU is not used). Evidence classes stay separate in every cell and document: source-derived, compiled, engine-log claim, runtime dispatch, measured numerical correctness, qualified performance. Everything here is source-derived or compiled; nothing is measured.

## Delivered, by feature and by the owner's priorities

| Feature | Owner item (brief numbering as in plan.md) | Delivered | Evidence class | Where |
|---|---|---|---|---|
| FEAT-001 | priority 6 (upstream correctness), (a) | pins of PRs 1349, 1292, 1337, 1341, 1293, 1284, 1227, 1303 (all merged into `bd262913` except docs-only 1337): **no repin, no UP2**, `UP 91d60ed1` stays primary; token-20 divergence classified from existing evidence (index 20, placement equal, not a chunk or lookup difference); hc contract models (control versus UP differ by at most 1.9e-7 relative L2 per read: rounding noise, not a candidate cause by itself); 38 teacher-forced and free-running correctness cells; patch 0011 (opt-in switch for the fused hc read and the mid chain) and engine UPDIAG; D1-D7 resolved or turned into cells | source-derived, compiled | `docs/UPSTREAM_DIVERGENCE.md`, `docs/UPSTREAM_PRS_PHASE2.md`, `results/wildfire/overdrive2/correctness-cells.json` |
| FEAT-002 | priority 2 (server concurrency, cache, slot reuse) | `server_regress` harness (11 scenarios, fresh-server reference, workload-identity check) proven on a stub with six injected bugs; PR 1349 reused-slot scenario; O-02 correction notes (that comparison was a 33-token prompt, 54 generated tokens, `end=stop`; the +47% holds for that workload only); GHOSTWIRE mixed-residency cells (`--expert-cache 4096`) | source-derived (stub-tested) | `tools/wildfire/server_regress*`, `results/wildfire/overdrive2/server-cells.json` |
| FEAT-003 | priority 1 (DFlash2) | checkpoint verified; **R0D pack** (R0 plus the dflash2 section, `pack_equiv target-equiv` EQUAL on 13 sections, R0 unchanged); capacity model; 85 cells (arms, depths, 32K, 128K NVFP4 KV, PR 1341 NVFP4 projections, PR 1303 community benchmark) | source-derived, compiled | `docs/DFLASH2_INTEGRATION.md`, `results/wildfire/overdrive2/dflash2-*.json` |
| FEAT-004 | priority 3 (speculation EOS and depth) | EOS simulator with property tests, server DONE-line accounting, depth yield MODEL (labelled), 141 cells including server 8K/32K/128K with allocation fit | source-derived, model | `tools/wildfire/spec_sim.py`, `docs/SPECTRE_COUNTERS.md`, `results/wildfire/overdrive2/spec-cells.json` |
| FEAT-005 | amendment 01 sections 5 and 8 (CUDA 13.5, device-planned MoE, prefill) | **UP135** built (CUDA 13.5 package set, same series); static SASS audit (cannot rank 13.5); PR 1293/1284 and 1227 presence checks; `task_eval.py` task-quality validators; 40 cells | compiled, source-derived | `results/wildfire/overdrive2/up-cuda135-static.json`, `cuda135-cells.json`, `prefill-quality-cells.json` |
| FEAT-006 | (b) Nsight Compute redesign | chain A (graph probe), B (eager probe with NVTX/launch skip), C (isolated real-shape replay programs, engine NCUREPLAY); limits derived from measured startup, no blind timeouts; 11 cells | compiled, source-derived | `docs/NCU_REDESIGN.md`, `results/wildfire/overdrive2/ncu-cells.json` |
| FEAT-007 | amendment 01 section 7 (allocation, Four Over Six, FP8 indexer) | allocation breakdown from source: 7,310 B per position = 5,760 + 1,280 + 270 confirmed, indexer keys are inside the equation; FreeToken 981 read; engines UPKVREPORT (0006), UPF6 (0010), UPKV; f6 golden vectors (692, 0 failures in the host test build); FP8 indexer arithmetic on synthetic data; 23 cells. **Patch 0009 (FP8 indexer) not reached** | compiled, source-derived | `docs/HAWKEYE_ALLOCATION.md`, `results/wildfire/overdrive2/kv-cells.json` |
| FEAT-008 | priority 4 (expert end-to-end benchmark) | Option A harness with four arms, routing-occupancy patch 0007 (engine OCC) and bench patch 0008 (engine E2E), float64 comparator and crossover report on the CPU, one cell | compiled, source-derived | `docs/TENSORFIRE_E2E_PLAN.md`, `results/wildfire/overdrive2/expert-cells.json` |
| FEAT-009 | amendment 01 section 9 | Campaign Q (below), `serve_stdin.py` (stdin feeder for teacher-forced cells), `closure_manifest.py` and eight new closure manifests, owner request | source-derived | `tools/wildfire/gen_campaign_q.py`, `docs/OVERDRIVE_CAMPAIGN_Q_REQUEST.md` |

Amendment 01: section 1 (UP primary, control immutable) and 2 (correctness first) drive the Q order; section 3 (workload identity) is in every cell and the O-02 correction is appended to the O request and results documents; section 4 (DFlash2) is FEAT-003 and q-02; section 5 (CUDA 13.5 as the preferred candidate on UP) is UP135 and q-05 (reserve); section 6 (Nsight Compute redesign, isolated privileged profiling preferred) is FEAT-006 and q-08a/b/c (reserve); section 7 is FEAT-007; section 8 (GHOSTWIRE mixed residency, prefill quality) is the server-cells ghostwire cells and q-05b; section 9 is the Q order. Amendment 02: the PR pins and the no-repin decision are FEAT-001 step 0b; FreeToken 981 and the FlashInfer items are registered in `pins/upstream.lock`.

## New identities (compiled on gremlin-1, CUDA 13.3 unless stated, never run on a GPU)

| Key | Store path | `bin/basalt` SHA-256 | NAR hash | Series |
|---|---|---|---|---|
| A | `/nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2` | `2a4a5a79920ab250a1896b358d7673bc927714f86364044af5f1db070e2a8c7a` | filled at staging | patches/basalt/series |
| B | `/nix/store/5c5m225dhrflyzigmwx4l4if8kmm7m33-basalt-qwen4-0.6.2` | `86a4db349a6b9a650c88dc98c7e1a240e949fc3688cb8b2ecd44eafdb9b74c75` | filled at staging | patches/basalt/series |
| GW | `/nix/store/z25giglsyc3ylz4v1rdc5f7akk3p6hmk-basalt-qwen4-ghostwire-candidate-0.6.2` | `717facadc6a7767c6b264b65fc11ef4a396aac0183e5500854e334255c92bf29` | filled at staging | patches/basalt/series.ghostwire |
| UP | `/nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2` | `91d60ed11deef05c25f1241d3b792dcdbb13ec00155fab7f1769d5dda8e4f90b` | sha256-aJsZN/M0Q9M348UwSak7XED2d3dyguRshkl/C2x69VM= | patches/basalt/series.upstream |
| UP135 | `/nix/store/75np072xir82yxc096nkr86yiqi6wpa4-basalt-qwen4-upstream-assimilation-cuda135-0.6.2` | `e631ccfc2bc4c582756eba25134b059956dcdbfc5cf1c6838f3dd4159c470e79` | sha256-i2xJVU/M46YueVLiu7A69ViwGzYTTf7WRY/Y5NZOqvM= | patches/basalt/series.upstream |
| UPDIAG | `/nix/store/ysbdnjbczs17ym7d8ndfp4hv73dcn07f-basalt-qwen4-upstream-diag-0.6.2` | `3c730a72e780b01ea154b8f99180c57fee0c3dfedb6b7b1cc68a83abb3c59230` | filled at staging | patches/basalt/series.upstream-diag |
| UPCPU | `/nix/store/d4icavbp5rx3jhpb4vnw697fccxgkizs-basalt-qwen4-upstream-cpu-tests-0.6.2` | `05c08c48e7a37e661a78989c222c0eb88a6026a9a901fc4a24d7a3a8aa565587` | filled at staging | patches/basalt/series.upstream |
| NCUREPLAY | `/nix/store/f9ff4x7b3y24jkia5yvmb78mrhmlkxdv-basalt-qwen4-ncu-replay-0.6.2` | `b2cbeebdf4f82658f49cb11f4f62e646f9ad690c5c2e1a421f9048627d5d35fe` | sha256-1DS9/bAXjXVlaokgVUE1NL6BImbmfLq59Tkuk5GQAII= | patches/basalt/series.upstream |
| UPKVREPORT | `/nix/store/1155khrcpwnkp8pg0rwx8s2dixa3vb5l-basalt-qwen4-upstream-kvreport-0.6.2` | `7124ced26e117b87acad649075847fe509bc4aa6a20a8075248df644856acadf` | filled at staging | patches/basalt/series.upstream-kvreport |
| UPF6 | `/nix/store/3vjwi1013bdahzrydiqal6zqkqmhzgpv-basalt-qwen4-upstream-f6-0.6.2` | `48634215a609ebba4fba730d72a6048967b1fead01f907952eac044bfa4bd40a` | filled at staging | patches/basalt/series.upstream-f6 |
| UPKV | `/nix/store/s65wg58sypdbwhqhw8d6x4q0zpw5my2d-basalt-qwen4-upstream-kv-0.6.2` | `506e2bb1c655a5b5cb724482c213356fb9c448c7f9dd7f6725a74c19d79d55f0` | filled at staging | patches/basalt/series.upstream-kv |
| OCC | `/nix/store/6mdciwwf9pfsrmgmdmywrdp7jyykivj8-basalt-qwen4-upstream-occupancy-0.6.2` | `38e9dd565748ce46665637c91a5461ab728640f7ebaa9132606558017893a3ba` | sha256-MBpJIjmnD0KUGC4kdWerDWznBdiqc3h4Nd7rENXauxw= | patches/basalt/series.upstream-occupancy |
| E2E | `/nix/store/vm01f9yigxq5lqk1avqn418ng649gq72-basalt-qwen4-expert-e2e-0.6.2` | `2d3cfe6229d9531dae2900f04d870604c27d2bdd5149d8533017aaa2c65a493b` | sha256-7c5OYt0h5vOPw2vT1GxOoEHmu7M2+RY6WWnLqPocb0A= | patches/basalt/series.upstream-e2e |

Packs: R0 `work/packs/qwen4-radixark-nvfp4-text.basalt` SHA-256 `6dd4272abd94d718be6436c9ebd5400fd3cc23f45afe9d4b64b940a0303f45aa` (44,442,523,556 B, unchanged); R0D `work/packs/qwen4-radixark-nvfp4-text-dflash2.basalt` SHA-256 `7782d445f57e83cc30bf918ac26b823394cfed8b81aae50e16941c35a0952141` (45,241,546,237 B; host copy and hash: filled at staging). Closure manifests (`results/wildfire/closure/*-closure-manifest.txt`, 18 store paths each, written from `nix path-info -r --json` on gremlin-1 by `closure_manifest.py write`, format byte-identical to the Campaign O manifests): upstream-diag, upstream-cuda135, ncu-replay, upstream-kvreport, upstream-f6, upstream-kv, expert-e2e, upstream-occupancy. None of the new closures is on esnixi: the staging step runs `nix copy`, then `nix path-info -r --json` there and `closure_manifest.py check`; NAR equality on both stores is the identity proof. Engine OCC (routing occupancy) is built but no Q plan uses it (measured occupancy needs an engine run, then `gen-routing --occ-log`). Host SHA-256 of the committed manifest, archive, tree digest and every host plan hash: filled at staging.

## Campaign Q (GPU cells ready)

Two windows of 2,700 s, plans filled strictly in the owner's priority order by the controller's full-budget admission; the first plan that fits neither window and everything after it is a reserve plan (generated, hashed and rehearsed through the real controller with stub engines; not requested). Window 1 at its worst case: 2,668.0 s (slack 32.0 s); window 2: 2,576.0 s (slack 124.0 s).

| Plan | Placement | Steps | Worst case | Admission needs | Precomputed hash |
|---|---|---|---:|---:|---|
| `q-01-upstream-correctness` | window 1 | 12 | 1,254 s | 1,421 s | `16cc9468fbdc656b` |
| `q-02-dflash2` | window 1 | 8 | 840 s | 1,007 s | `a066ac05ac4c8953` |
| `q-03-longctx-speculation-8k` | window 2 | 6 | 950 s | 1,118 s | `7ef0b50789fa159f` |
| `q-04-multisequence-state-cache` | window 2 | 4 | 1,050 s | 1,218 s | `d4f05407462a0213` |
| `q-05-upstream-cuda133-vs-135` | reserve (not requested) | 10 | 1,050 s | 1,217 s | `73c1fbec11f70cec` |
| `q-05b-prefill-quality` | reserve (not requested) | 5 | 1,020 s | 1,188 s | `d3d425d2fdd9bb55` |
| `q-06-kv-allocation-components` | reserve (not requested) | 7 | 720 s | 887 s | `256202fd993a0d51` |
| `q-07-four-over-six-numerical` | reserve (not requested) | 10 | 930 s | 1,097 s | `cb95ba1f718c72d7` |
| `q-08a-ncu-graph-probe` | reserve (not requested) | 2 | 160 s | 327 s | `c39fb6e2e13f2e39` |
| `q-08b-ncu-eager-probe` | reserve (not requested) | 3 | 280 s | 447 s | `c412e62f2953bac2` |
| `q-08c-ncu-kernel-replay` | reserve (not requested) | 5 | 350 s | 517 s | `827ac45654905b12` |
| `q-09-expert-e2e-benchmark` | reserve (not requested) | 2 | 710 s | 877 s | `0509173991c178db` |

363 cells exist in `results/wildfire/overdrive2/*-cells.json`; 54 of them plus 3 derived q04 cells are in plans, 24 of those in the requested windows. The matrices stay preserved (`preserved_matrices` in the manifest). The full speculation matrix (141 cells) is NOT executed first, as directed: Q takes the highest-value cells of each stage.

## The six skipped tests (unchanged since FEAT-001; names and reasons from `pytest -rs`)

| Test | Reason | Unresolved correctness dependency? |
|---|---|---|
| `tests/quantize/test_decode_output.py:22` | pack not present (it looks under the worktree, not the main checkout) | no: environment of the worktree |
| `tests/quantize/test_f6_contract.py:134` | no RATFIRE copies of `kv_fp4.cuh` present | no for Q; the Four Over Six writer is checked by the new f6 golden test (692 vectors) |
| `tests/quantize/test_leak_check.py:44` | `FOXFIRE_CALIBRATION_JSONL` and `FOXFIRE_HELDOUT_HASHES` not set | no: calibration data hygiene, outside this campaign |
| `tests/quantize/test_modelopt_adapter.py:110` | RadixArk checkpoint not present | no: the pack is the calibrated artifact under test |
| `tests/quantize/test_prompt_parity.py:57` | checkpoint encoder not present | no for Q; tokenizer parity with the encoder is a Campaign R result and the Q cells use committed ids files |
| `tests/quantize/test_prompt_parity.py:76` | checkpoint or pack not present | same as above |

None blocks Campaign Q. Run in the main checkout with the checkpoint and pack present, the first, fourth, fifth and sixth would run.

## Not reached, with reasons

- Layer dump and the single-layer float64 oracle (FEAT-001): needs device-to-host copies inside captured verify graphs.
- Patch 0009, FP8 indexer storage (FEAT-007): pooled keys have writers in five kernels, readers in about eight selection kernels, plus snapshot and arena layout; no GPU to verify a partial change. Synthetic arithmetic and blocked cells exist.
- Any runtime, numerical or performance number: needs an authorized window.
- Q plans q-05 to q-09 (q-05b included) are reserve: the two windows are full at the worst case. q-08a/b/c additionally need the privileged-profiling decision (the request prefers isolated `ncu` as root over a root unit).
- Within the requested plans: 32K and 128K server speculation cells, the other 79 DFlash2 cells (including the PR 1303 community benchmark at 2,400 s each), the other multi-sequence scenarios (references restart the server per request), chunk 1024 and prefill-state correctness cells, UPDIAG-only dispatch cells beyond the three switches.
- Real DONE-line fixture, UP allocation numbers, the NVTX range of the eager decode, and every `est_s` (half of `worst_s` is an assumption until a window measures it).
- UP135, UPDIAG and the other new engines are not on esnixi; the R0D pack is not on esnixi.

## Staging checklist (the next workflow step)

1. Copy the engines of the requested windows (A exists, UP exists, UPDIAG new) and check NAR hashes; copy the R0D pack and hash it.
2. Install the repository archive; add `FOXFIRE_ENGINE_BIN/ROOT/CLOSURE_MANIFEST_UPDIAG` and `FOXFIRE_PACK_DFLASH2` to `campaign.env`.
3. `campaign.py freeze` for the four requested plans as `vllm` on esnixi; bind the three `@...@` values of `cq-authorize.sh` and `cq-window.sh`; run their read-only identity checks; fill the **filled at staging** fields of `docs/OVERDRIVE_CAMPAIGN_Q_REQUEST.md`.
4. Verify production untouched (`MainPID=2318374` at FEAT-009). Do not authorize, do not run.
