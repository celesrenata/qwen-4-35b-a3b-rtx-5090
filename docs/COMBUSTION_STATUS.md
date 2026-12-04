# COMBUSTION status (2026-12-04, CPU side complete for Campaign R; no GPU used, no authorization recorded)

## 1. Main-branch verification

| Run | Result |
|---|---|
| pytest on the Mac, main at `2d99f3b`, with the real `recon/raw`, `third_party` and `work/` | 649 passed, 0 failed, 2 skipped (`test_leak_check`: `FOXFIRE_CALIBRATION_JSONL` unset; `test_prompt_parity`: `tiktoken` not installed) |
| pytest on esnixi (Linux, pinned `foxfire-python`, `recon/raw` + `third_party`, no `work/`) | after the fixes below, the only failures are 2 `test_export_native` tests: the Basalt converter imports `regex`, which `foxfire-python` lacks (FL-01 freezes that interpreter, so it is not changed); with `serve-python` on `PYTHONPATH` all 17 tests in that file pass. Skips: checkpoint- and pack-dependent tests (no `work/` on the host) |
| Nix checks on esnixi (`module-eval`, `recon-syntax`, `foxfire-tests`, `basalt-cpu-tests`) | all four built; `foxfire-tests` 534 passed, 68 skipped, 3 deselected |
| pytest on the Mac after the COMBUSTION changes | 660 passed, 2 skipped |

What the worktree-era exclusions had hidden, now fixed:

* `recon-syntax` had never built: `py_compile` wrote `__pycache__` into the read-only store (now `PYTHONPYCACHEPREFIX`).
* **Controller blocker:** `campaign.py` measured host RSS with `ps`, which is not on PATH in the window's `systemd-run` unit on NixOS (checked on esnixi). Every plan would have crashed inside a GPU window. It now reads `/proc`.
* **Controller blocker:** `nvidia-smi` is not on that PATH either, and `FL_NVIDIA_SMI` is not passed into the unit (only `FOXFIRE_*` names are). The GPU memory ceiling was silently off, and every first release check would have failed as `release_failed`. It now falls back to `/run/current-system/sw/bin/nvidia-smi`, verified inside a sandboxed unit as `vllm` on esnixi.
* `test_campaign_specs` passed falsely without git history: an empty `git diff` output satisfied the check. It and `test_server_adapter`'s git check now skip unless commit `0afc51f` exists, and they check git's exit code.
* `test_fp4_act_error` compared floats exactly. x86_64 differs from aarch64 by at most 3.5e-13 relative, so it now uses a 1e-9 relative tolerance.

Controller additions required by the directive: refuse to start when any GPU compute process exists at start (`gpu_not_exclusive`; on esnixi, Discord holds a 135 MiB context on the 5090), and end the window when a failed step's stderr shows an allocation failure or non-finite values.

## 2. Staging (esnixi, store-only plus `/var/lib/foxfire`; production untouched)

Every path was NAR-verified (`nix-store --verify-path` over the whole closure), `ldd` shows no missing library, and each path has a GC root in `/var/lib/foxfire/engine/`.

| Artifact | Store path | Identity |
|---|---|---|
| CUDA 13.3 reference (control) | `fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2` | `bin/basalt` `2a4a5a79...`; closure `2aefbff0...` = FIRST LIGHT manifest |
| CUDA 13.5 candidate | `5c5m225dhrflyzigmwx4l4if8kmm7m33-basalt-qwen4-0.6.2` | `86a4db34...`; cuBLAS 13.10.0.20; closure `aae381ef...` |
| Server candidate (patch 0002) | `gr9d77ghd0iq4snw2snl0xwrxiikc78m-basalt-qwen4-server-0.6.2` | built on esnixi; `818aed18...`; closure `52f4149f...` |
| Native FP4 dispatch candidate | `iaj996pabhasjgv6am6zbkph8f0kjm8n-basalt-qwen4-fp4-candidate-0.6.2` | `40f4991c...`; closure `91c9cdcb...` |
| Speculative instrumentation candidate | `kya1pbbq8vxd2a5g9cpkkh1b29vywdka-basalt-qwen4-spectre-candidate-0.6.2` | `5e284d96...`; closure `cb011e00...` |
| Nsight Systems + Compute | `nx9v06c5wd0jnr5nrnj2gq221qrwgzdr-nsight-closure` | closure `212bb586...` (= `pins/nsight.lock`); `nsys --version` 2026.1.3.425 runs on the host |
| FP4 microbenchmark | `ia8pia41d874av2bk5bmh0c70mczgm54-fp4-microbench-1` | `bin/fp4_microbench` `6550b221...`; closure `cbf13fdb...` |
| Python environments | `lrbl9zw2...-python3-3.14.10-env` (foxfire), `mq61277y...-python3-3.14.10-env` (serve) | closures `1bac5128...`, `ea66932f...` |
| Window script | `wgjhrs59vrmba78mp0xd56j7m64qq2v2-qwen4-window` | FL-01's; closure `7c5a972a...` |
| Encoder directory | `/var/lib/foxfire/checkpoint/qwen4` (24 non-weight files) | `encoding_qwen4.py` `87779bb0...`; hashes in `results/wildfire/closure/encoder-dir-sha256.txt` |
| Prompt datasets | `results/wildfire/ids/` in the staged repository | coding 8K/16K/32K = 7,663 / 15,799 / 32,250 tokens |

