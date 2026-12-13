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
(appended after jobs `20261213-124424` onward)
