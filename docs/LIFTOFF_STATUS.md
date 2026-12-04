# LIFTOFF status

Continues from `38dff7f`. No GPU workload was run, Inkling was not stopped, nothing was pushed to GitHub, no system configuration, NixOS generation, driver, the Inkling repository or OmniRoute was changed.

## CPU tests

| Where | Result |
|---|---|
| Development machine (aarch64-darwin, Python 3.13.18) | **350 passed, 2 skipped, 0 failed** (skips: the real-data calibration guard, which needs `FOXFIRE_CALIBRATION_JSONL`; the live tiktoken parity run, which needs `tiktoken`) |
| `gremlin-1`, pinned Python 3.14.10 (`nix build .#checks.x86_64-linux.foxfire-tests`) | passes. It excludes the modules that read gitignored local caches (`recon/raw/*`): `test_policies.py`, `test_quantizer_compat.py`, `test_regen_docs.py` and 3 single tests, listed in `nix/checks.nix`. Those run on the development machine |
| Engine CPU tests (`.#checks.x86_64-linux.basalt-cpu-tests`, `ctest -L cpu` in the sandbox) | pass (`/nix/store/nxwpiv6s0f7fnzd9lcmibzg0pfj8110v-basalt-qwen4-tests-0.6.2`) |
| Module safety check (`module-eval`) | pass |
| Window tool offline tests (`tests/deploy/test_window.sh`) | 41 passed, 0 failed |

### `test_scale_equivariance_by_power_of_two`: an invalid property, not a quantizer defect
Hypothesis found `w = 6.42e-43` (16 equal values). There, `s2 = amax / 2688` rounds to float32 zero, and the quantizer's all-zero rule pins `s2 = 1`, so every code is 0. At `4w`, `s2` is the subnormal `1.4e-45` and the codes are 119. The property assumed exact power-of-two scaling, which holds only while `s2` is a normal float32. A sweep over magnitudes (300 random tensors per decade) found failures only for `amax` below about `1e-38`: 274 at `1e-42`, 6 at `1e-38`, none from `3.3e-35` up. The test now assumes `amax >= 1e-30` or zero, and two new tests pin the behaviour on both sides of the boundary.

The pinned Python on `gremlin-1` then found a second instance of the same kind in `test_decode_is_a_fixed_point_of_quantize`: with a subnormal E4M3 block scale (code < 8, spacing `2**-9`), the decoded block maximum can requantize to a different scale. Across 60,000 random tensors it failed in 782 of 17,356 cases with a subnormal scale and in 0 of 42,644 without one. The property is now restricted to normal scales. The reference quantizer follows ModelOpt's arithmetic in both regimes. The underflow behaviour is a documented edge, and real weights are far above it.

## Builder

`gremlin-1`: x86_64 NixOS 26.11 (`2786a2a`, the same nixpkgs as esnixi and the flake), 22 threads, 93 GiB RAM (63 GiB available), 874 GiB free, load 2 at the start, Nix 2.35.6 with flakes, `max-jobs 22`, `cores 16`, sandbox relaxed. Suitable; the other gremlins were not needed.

The source went over as a git bundle of `main` (no GitHub push). The build ran as `nix build .#basalt .#foxfire-python .#window`.

| Attempt | Result |
|---|---|
| 1 (`4ed7ef1`) | **failed at link**: `undefined reference to std::__detail::__wait_impl / __notify_impl` in `libkernels_cpu.a(pool.cpp.o)`. The default stdenv is gcc 16, nvcc 13.3's host compiler is gcc 15, and the link line put the gcc 15 libstdc++ first. The C++20 atomic wait symbols of gcc 16's headers are not in gcc 15's library |
| 2 (`dacaeeb`, `stdenv = cuda.backendStdenv`) | **built** in about 25 minutes. The engine derivation changed, so the store path differs from the one predicted before the build: `/nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2` (derivation `r1kzd12bhvlvcdzlv27dlqgv954851g1`) |

| Artifact | Identity |
|---|---|
| `bin/basalt` | 216,924,216 bytes, SHA-256 `2a4a5a79920ab250a1896b358d7673bc927714f86364044af5f1db070e2a8c7a` |
| `bin/basalt-bench`, `-probe`, `-vision` | `ab795968...ba80`, `dbe8e214...625e`, `075d5569...58c7` |
| Engine NAR | `sha256-bEo3XNZ4Hanze4ZhZaI005RJPx8Lhmn40OxfHUzmDeg=`, 226,038,896 bytes |
| Runtime closure | 18 store paths, manifest SHA-256 `2aefbff0490f1ac68ec53d06a78d0fa24ce3a03b87b052b3608b1af0026b0ec3` |
| NEEDED | `libcudart.so.13`, `libcublas.so.13`, `libcublasLt.so.13`, `libstdc++.so.6`, `libgcc_s`, glibc; RUNPATH: cudart 13.3.29, libcublas 13.6.3.23, glibc 2.44-57, gcc-16.2.0-lib |
| FL-01 Python | `/nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env` (pytest, hypothesis, pyyaml, numpy, safetensors, requests, ml-dtypes) |
| Window tool | `/nix/store/73x5bi2hlr8k9hcaa9zpqyhb2vf353vj-qwen4-window` |
| Serve Python | `/nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env` |
| Dependency revisions | Basalt `53aa09a656f1d754ac9bdcc9ed01a174c100c1ac` + `0001-convert-read-an-F32-PLE-scale-PR1257.patch`; nixpkgs `2786a2a72088ecf32aea5b3ec52099e6a7cff78f`; CUDA 13.3 (nvcc 13.3.73, cudart 13.3.29, cublas 13.6.3.23); host compiler gcc 15 |