Closure manifests are in `results/wildfire/closure/`. Production health after staging: `inkling2-rtx` active, `/health` ok, `/v1/models` loaded, and the main PID unchanged across every staging step. The owner rebooted esnixi twice during the session (13:02 into generation 485, 13:40 into 487). Driver 620.85.02 and kernel 7.3.7 did not change between those two reboots, and Inkling came back healthy both times.

## 3. Campaign R

Generator `tools/wildfire/gen_campaign_r.py`; manifest `results/wildfire/campaign-r/frozen-plans.json`; specs `recipes/foxfire/wildfire/campaign-r/`; tests `tests/wildfire/test_campaign_r.py`, which include a rehearsal through the real controller with stub engines. Request: `docs/COMBUSTION_CAMPAIGN_R_REQUEST.md`.

Design decisions:

* **Window.** One window at an 1,800 s absolute cap. Plans are small, and deferral uses each plan's worst case: the controller stops launching before a plan that might not finish, so completed evidence is kept and later authorizations stay unconsumed.
* **Order.** The directive's priority order, except that the sweep is split. Chunks 256 and 1024 (the MMQ versus FP4 contrast) run before Nsight Systems; chunks 2048, 4096 and 512 run after it, and chunk 8192 runs last because an allocation failure ends the window. With the expected rates, plans 1 to 8 complete.
* **Sweep prompts.** Every sweep prompt holds at least three chunks, so chunk 4096 uses only the 16K and 32K prompts, and chunk 8192 only the 32K prompt. The final partial chunk is (n - 1) mod chunk tokens and runs MMQ when below 1,024. It is computed per cell in the analysis.
* **Engine processes.** Generate mode runs one engine process per cell. Serve-mode `--prefill` has never been observed, so a shared warm process is not used in R. Warm versus cold is recorded per step: the first engine step of the window follows a freeze that has just read the pack.
* **Evidence of native FP4.** Native FP4 execution is claimed only from `prefill::fp4` kernel names in the `cr-05` traces. The engine's log line is recorded as log evidence only.

## 4. Campaigns O and Q (not frozen; they depend on R's results)

* **O.** CUDA 13.3 versus 13.5 ABBA (`wf-06`, both engines staged); MTP and prompt-lookup controls (`wf-02` plus `wf-03` depth cells); the FP4 expert benchmark (see blockers); `wf-08` Nsight Compute, using the kernels `cr-05` ranks. The step timeouts will be recalibrated from R's measured prefill and decode rates before freezing.
* **Q.** The remaining `wf-01` KV and rollback matrix; 64K to 256K behind the allocation precheck, calibrated on R's 32K peak; `wf-04` server token parity (server and encoder staged); structured output and tool calls; concurrency; optimization candidates.

## 5. Blockers

1. **Owner approval** of the Campaign R identities, and **Discord (or any GPU desktop application) closed** for the window.
2. **End-to-end FP4 expert benchmark.** It does not exist yet. `fp4_microbench.cu` times one MMA tile per instruction class, with synthetic weights, no INT8 MMQ path, and no activation quantization, scale preparation, routing, padding or accumulation. The directive's benchmark needs a harness that runs the engine's own `dm_*`/dp4a, MMQ and `prefill::fp4` kernels on real pack expert blobs at M = 1 to 64. That is new CUDA work against the Basalt libraries, needed for Campaign O item 3, not for R.
3. **Prefill expert-routing occupancy.** No runtime counter exists: `--dump-routing` covers only the decode token path. R reports the dispatch path and the workspace, not per-expert prefill occupancy. Measuring it needs a small instrumentation patch (a candidate engine).
4. **`foxfire-python` lacks `regex`.** The real-converter tests therefore need `serve-python` on Linux. The interpreter is frozen into FL-01, so the fix is a new interpreter identity for future plans, not an edit.
5. **Context pool.** Capacity targets (1,081,296 / 1,310,720 / 1,572,864 shared positions) need R's measured fp16 and nvfp4 KV allocation and the fixed overhead (`cr-01`) before any FP8 indexer or Top-K work is ranked.