**Reproducibility.** `nix build --rebuild` reproduced every file except one byte of `bin/basalt`: offset 213,190,489 in `.strtab`, a symbol `_GLOBAL__sub_I_tmpxft_00000567_..._cvec.cudafe...` versus `..._00000566_...`. That is nvcc's temporary-file counter in the name of a host static initializer. Code and fatbins are identical. The staged binary is the original build, whose hash is recorded above. Making the build bit-reproducible means stripping `.symtab`/`.strtab` or fixing nvcc's temporary names. That is a later patch and does not block staging.

## SM120 audit
`docs/SM120_BASELINE.md`. Summary: native FP4 Tensor Core instructions (`OMMA.SF.16864.F32.E2M1.E2M1.UE4M3`) exist only in the 10 prefill FP4 GEMM functions of the one `sm_120a` cubin. The decode expert path is int8 dp4a on CUDA cores. Q6_K and Q8_0 dense use int8 `IMMA`, Q2_0 is dp4a only, GDN prefill uses BF16/TF32 `HMMA`, QSA prefill uses FP16 `HMMA`, hyper-connections use FP16 `HMMA`, and NVFP4 KV is software dequantization. The largest spill is `dm_peer_kernel` (64 registers, 720-byte frame). This is static evidence only, not dispatch.

## Staging on esnixi
The pack (SHA-256 `6dd4272a...45aa`, re-hashed on esnixi), the repository at the committed revision and the six missing store paths (`foxfire-closure.nixexport`, `cea4bde4...49ad`) are staged under `~celes/foxfire-incoming`. All transfers ran at `nice 19`, `ionice -c3` and an rsync bandwidth limit. The verifier there matches pack bytes, profile and prompts, and reports the engine as missing: `STAGING NOT OK` until the root step imports the store paths. **Blocker:** `celes` has no passwordless sudo on esnixi and is not a Nix trusted user. `nix copy` from the builder was refused (`lacks a signature by a trusted key`), and `/var/lib` is root-only. The remaining Part A step is `sudo bash tools/deploy/foxfire_root_stage.sh REV PLAN` (`docs/FL01_OWNER_AUTHORIZATION_REQUEST.md`).

## FL-01 plan
Spec revised for the 30-minute window (step timeouts 420 s, run 1500 s). The new canonical spec SHA-256 is `54e38ed1e477a09f47fbd972dbbf1d84936ed2ae55817aebb1f2bf4061c01b80`. The run root is fixed at `/var/lib/foxfire/runs/fl-01-r1`, so the plan does not depend on the window date. `plan_sha256` was computed on `gremlin-1` with the exact staged files at the exact host paths, inside a private user and mount namespace. The root step on esnixi re-freezes and refuses on any difference: `e0d0cb42f10d35e9624f3d4dc305564d0e8aa513b986216856beab1d7128a8bf`.

## Defects found and fixed in this pass
1. The engine failed to link with the default gcc 16 stdenv (above).
2. The pinned Python lacked `ml-dtypes`, so two test modules could not import.
3. The `foxfire-tests` check could never pass in the sandbox: it reads gitignored caches.
4. Part C as written would have stopped production and then failed. Plain `sudo` drops the `FOXFIRE_*` variables the executor needs to re-freeze. The command now passes `fl-01.env`.
5. FL-02 to FL-04 would start the server with `python3` from the system PATH, which lacks `jinja2` and the other server dependencies (`docs/FL02_04_CAMPAIGN.md`).
6. A staging test asserted the pre-build state (`bin_sha256 is None`). It now checks the recorded identities and the closure manifest hash.

## CUDA 13.5
No CUDA 13.5 branch or research artifact existed at or after `38dff7f`. The candidate branch `foxfire/cuda-13.5-candidate` is created from this revision with `cudaPackages_13_5` (nvcc 13.5.37 in the pinned nixpkgs) and the priority list. It is not built, so it cannot delay the baseline. R0-Basalt and the 13.3 engine stay the reference.
