{
  description = "Qwen4-35B-A3B on one RTX 5090: pinned Basalt (qwen4exp) build, converter, wrappers, experimental service module";
  inputs = {
    # Same nixpkgs revision the production host runs (esnixi nixos-version 26.11.20261121.2786a2a): shared CUDA store paths.
    nixpkgs.url = "github:NixOS/nixpkgs/2786a2a72088ecf32aea5b3ec52099e6a7cff78f";
    # Pinned upstream: jesdga95/basalt @ 53aa09a6 (main after PR #1242, MIT). pins/PINS.md records why.
    basalt = {
      url = "github:jesdga95/basalt/53aa09a656f1d754ac9bdcc9ed01a174c100c1ac";
      flake = false;
    };
  };
  outputs = inputs@{ self, nixpkgs, basalt, ... }:
    let
      lib = nixpkgs.lib;
      system = "x86_64-linux";
      pkgs = import nixpkgs { inherit system; config = { allowUnfree = true; nvidia.acceptLicense = true; }; };
      cuda = pkgs.cudaPackages_13_3;
      # patches/basalt/series: one patch file name per line, in order; text after whitespace is a comment
      seriesLines = lib.filter (l: l != "" && !(lib.hasPrefix "#" l))
        (map (l: builtins.head (lib.splitString " " l)) (lib.splitString "\n" (builtins.readFile ./patches/basalt/series)));
      patchFiles = map (n: ./patches/basalt + "/${n}") seriesLines;
      # cuda.backendStdenv = the host compiler nvcc supports (gcc 15 for CUDA 13.3). With the default gcc 16 stdenv, CMake adds the
      # gcc 15 libstdc++ search path first and the C++20 atomic wait/notify symbols (kernels_cpu pool.cpp) fail to link.
      # WILDFIRE candidates use their own series files (patches/basalt/series.* ), never the control `series` above.
      seriesPatches = file: map (n: ./patches/basalt + "/${n}")
        (map (l: builtins.head (lib.splitString " " l))
          (lib.filter (l: l != "" && !(lib.hasPrefix "#" l)) (lib.splitString "\n" (builtins.readFile file))));
      # Existing outputs keep basalt.nix's default `jobs = 8` (identities unchanged). Add `jobs = fastJobs;` to NEW candidate outputs only.
      fastJobs = null;
      mk = args: pkgs.callPackage ./nix/basalt.nix ({ inherit cuda; stdenv = cuda.backendStdenv; src = basalt; patches = patchFiles; } // args);
      engine = mk { };
      # control series + patch 0002 (authoritative Qwen4 encoder in the server); Python-only change, not exposed to production
      engineServer = mk { patches = seriesPatches ./patches/basalt/series.server; pname = "basalt-qwen4-server"; };
      # control series + 0002 + 0003 (opt-in BASALT_QWEN4_FP4_PREFILL_MIN_TOKENS); unset, the engine dispatches as the control does
      engineFp4 = mk { patches = seriesPatches ./patches/basalt/series.fp4; pname = "basalt-qwen4-fp4-candidate"; };
      # control series + 0004 (an extra `spectre counters` report line in generate mode; existing lines and counter names unchanged)
      engineSpectre = mk { patches = seriesPatches ./patches/basalt/series.spectre; pname = "basalt-qwen4-spectre-candidate"; };
      # OVERDRIVE FEAT-002: upstream bd262913 adopted wholesale + 0004 (spectre counters, complements). 0001/0002 are superseded upstream,
      # 0003 stays its own candidate (patches/basalt/series.upstream). The control's own patch list is replaced, not stacked.
      # The source is fetched by rev + narHash (pins/upstream.lock) instead of a flake input so flake.lock, which the control's identity
      # pins record by hash, stays byte-identical.
      upstreamSrc = builtins.fetchTree {
        type = "github"; owner = "jesdga95"; repo = "basalt"; rev = "bd2629131020bb88677af5a065a3d0046126d9ba";
        narHash = "sha256-T8N85GB/e2BlQEZ/Q9Vut3Cn7yV1wCUn7HwV5cUuDAA=";
      };
      engineUpstream = mk { src = upstreamSrc; patches = seriesPatches ./patches/basalt/series.upstream; pname = "basalt-qwen4-upstream-assimilation"; };
      # OVERDRIVE phase 2 FEAT-005: UP (same upstreamSrc, same series.upstream) with the CUDA 13.5 package set; the only change is the toolchain
      # (nvcc, cuBLAS, CCCL, cudart, nvrtc together). One parameterization of `mk`, no second branch. The control 13.5 engine B was built the same way.
      cuda135 = pkgs.cudaPackages_13_5;
      # FOXFIRE toolchain decision (docs/phoenix/CUDA135_COMPARISON.md): every NEW candidate is built with `mkCandidate`: CUDA 13.5 and
      # "120-real" (sm_120 SASS, sm_120a where upstream's target_arch.cmake asks, no embedded PTX). Do not add a CUDA 13.3 twin of a new
      # candidate; 13.3 is only for investigating a demonstrated compiler-specific regression (pass `cuda = cuda;` explicitly then).
      # Existing outputs keep `mk` and their derivation identities; the 13.3 outputs (U7 etc.) are immutable rollback references.
      mkCandidate = args: mk ({ cuda = cuda135; stdenv = cuda135.backendStdenv; cudaArchitectures = "120-real"; jobs = fastJobs; } // args);
      engineUpstream135 = mk { cuda = cuda135; stdenv = cuda135.backendStdenv; src = upstreamSrc; patches = seriesPatches ./patches/basalt/series.upstream; pname = "basalt-qwen4-upstream-assimilation-cuda135"; };
      # OVERDRIVE phase 2 FEAT-001: UP + patch 0011 (opt-in BASALT_QWEN4_DIAG_DISABLE=hc,mid, unset: dispatches as UP) for the token-20 localization cells
      engineUpstreamDiag = mk { src = upstreamSrc; patches = seriesPatches ./patches/basalt/series.upstream-diag; pname = "basalt-qwen4-upstream-diag"; };
      # OVERDRIVE phase 2 FEAT-007: HAWKEYE allocation report (0006), Four Over Six KV writer (0010, opt-in BASALT_QWEN4_KV_F6=off|k|v|kv) and both together
      # (the interaction build). Each is UP's source plus its own series file; unset env dispatches as UP. Compiled on gremlin-1, never run on a GPU.
      engineUpstreamKvReport = mk { src = upstreamSrc; patches = seriesPatches ./patches/basalt/series.upstream-kvreport; pname = "basalt-qwen4-upstream-kvreport"; jobs = fastJobs; };
      engineUpstreamF6 = mk { src = upstreamSrc; patches = seriesPatches ./patches/basalt/series.upstream-f6; pname = "basalt-qwen4-upstream-f6"; jobs = fastJobs; };
      engineUpstreamKv = mk { src = upstreamSrc; patches = seriesPatches ./patches/basalt/series.upstream-kv; pname = "basalt-qwen4-upstream-kv"; jobs = fastJobs; };
      # OVERDRIVE phase 2 FEAT-007: the Four Over Six rule (kv_f6.hpp of patch 0010) compiled for the host, without CUDA, and run against golden vectors from the Python
      # reference (tests/engine/f6_golden_test.cpp, tools/wildfire/f6_golden.py). Built from the patched upstream tree, so it tests the header the engine compiles.
      f6GoldenCheck = pkgs.stdenv.mkDerivation {
        pname = "basalt-f6-golden"; version = "1";
        src = upstreamSrc;
        patches = seriesPatches ./patches/basalt/series.upstream-f6;
        dontConfigure = true;
        buildPhase = "$CXX -std=c++17 -O1 -ffp-contract=off -Wall -Wextra -Iinclude -I${./tests/engine} ${./tests/engine/f6_golden_test.cpp} -o f6_golden_test";
        installPhase = "mkdir -p $out && ./f6_golden_test | tee $out/result.txt";
      };
      # OVERDRIVE phase 2 FEAT-001 step 6: the upstream tree with its tests (builds the parity programs, runs `ctest -L cpu` in the check phase; no GPU)
      engineUpstreamCpuTests = mk { src = upstreamSrc; patches = seriesPatches ./patches/basalt/series.upstream; withTests = true; pname = "basalt-qwen4-upstream-cpu-tests"; };
      # OVERDRIVE phase 2 FEAT-006 (step 3): the isolated real-shape kernel replay programs for Nsight Compute (docs/NCU_REDESIGN.md). The upstream tree with
      # its tests (UP source, series.upstream), no check phase (nothing runs, no GPU), and the GPU parity programs that launch hc_fused_read, mid_chain,
      # the grouped native expert kernels, dense_tc and the 8-bit hc matrices once each outside any graph with plain device buffers are shipped in bin/.
      # Compiled only; never run by the build. The engine in bin/basalt is UP's source, not a new candidate.
      engineNcuReplay = engineUpstreamCpuTests.overrideAttrs (old: {
        pname = "basalt-qwen4-ncu-replay";
        doCheck = false;
        installPhase = old.installPhase + ''
          for t in hc_fused_parity mid_chain_parity native_grouped_parity dense_tc_parity hc8_parity dec_commit_parity q80_vhead_parity q6k_head_parity; do
            f=$(find . -maxdepth 4 -type f -executable -name "$t" | head -n 1)
            if [ -z "$f" ]; then echo "ncu-replay: $t was not built" >&2; exit 1; fi
            cp "$f" $out/bin/ncu_replay_$t
          done
        '';
      });
      # OVERDRIVE phase 2 FEAT-008 step 1: UP + patch 0007 (opt-in BASALT_QWEN4_ROUTE_OCC=1|2: per-layer, per-chunk expert row counts on stderr; unset: dispatches as UP)
      engineUpstreamOccupancy = mk { src = upstreamSrc; patches = seriesPatches ./patches/basalt/series.upstream-occupancy; pname = "basalt-qwen4-upstream-occupancy"; jobs = fastJobs; };
      # FIREBREAK UPDF: UP + 0012 (the loaded DFlash 2 weight representation logged and checked; generate mode refuses --drafter dflash2, whose decode loop never drafts with it)
      # + 0013 (BASALT_QWEN4_PROPOSAL_LOG: one JSON line per verified window, source-attributed) + 0014 (BASALT_QWEN4_DFLASH2_DUMP: taps and drafter stages for offline replay).
      # Everything new is log-only or env-gated, so with the variables unset a --serve run dispatches as UP. Compiled on gremlin-1, never run on a GPU here.
      engineUpstreamDflash2 = mk { src = upstreamSrc; patches = seriesPatches ./patches/basalt/series.upstream-dflash2; pname = "basalt-qwen4-upstream-dflash2"; jobs = fastJobs; };
      # the same source with its tests: `ctest -L cpu` runs in the check phase (UP's 102 plus qwen4exp_dflash2_report_test), no GPU
      engineUpstreamDflash2CpuTests = mk { src = upstreamSrc; patches = seriesPatches ./patches/basalt/series.upstream-dflash2; withTests = true; pname = "basalt-qwen4-upstream-dflash2-cpu-tests"; jobs = fastJobs; };
      # FOXFIRE UPGL: UPDF + 0015 (BASALT_QWEN4_SCHED_EVENTS / _CATEGORIES scheduler events) + 0016 (batch-round proposal log, BASALT_QWEN4_DFLASH2_REASONS)
      # + 0017 (category `expert`: one counting kernel per MoE layer, perturbing, off unless named) + 0018 (dump status per call). With every variable unset
      # a --serve run dispatches as UPDF. Compiled on gremlin-1, never run on a GPU here.
      engineUpstreamGridlock = mk { src = upstreamSrc; patches = seriesPatches ./patches/basalt/series.upstream-gridlock; pname = "basalt-qwen4-upstream-gridlock"; jobs = fastJobs; };
      engineUpstreamGridlockCpuTests = mk { src = upstreamSrc; patches = seriesPatches ./patches/basalt/series.upstream-gridlock; withTests = true; pname = "basalt-qwen4-upstream-gridlock-cpu-tests"; jobs = fastJobs; };
      # WILDFIRE II: UPGL + 0019 (proposal identities). A new engine identity; compiled on gremlin-1, never run on a GPU.
      engineUpstreamWildfire2 = mk { src = upstreamSrc; patches = seriesPatches ./patches/basalt/series.upstream-wildfire2; pname = "basalt-qwen4-upstream-wildfire2"; jobs = fastJobs; };
      engineUpstreamWildfire2CpuTests = mk { src = upstreamSrc; patches = seriesPatches ./patches/basalt/series.upstream-wildfire2; withTests = true; pname = "basalt-qwen4-upstream-wildfire2-cpu-tests"; jobs = fastJobs; };
      # OVERDRIVE phase 2 FEAT-008 step 4: the end-to-end expert benchmark (patch 0008, Option A: it links the engine's own kernel translation units). UP source with tests and no
      # check phase; bin/qwen4exp_expert_e2e_bench is the harness (compiled only, never run by the build: it needs a GPU and the pack). bin/basalt is UP's source, not a candidate.
      engineExpertE2e = (mk { src = upstreamSrc; patches = seriesPatches ./patches/basalt/series.upstream-e2e; withTests = true; pname = "basalt-qwen4-expert-e2e"; jobs = fastJobs; }).overrideAttrs (old: {
        doCheck = false;
        installPhase = old.installPhase + ''
          f=$(find . -maxdepth 4 -type f -executable -name qwen4exp_expert_e2e_bench | head -n 1)
          if [ -z "$f" ]; then echo "expert-e2e: qwen4exp_expert_e2e_bench was not built" >&2; exit 1; fi
          cp "$f" $out/bin/qwen4exp_expert_e2e_bench
        '';
      });
      # OVERDRIVE FEAT-003 GHOSTWIRE: control series + 0005 (prefill cpu_download after cpu_select, only when n_cpu > 0); no flag or env, a source change
      engineGhostwire = mk { patches = seriesPatches ./patches/basalt/series.ghostwire; pname = "basalt-qwen4-ghostwire-candidate"; };
      # PHOENIX FEAT-001 UP07-R0D: Basalt a8c99e07 (main, 2026-12-06 20:16Z, after the 0.7.0 release v0.7.0 = bf55f01d) against our existing R0/R0D old-form packs (no
      # conversion). Selected in docs/phoenix/UPSTREAM_CORRECTNESS_AUDIT.md: it contains 97c10413 (hc-read scratch overlap, #1540) and 40c4079b, c4beef52. A new
      # source and new outputs only: no existing output, series file or mk default changes. Compile-only; never run on a GPU here.
      upstreamSrc07 = builtins.fetchTree {
        type = "github"; owner = "jesdga95"; repo = "basalt"; rev = "a8c99e072946458da9744423202cb2d3795cefa9";
        narHash = "sha256-um9H1mL46Pj+pjZUmuxo+wwX+FZ0noPxUZJALoz1Nv4=";
      };
      up07Series = seriesPatches ./patches/basalt/series.up07-r0d;
      engineUp07R0d = mk { src = upstreamSrc07; patches = up07Series; pname = "basalt-qwen4-up07-r0d"; version = "0.7.0"; jobs = fastJobs; };
      engineUp07R0d135 = mk { cuda = cuda135; stdenv = cuda135.backendStdenv; src = upstreamSrc07; patches = up07Series; pname = "basalt-qwen4-up07-r0d-cuda135"; version = "0.7.0"; jobs = fastJobs; };
      # FOXFIRE CUDA 13.5 consolidation (CPU prep): the same CUDA 13.5 engine with "120-real": SASS for sm_120 (and sm_120a where upstream asks) and no embedded compute_120 PTX; a new derivation, existing ones unchanged
      engineUp07R0d135Real = mk { cuda = cuda135; stdenv = cuda135.backendStdenv; src = upstreamSrc07; patches = up07Series; pname = "basalt-qwen4-up07-r0d-cuda135-real"; version = "0.7.0"; jobs = fastJobs; cudaArchitectures = "120-real"; };
      # FOXFIRE closeout C: same source and toolchain as r0d-cuda135-real, ninja statement order only (nix/ninja-front-load.txt). Measurement attribute for the
      # CUDA tail (.agents/tasks/foxfire-closeout/cuda-tail.md). NEW candidates may pass `frontLoad = ./nix/ninja-front-load.txt;` to mkCandidate; existing ones do not (identities unchanged).
      engineUp07R0d135RealFront = mkCandidate { src = upstreamSrc07; patches = up07Series; pname = "basalt-qwen4-up07-r0d-cuda135-real-front"; version = "0.7.0"; frontLoad = ./nix/ninja-front-load.txt; };
      # upstream's pdl_order test cannot find python3 and cuobjdump in the sandbox (Not Run, first build failed on it); the same audit runs with python3, cuobjdump and nvdisasm (cuobjdump -sass needs nvdisasm on PATH)
engineUp07R0dCpuTests = mk {
        src = upstreamSrc07; patches = up07Series; withTests = true; pname = "basalt-qwen4-up07-r0d-cpu-tests"; version = "0.7.0"; jobs = fastJobs;
        extraNativeBuildInputs = [ pkgs.python3 cuda.cuda_nvdisasm ]; ctestExclude = "platform_cpu_test|model_layering|pdl_order"; pdlOrderCuobjdump = cuda.cuda_cuobjdump;
      };
      # PHOENIX IGNITION FEAT-001: the same host tests and pdl_order audit as engineUp07R0dCpuTests, built with CUDA 13.5 (cuda135 stdenv, nvdisasm and cuobjdump); compile and CPU tests only
      engineUp07R0d135CpuTests = mk {
        cuda = cuda135; stdenv = cuda135.backendStdenv; src = upstreamSrc07; patches = up07Series; withTests = true; pname = "basalt-qwen4-up07-r0d-cuda135-cpu-tests"; version = "0.7.0"; jobs = fastJobs;
        extraNativeBuildInputs = [ pkgs.python3 cuda135.cuda_nvdisasm ]; ctestExclude = "platform_cpu_test|model_layering|pdl_order"; pdlOrderCuobjdump = cuda135.cuda_cuobjdump;
      };
      # PHOENIX IGNITION FEAT-004 GRIDLOCK G1 (compile-only candidate): series.up07-r0d + patch 0030 (upstream PR #1445, resident NVFP4/Q4_0 batch windows). New outputs only.
      up07G1Series = seriesPatches ./patches/basalt/series.up07-r0d-g1;
      engineUp07R0dG1 = mk { src = upstreamSrc07; patches = up07G1Series; pname = "basalt-qwen4-up07-r0d-g1"; version = "0.7.0"; jobs = fastJobs; };
      engineUp07R0dG1CpuTests = mk {
        src = upstreamSrc07; patches = up07G1Series; withTests = true; pname = "basalt-qwen4-up07-r0d-g1-cpu-tests"; version = "0.7.0"; jobs = fastJobs;
        extraNativeBuildInputs = [ pkgs.python3 cuda.cuda_nvdisasm ]; ctestExclude = "platform_cpu_test|model_layering|pdl_order"; pdlOrderCuobjdump = cuda.cuda_cuobjdump;
      };
      # PHOENIX UP07-BATCH-A (compile-only): series.up07-r0d plus patch 0031 (upstream PR #1554, rotated 4-bit K/V batch windows), isolated; never stacked with #1494 or with G1's #1445 (0030).
      # The series is series.up07-r0d with the batch patch last, as series.up07-r0d-g1 has it, so BA and G1 differ in that one patch only. New outputs only.
      upBatchASeries = seriesPatches ./patches/basalt/series.up07-batch-a;
      engineUp07BatchA = mk { src = upstreamSrc07; patches = upBatchASeries; pname = "basalt-qwen4-up07-batch-a"; version = "0.7.0"; jobs = fastJobs; };
      engineUp07BatchA135 = mk { cuda = cuda135; stdenv = cuda135.backendStdenv; src = upstreamSrc07; patches = upBatchASeries; pname = "basalt-qwen4-up07-batch-a-cuda135"; version = "0.7.0"; jobs = fastJobs; };
      engineUp07BatchACpuTests = mk {
        src = upstreamSrc07; patches = upBatchASeries; withTests = true; pname = "basalt-qwen4-up07-batch-a-cpu-tests"; version = "0.7.0"; jobs = fastJobs;
        extraNativeBuildInputs = [ pkgs.python3 cuda.cuda_nvdisasm ]; ctestExclude = "platform_cpu_test|model_layering|pdl_order"; pdlOrderCuobjdump = cuda.cuda_cuobjdump;
      };
      # FOXFIRE PHOTON-0 (compile-only until the GPU gate opens): series.up07-r0d + patch 0060 (upstream 3915e4dd + c75c73c0 + 66386471, the NVFP4 v3 warp prompt kernel), CUDA 13.5 via mkCandidate. New outputs only.
      photonV3Series = seriesPatches ./patches/basalt/series.photon-v3;
      enginePhotonV3 = mkCandidate { src = upstreamSrc07; patches = photonV3Series; pname = "basalt-qwen4-photon-v3"; version = "0.7.0"; };
      enginePhotonV3CpuTests = mkCandidate {
        src = upstreamSrc07; patches = photonV3Series; withTests = true; pname = "basalt-qwen4-photon-v3-cpu-tests"; version = "0.7.0";
        extraNativeBuildInputs = [ pkgs.python3 cuda135.cuda_nvdisasm ]; ctestExclude = "platform_cpu_test|model_layering|pdl_order"; pdlOrderCuobjdump = cuda135.cuda_cuobjdump;
      };
      # PHOTON microbenchmark programs (test binaries only, never run by the build; their bin/basalt is not a candidate): photon_attn_bench and
      # qsa_prompt_attn_parity from the same engine source, once on the v2 prompt kernel (series.up07-r0d + 0061 + 0062) and once on PHOTON-0 (v3).
      photonBench = series: name: (mkCandidate { src = upstreamSrc07; patches = seriesPatches series; withTests = true; pname = name; version = "0.7.0"; }).overrideAttrs (old: {
        doCheck = false;
        installPhase = old.installPhase + ''
          for t in photon_attn_bench qsa_prompt_attn_parity; do
            f=$(find . -maxdepth 4 -type f -executable -name "$t" | head -n 1)
            if [ -z "$f" ]; then echo "photon-bench: $t was not built" >&2; exit 1; fi
            cp "$f" $out/bin/$t
          done
        '';
      });
      enginePhotonBenchV2 = photonBench ./patches/basalt/series.photon-bench-v2 "basalt-qwen4-photon-bench-v2";
      enginePhotonBenchV3 = photonBench ./patches/basalt/series.photon-bench-v3 "basalt-qwen4-photon-bench-v3";
      # FOXFIRE CONVERGENCE UP07-MTPWIN (compile-only, CUDA 13.3 until the CUDA 13.5 comparison is decided): series.up07-r0d plus patch 0050 (issue #1798, an explicit --mtp-window ring bounds the drafter KV without --kv-resident). New outputs only.
      upMtpwinSeries = seriesPatches ./patches/basalt/series.up07-mtpwin;
      engineUp07Mtpwin = mk { src = upstreamSrc07; patches = upMtpwinSeries; pname = "basalt-qwen4-up07-mtpwin"; version = "0.7.0"; jobs = fastJobs; };
      engineUp07MtpwinCpuTests = mk {
        src = upstreamSrc07; patches = upMtpwinSeries; withTests = true; pname = "basalt-qwen4-up07-mtpwin-cpu-tests"; version = "0.7.0"; jobs = fastJobs;
        extraNativeBuildInputs = [ pkgs.python3 cuda.cuda_nvdisasm ]; ctestExclude = "platform_cpu_test|model_layering|pdl_order"; pdlOrderCuobjdump = cuda.cuda_cuobjdump;
      };
      # ASCENSION UP07-HAWKEYE / HAWKEYE2 (compile-only), carried unchanged from branch ascension-hawkeye2 b20e4d3 (same series, same drvs: no engine is rebuilt by carrying them).
      upHawkeyeSeries = seriesPatches ./patches/basalt/series.up07-hawkeye;
      engineUp07Hawkeye = mk { src = upstreamSrc07; patches = upHawkeyeSeries; pname = "basalt-qwen4-up07-hawkeye"; version = "0.7.0"; jobs = fastJobs; };
      upHawkeye2Series = seriesPatches ./patches/basalt/series.up07-hawkeye2;
      engineUp07Hawkeye2 = mk { src = upstreamSrc07; patches = upHawkeye2Series; pname = "basalt-qwen4-up07-hawkeye2"; version = "0.7.0"; jobs = fastJobs; };
      engineUp07Hawkeye2CpuTests = mk {
        src = upstreamSrc07; patches = upHawkeye2Series; withTests = true; pname = "basalt-qwen4-up07-hawkeye2-cpu-tests"; version = "0.7.0"; jobs = fastJobs;
        extraNativeBuildInputs = [ pkgs.python3 cuda.cuda_nvdisasm ]; ctestExclude = "platform_cpu_test|model_layering|pdl_order"; pdlOrderCuobjdump = cuda.cuda_cuobjdump;
      };
      # FOXFIRE HAWKEYE3 (compile-only until the GPU gate opens): series.up07-hawkeye2 + 0042 (PR #1739 head 9443fc74: BASALT_QSA_WATCH_BLOCK, fp8 decode/verify budget doubling) + 0043 (local run-time
      # selector BASALT_QSA_FP8_BUDGET_MULT=1|2, so arms B and C are one binary). CUDA 13.5 via mkCandidate. New outputs only.
      upHawkeye3Series = seriesPatches ./patches/basalt/series.up07-hawkeye3;
      engineUp07Hawkeye3 = mkCandidate { src = upstreamSrc07; patches = upHawkeye3Series; pname = "basalt-qwen4-up07-hawkeye3"; version = "0.7.0"; };
      engineUp07Hawkeye3CpuTests = mkCandidate {
        src = upstreamSrc07; patches = upHawkeye3Series; withTests = true; pname = "basalt-qwen4-up07-hawkeye3-cpu-tests"; version = "0.7.0";
        extraNativeBuildInputs = [ pkgs.python3 cuda135.cuda_nvdisasm ]; ctestExclude = "platform_cpu_test|model_layering|pdl_order"; pdlOrderCuobjdump = cuda135.cuda_cuobjdump;
      };
      # FOXFIRE INTEGRATED (compile-only until the GPU gate): series.integrated = U7 + HAWKEYE 0040-0044 (FP32 indexer default, --indexer-fp8 opt-in at budget mult 1) + 0031 BATCH-A + 0051 bounded MTP + 0064 (PHOTON v3 prompt kernel over 0031). CUDA 13.5 via mkCandidate. New outputs only.
      integratedSeries = seriesPatches ./patches/basalt/series.integrated;
      engineIntegrated = mkCandidate { src = upstreamSrc07; patches = integratedSeries; pname = "basalt-qwen4-integrated"; version = "0.7.0"; };
      engineIntegratedCpuTests = mkCandidate {
        src = upstreamSrc07; patches = integratedSeries; withTests = true; pname = "basalt-qwen4-integrated-cpu-tests"; version = "0.7.0";
        extraNativeBuildInputs = [ pkgs.python3 cuda135.cuda_nvdisasm ]; ctestExclude = "platform_cpu_test|model_layering|pdl_order"; pdlOrderCuobjdump = cuda135.cuda_cuobjdump;
      };
      # FOXFIRE POSTINT (compile-only, never run on a GPU here): independent optional patch sets, each ONE patch set over series.integrated, never stacked with each other.
      # patches/postint/<PI>/*.patch; CUDA 13.5 via mkCandidate. New outputs only. The -cpu-tests outputs run only the targeted CPU tests named in piTests (ctest -L cpu -R).
      piEngine = pname: patchSet: mkCandidate { src = upstreamSrc07; patches = integratedSeries ++ patchSet; inherit pname; version = "0.7.0"; };
      piTests = pname: patchSet: regex: (mkCandidate {
        src = upstreamSrc07; patches = integratedSeries ++ patchSet; withTests = true; inherit pname; version = "0.7.0";
        extraNativeBuildInputs = [ pkgs.python3 cuda135.cuda_nvdisasm ];
      }).overrideAttrs (old: { checkPhase = "runHook preCheck\nctest -L cpu -R '^(${regex})$' --no-tests=error --output-on-failure -j1\nrunHook postCheck\n"; });
      piUnity = [ ./patches/postint/PI-UNITY/0070-qwen4exp-prefill-hc-up-mix-unity-scale-mxf8f6f4-issue1963.patch ];
      piDf2Solo = [ ./patches/postint/PI-DF2/solo-1850/0071-qwen4exp-dflash2-solo-draft-graph-pr1850-1ec35ea0.patch ];
      piDf2Batched = [ ./patches/postint/PI-DF2/batched-1843/0072-qwen4exp-dflash2-batched-draft-graph-pr1843-3702009d.patch ];
      piI8Head = [ ./patches/postint/PI-I8HEAD/0073-qwen4exp-mtp-i8-head-screen-pr1961-736b1f97.patch ];
      # NIGHTWATCH NW-03: --exp nw03_init=N hook (default 0 = off, bit-identical behaviour); an experiment switch for one binary, ABBA over process starts.
      piNw03 = [ ./patches/postint/NW03/0074-qwen4exp-nw03-init-effect-exp.patch ];
      # NIGHTWATCH NW-04: BASALT_QSA_CAPTURE=<dir> indexer capture (env-gated, host side, prompt path only); off when the variable is unset.
      piNw04 = [ ./patches/postint/NW04/0075-qwen4exp-nw04-indexer-capture.patch ];
      # CONVERGENCE: the HAWKEYE2 source, test programs only. The cpu-tests output above installs only `qwen4exp_*` and platform_cpu_test, so conversation_snapshot_test and qsa_scores_parity (GPU-labelled, the pooled-ownership
      # and scoring-parity tests of patch 0040) were compiled but not kept. Same source and patches as HAWKEYE2: this is a test-binary derivation, not an engine candidate (its bin/basalt is not used). Never run by the build.
      engineUp07Hawkeye2GpuTests = (mk { src = upstreamSrc07; patches = upHawkeye2Series; withTests = true; pname = "basalt-qwen4-up07-hawkeye2-gpu-tests"; version = "0.7.0"; jobs = fastJobs; }).overrideAttrs (old: {
        doCheck = false;
        installPhase = old.installPhase + ''
          for t in conversation_snapshot_test qsa_scores_parity; do
            f=$(find . -maxdepth 4 -type f -executable -name "$t" | head -n 1)
            if [ -z "$f" ]; then echo "gpu-tests: $t was not built" >&2; exit 1; fi
            cp "$f" $out/bin/$t
          done
        '';
      });
      # CONVERGENCE UP07-MTPWIN on the DECIDED toolchain (mkCandidate: CUDA 13.5, 120-real). The 13.3 output above was built before the CUDA 13.5 comparison was decided (isolated qualification of the same source) and is not the candidate.
      engineUp07MtpwinC135 = mkCandidate { src = upstreamSrc07; patches = upMtpwinSeries; pname = "basalt-qwen4-up07-mtpwin-c135"; version = "0.7.0"; };
      engineUp07MtpwinC135CpuTests = mkCandidate {
        src = upstreamSrc07; patches = upMtpwinSeries; withTests = true; pname = "basalt-qwen4-up07-mtpwin-c135-cpu-tests"; version = "0.7.0";
        extraNativeBuildInputs = [ pkgs.python3 cuda135.cuda_nvdisasm ]; ctestExclude = "platform_cpu_test|model_layering|pdl_order"; pdlOrderCuobjdump = cuda135.cuda_cuobjdump;
      };
      # CONVERGENCE UP07-E2E (compile-only): series.up07-r0d plus patch 0008, the end-to-end expert benchmark (S1-09 reference harness: DP4A, INT8 MMQ and native NVFP4 expert paths against float64 on one set of blobs and activations).
      upE2eSeries = seriesPatches ./patches/basalt/series.up07-e2e;
      engineUp07E2e = (mk { src = upstreamSrc07; patches = upE2eSeries; withTests = true; pname = "basalt-qwen4-up07-e2e"; version = "0.7.0"; jobs = fastJobs; }).overrideAttrs (old: {
        doCheck = false;
        installPhase = old.installPhase + ''
          f=$(find . -maxdepth 4 -type f -executable -name qwen4exp_expert_e2e_bench | head -n 1)
          if [ -z "$f" ]; then echo "up07-e2e: qwen4exp_expert_e2e_bench was not built" >&2; exit 1; fi
          cp "$f" $out/bin/qwen4exp_expert_e2e_bench
        '';
      });
      # CONVERGENCE UP07-BCK / UP07-BCF (compile-only test engines, mkCandidate = CUDA 13.5 120-real): series.up07-batch-a plus the upstream --diag-batch-check work. BCK = 0052 (upstream main 55a02423: fresh-start comparison),
      # 0053 (PR #1838 control pass), 0054 (its CPU test); BCF = BCK + 0055 (PR #1838 2ffca39c: settle the pending commit before a prompt read zeroes the slot). Neither is a serving candidate: BATCH-A itself is not rebuilt.
      upBckSeries = seriesPatches ./patches/basalt/series.up07-bck;
      upBcfSeries = seriesPatches ./patches/basalt/series.up07-bcf;
      engineUp07Bck = mkCandidate { src = upstreamSrc07; patches = upBckSeries; pname = "basalt-qwen4-up07-bck"; version = "0.7.0"; };
      engineUp07Bcf = mkCandidate { src = upstreamSrc07; patches = upBcfSeries; pname = "basalt-qwen4-up07-bcf"; version = "0.7.0"; };
      engineUp07BcfCpuTests = mkCandidate {
        src = upstreamSrc07; patches = upBcfSeries; withTests = true; pname = "basalt-qwen4-up07-bcf-cpu-tests"; version = "0.7.0";
        extraNativeBuildInputs = [ pkgs.python3 cuda135.cuda_nvdisasm ]; ctestExclude = "platform_cpu_test|model_layering|pdl_order"; pdlOrderCuobjdump = cuda135.cuda_cuobjdump;
      };
      # OVERCLOCK (2026-12-09): upstream Basalt 0.7.2 (tag v0.7.2 -> c696074aa19b348df8efcdf2ce5da31f3a61293e) and fold candidates, CUDA 13.5 120-real. New outputs only.
      ocSrc = rev: narHash: builtins.fetchTree { type = "github"; owner = "jesdga95"; repo = "basalt"; inherit rev narHash; };
      ocU072Src = ocSrc "c696074aa19b348df8efcdf2ce5da31f3a61293e" "sha256-XL+FJri0ESYZNHGE+plkNxU4AdAB1q+jVQsAbRKDewY=";
      ocMainMSrc = ocSrc "14e0a6c211ed46eb46baeb801628c47e099e3281" "sha256-lVkXRhV30Elg0yRr8FfvKsx2vJmAT+uNfQenV7b2S3I=";
      ocFold2050Src = ocSrc "8375f9794db0a4ed12de799dce0843483444adcd" "sha256-cI9rkpGlUH/2MalqmpDdyPm9SAhdET+41oAkXZy05lE=";
      ocPr2035Src = ocSrc "8ecf8a88d47f618d8cfcbb8fb79eba779e18deee" "sha256-rGiza1Ss16DCzNOAW438mopw4RWFfY5ZRFnwTL0+7WY=";
      ocPr2022Src = ocSrc "5aaa6bf21aa90212bf44e9896f02735c4b41a677" "sha256-Aon75mifsAvLiGJ8IYQaDhPWEqdJIWGVieiADYpJTIE=";
      ocPr2037Src = ocSrc "4134dc72be7daaece78a8fe86c483031640ec919" "sha256-3DJRHR1jnZLM7e5ZNgQduxXkqx3qdMFl5UHrYkpWGis=";
      ocEngine = pname: src: patches: mkCandidate { inherit src patches pname; version = "0.7.2"; };
      # PHOENIX A2: pristine upstream references (no local patches). v0.7.3 = latest tag (2026-12-10); main pinned 2026-12-13 (#2584).
      # Upstream after 0.7.2 syncs a uv venv at configure (no network in the sandbox) and ships pyproject.toml/uv.lock, not requirements.txt.
      phxNoUv = o: { cmakeFlags = o.cmakeFlags ++ [ "-DBASALT_PYTHON_ENV=OFF" ];
        patches = (o.patches or [ ]) ++ (ocDirs [ ./patches/phoenix/packaging ]);
        nativeBuildInputs = o.nativeBuildInputs ++ [ pkgs.patchelf ];
        # upstream dlopens NVML, the driver and cuBLAS 13 at start (serve preflight): give bin/basalt their directories
        postFixup = (o.postFixup or "") + "\n" + "patchelf --add-rpath /run/opengl-driver/lib:${pkgs.lib.getLib cuda135.libcublas}/lib $out/bin/basalt";
        installPhase = ''
          runHook preInstall
          mkdir -p $out
          cp -r "$NIX_BUILD_TOP/$sourceRoot/bin" $out/bin
          for f in data serve tools LICENSE requirements.txt pyproject.toml uv.lock; do [ -e "$NIX_BUILD_TOP/$sourceRoot/$f" ] && cp -r "$NIX_BUILD_TOP/$sourceRoot/$f" $out/; done
          runHook postInstall
        ''; };
      phxU073Src = ocSrc "fc721dec25adfb0ea7fb1dcbc2bd05c6508599af" "sha256-EIzUCvE1L82L/+sjP4S5af1yfwetSD00Syob8agzgUM=";
      phxMainSrc = ocSrc "cd902c868f0fd4c909e325a3002ba929ee2e254a" "sha256-14vMGqFozIbCZbxqSxdTbTWejcWf138rRQP1y2ebQEg=";
      # PHOENIX C2 diagnostic: rc2 + BASALT_QSA_SCORE_DIGEST (debug-only, off unless the variable is set). Never deployed.
      enginePhxQsaDbg = ocEngine "basalt-qwen4-phx-qsadbg" ocU072Src (ocDirs (crownRc2 ++ [ ./patches/phoenix/qsa-digest ]));
      # PHOENIX II upstream attribution bisection: first-parent commits of c696074aa..cd902c8 with the PROMPT_WHOLE port
      phxNoUvNP = o: (phxNoUv o) // { patches = o.patches or [ ]; };
      phxBis = tag: rev: narHash: pk: (mkCandidate { src = ocSrc rev narHash; patches = ocDirs [ ./patches/phoenix/main-c072w ]; pname = "basalt-qwen4-phx-bis-${tag}"; version = "0.7.3-${builtins.substring 0 8 rev}"; }).overrideAttrs (if pk then phxNoUv else phxNoUvNP);
      phxBisP = tag: rev: narHash: wdir: (mkCandidate { src = ocSrc rev narHash; patches = ocDirs [ wdir ]; pname = "basalt-qwen4-phx-bis-${tag}"; version = "0.7.3-${builtins.substring 0 8 rev}"; }).overrideAttrs phxNoUvNP;
      enginePhxBisC21 = phxBisP "c21" "53e40859528ecf19fd4c432dfeb77c69e7b38c3d" "sha256-hbWx6n86xnRXcY3fKm2KQId5+zD8VUXWHt3q4pcF+jA=" ./patches/overclock/c072w;
      enginePhxBisC42 = phxBisP "c42" "6624029777ac3bf025e014a0f9e841feac0d7d50" "sha256-66XN0ZwluInfstTaTWriBUfGnUl0D1H5POoAkDIXBFs=" ./patches/phoenix/main-c072w;
      enginePhxBisC63 = phxBisP "c63" "7b0a6fa385123477e4b79b88ba6b289deb4df7e3" "sha256-0s0qwSCkXlP0tPxDT4gvb3/cUd5j4w7a1exGR+VXtFQ=" ./patches/phoenix/main-c072w;
      enginePhxBisR3A = phxBisP "r3a" "cc48d62c6b8f9af6a9b096b2d47ebf4da0b555b0" "sha256-7RQSCBOIMQt2wq7joaOlkwemAkoCPx473R/pwwMnm1U=" ./patches/phoenix/main-c072w;
      enginePhxBisR3B = phxBisP "r3b" "641cb6f0d2f86ac458b60ef28b87d766efa6f336" "sha256-E1WUpf7z7tWQ//NNVk569qOWsIirMTfCJQ1DdE47QlA=" ./patches/phoenix/main-c072w;
      enginePhxBisR3C = phxBisP "r3c" "80b9e531f6c62ac4a2ca9a44adde1b8c52eae43d" "sha256-Whk7evtiLq4sAP/wdu3Hlbtf9MnwPem+Hhc+++y6wdg=" ./patches/phoenix/main-c072w;
      enginePhxBis155 = phxBis "155" "2ffd71e113958eb7b2029224818fbb74ff1f3353" "sha256-NkWHqYsBUoUoQkhw4Zv8+S5u/H8OSG4j4zKDL6atrCg=" false;
      enginePhxBis310 = phxBis "310" "57f98a4ce5a9953c5a5b5cee45c6ccff66664b7c" "sha256-ZnM2PxK4NyMbhHiAskPQmOV6lLQlAXp5LnZdBD9GmXw=" false;
      enginePhxBis465 = phxBis "465" "18851d5471ce20e6d94aa5ea978cdafc4e227caf" "sha256-pSTJhbCFvoSI7kwtTpt4EaIiTDcn1Mp6ZWJYtiLQC6g=" true;
      enginePhxHInv = ocEngine "basalt-qwen4-phx-hinv" ocU072Src (ocDirs (crownRc2 ++ [ ./patches/phoenix/h-inventory ]));
      enginePhxHOwn = ocEngine "basalt-qwen4-phx-hown" ocU072Src (ocDirs (crownRc2 ++ [ ./patches/phoenix/h-own ]));
      enginePhxFp8B = ocEngine "basalt-qwen4-phx-fp8b" ocU072Src (ocDirs (crownRc2 ++ [ ./patches/phoenix/fp8-budget ]));
      enginePhxFp8H = ocEngine "basalt-qwen4-phx-fp8h" ocU072Src (ocDirs (crownRc2 ++ [ ./patches/phoenix/fp8-budget ./patches/phoenix/h-own ]));
      # Keep the original derivation name to reproduce the engine used by the 64 campaign.
      engine64 = enginePhxFp8H.overrideAttrs (old: {
        pname = "basalt-foxfire63";
        patches = old.patches ++ [ ./patches/foxfire64/window.patch ];
      });
      foxfire64 = import ./nix/foxfire64.nix { inherit pkgs serveEnv; engine = engine64; };

      enginePhxQsaR = ocEngine "basalt-qwen4-phx-qsar" ocU072Src (ocDirs (crownRc2 ++ [ ./patches/phoenix/qsa-restore ]));
      enginePhxU073 = (mkCandidate { src = phxU073Src; patches = [ ]; pname = "basalt-qwen4-phx-u073"; version = "0.7.3"; }).overrideAttrs phxNoUv;
      # PHOENIX A3 step 1: main + the production one-part prompt read (c072w port); main itself unchanged
      enginePhxMainW = (mkCandidate { src = phxMainSrc; patches = ocDirs [ ./patches/phoenix/main-c072w ]; pname = "basalt-qwen4-phx-main-w"; version = "0.7.3-cd902c8"; }).overrideAttrs phxNoUv;
      # PHOENIX II attribution: U+W with upstream 80b9e531f reverted
      enginePhxMainWA = (mkCandidate { src = phxMainSrc; patches = ocDirs [ ./patches/phoenix/main-c072w ./patches/phoenix/main-nvfp4-chunk-attn ]; pname = "basalt-qwen4-phx-main-wa"; version = "0.7.3-cd902c8"; }).overrideAttrs phxNoUv;
      enginePhxMainWD = (mkCandidate { src = phxMainSrc; patches = ocDirs [ ./patches/phoenix/main-c072w ./patches/phoenix/main-attn-dump ]; pname = "basalt-qwen4-phx-main-wd"; version = "0.7.3-cd902c8"; }).overrideAttrs phxNoUv;
      enginePhxMainWDF = (mkCandidate { src = phxMainSrc; patches = ocDirs [ ./patches/phoenix/main-c072w ./patches/phoenix/main-attn-dump ./patches/phoenix/main-attn-fix ]; pname = "basalt-qwen4-phx-main-wdf"; version = "0.7.3-cd902c8"; }).overrideAttrs phxNoUv;
      enginePhxMainWF = (mkCandidate { src = phxMainSrc; patches = ocDirs [ ./patches/phoenix/main-c072w ./patches/phoenix/main-attn-fix ]; pname = "basalt-qwen4-phx-main-wf"; version = "0.7.3-cd902c8"; }).overrideAttrs phxNoUv;
      enginePhxMainWP = (mkCandidate { src = phxMainSrc; patches = ocDirs [ ./patches/phoenix/main-c072w ./patches/phoenix/pr2606 ]; pname = "basalt-qwen4-phx-main-wp"; version = "0.7.3-cd902c8"; }).overrideAttrs phxNoUv;
      enginePhxMainWPF = (mkCandidate { src = phxMainSrc; patches = ocDirs [ ./patches/phoenix/main-c072w ./patches/phoenix/pr2606 ./patches/phoenix/pr2606-fix ]; pname = "basalt-qwen4-phx-main-wpf"; version = "0.7.3-cd902c8"; }).overrideAttrs phxNoUv;
      # post-PHOENIX: the verify-attention parity program of upstream main 7bef9ec34, with the tightened NVFP4 tolerance, without (base) and with the
      # high/low correction (patches/upstream-nvfp4-attn), built alone (BUILD_TESTING, one target) and installed as bin/qsa_verify_attn_parity
      phxUpSrc = ocSrc "7bef9ec3416f0efc8afefed55cce26d8d8ca0963" "sha256-S+sgJf1zHDD5UwwllSZT9tqN9NFTu2HhWuguooJq9CE=";
      phxParityTest = pn: ps: (mkCandidate { src = phxUpSrc; patches = ps; pname = pn; version = "0.7.3-7bef9ec"; }).overrideAttrs (o: {
        cmakeFlags = (o.cmakeFlags or [ ]) ++ [ "-DBASALT_PYTHON_ENV=OFF" "-DBUILD_TESTING=ON" ];
        buildPhase = "cmake --build . --target qsa_verify_attn_parity -j$NIX_BUILD_CORES";
        installPhase = "mkdir -p $out/bin && cp qsa_verify_attn_parity $out/bin/";
        doCheck = false; postFixup = ""; });
      phxParityBase = phxParityTest "basalt-phx-parity-base" (ocDirs [ ./patches/upstream-nvfp4-attn-testonly ]);
      phxParityFix = phxParityTest "basalt-phx-parity-fix" (ocDirs [ ./patches/upstream-nvfp4-attn ]);
      enginePhxMainWR = (mkCandidate { src = phxMainSrc; patches = ocDirs [ ./patches/phoenix/main-c072w ./patches/phoenix/main-revert-80b9e531f ]; pname = "basalt-qwen4-phx-main-wr"; version = "0.7.3-cd902c8"; }).overrideAttrs phxNoUv;
      enginePhxMain = (mkCandidate { src = phxMainSrc; patches = [ ]; pname = "basalt-qwen4-phx-main"; version = "0.7.3-cd902c8"; }).overrideAttrs phxNoUv;
      engineOcU072 = ocEngine "basalt-qwen4-oc-u072" ocU072Src [ ];
      engineOcC072 = ocEngine "basalt-qwen4-oc-c072" ocU072Src (builtins.map (f: ./patches/overclock/c072 + "/${f}") (builtins.attrNames (builtins.readDir ./patches/overclock/c072)));
      engineOcC072d = ocEngine "basalt-qwen4-oc-c072d" ocU072Src (builtins.map (f: ./patches/overclock/c072 + "/${f}") (builtins.attrNames (builtins.readDir ./patches/overclock/c072)) ++ builtins.map (f: ./patches/overclock/c072d + "/${f}") (builtins.attrNames (builtins.readDir ./patches/overclock/c072d)));
      engineOcGdnT1 = ocEngine "basalt-qwen4-oc-gdn-t1" ocU072Src (builtins.map (f: ./patches/overclock/gdn-T1 + "/${f}") (builtins.attrNames (builtins.readDir ./patches/overclock/gdn-T1)));
      engineOcGdnS2 = ocEngine "basalt-qwen4-oc-gdn-s2" ocU072Src (builtins.map (f: ./patches/overclock/gdn-S2 + "/${f}") (builtins.attrNames (builtins.readDir ./patches/overclock/gdn-S2)));
      engineOcGdnS3 = ocEngine "basalt-qwen4-oc-gdn-s3" ocU072Src (builtins.map (f: ./patches/overclock/gdn-S3 + "/${f}") (builtins.attrNames (builtins.readDir ./patches/overclock/gdn-S3)));
      engineOcC072w = ocEngine "basalt-qwen4-oc-c072w" ocU072Src (builtins.concatMap (d: builtins.map (f: d + "/${f}") (builtins.attrNames (builtins.readDir d))) [ ./patches/overclock/c072 ./patches/overclock/c072d ./patches/overclock/c072w ]);
      engineOcHcq8 = ocEngine "basalt-qwen4-oc-hcq8" ocU072Src (builtins.concatMap (d: builtins.map (f: d + "/${f}") (builtins.attrNames (builtins.readDir d))) [ ./patches/overclock/c072 ./patches/overclock/c072d ./patches/overclock/hcq8 ]);
      ocDirs = ds: builtins.concatMap (d: builtins.map (f: d + "/${f}") (builtins.attrNames (builtins.readDir d))) ds;
      engineOcCwh = ocEngine "basalt-qwen4-oc-cwh" ocU072Src (ocDirs [ ./patches/overclock/c072 ./patches/overclock/c072d ./patches/overclock/c072w ./patches/overclock/hcq8 ]);
      engineOcFoldx = ocEngine "basalt-qwen4-oc-foldx" ocFold2050Src (ocStackPatches ++ ocDirs [ ./patches/overclock/foldx ]);
      engineOcCwhn = ocEngine "basalt-qwen4-oc-cwhn" ocU072Src (ocDirs [ ./patches/overclock/c072 ./patches/overclock/c072d ./patches/overclock/c072w ./patches/overclock/hcq8 ./patches/overclock/nwr ]);
      # AFTERSHOCK AS-01: c072w + HAWKEYE FP8 indexer port (opt-in) + narrow native verifier switch
      asHk = [ ./patches/overclock/c072 ./patches/overclock/c072d ./patches/overclock/c072w ./patches/overclock/as01 ./patches/overclock/as01n ];
      engineAsHk = ocEngine "basalt-qwen4-as-hk" ocU072Src (ocDirs asHk);
      engineAsHkTests = mkCandidate {
        src = ocU072Src; patches = ocDirs asHk; withTests = true; pname = "basalt-qwen4-as-hk-tests"; version = "0.7.2";
        extraNativeBuildInputs = [ pkgs.python3 cuda135.cuda_nvdisasm ]; ctestExclude = "platform_cpu_test|model_layering|pdl_order"; pdlOrderCuobjdump = cuda135.cuda_cuobjdump;
      };
      # AFTERSHOCK AS-04: as-hk + opt-in memory gates for DFlash2 max-context capacity (all off by default)
      as04 = asHk ++ [ ./patches/overclock/as04 ];
      engineAs04 = ocEngine "basalt-qwen4-as04" ocU072Src (ocDirs as04);
      engineAs04Tests = mkCandidate {
        src = ocU072Src; patches = ocDirs as04; withTests = true; pname = "basalt-qwen4-as04-tests"; version = "0.7.2";
        extraNativeBuildInputs = [ pkgs.python3 cuda135.cuda_nvdisasm ]; ctestExclude = "platform_cpu_test|model_layering|pdl_order"; pdlOrderCuobjdump = cuda135.cuda_cuobjdump;
      };
      # AFTERSHOCK AS-02: the as-hk tree + graph launch-ahead (BASALT_QWEN4_LAUNCH_AHEAD=1, opt-in)
      asLa = asHk ++ [ ./patches/overclock/as02 ];
      engineAsLa = ocEngine "basalt-qwen4-as02" ocU072Src (ocDirs asLa);
      engineAsLaTests = mkCandidate {
        src = ocU072Src; patches = ocDirs asLa; withTests = true; pname = "basalt-qwen4-as02-tests"; version = "0.7.2";
        extraNativeBuildInputs = [ pkgs.python3 cuda135.cuda_nvdisasm ]; ctestExclude = "platform_cpu_test|model_layering|pdl_order"; pdlOrderCuobjdump = cuda135.cuda_cuobjdump;
      };
      # AFTERSHOCK AS-03: the as-hk tree + the int8-row a3b bench (bench only, no engine change); ships mid_chain_parity, no check phase
      engineAs03Bench = (mkCandidate {
        src = ocU072Src; patches = ocDirs (asHk ++ [ ./patches/overclock/as03b ]); withTests = true; pname = "basalt-qwen4-as03-bench"; version = "0.7.2";
        extraNativeBuildInputs = [ pkgs.python3 cuda135.cuda_nvdisasm ]; ctestExclude = "platform_cpu_test|model_layering|pdl_order"; pdlOrderCuobjdump = cuda135.cuda_cuobjdump;
      }).overrideAttrs (old: {
        doCheck = false;
        installPhase = old.installPhase + ''
          f=$(find . -maxdepth 4 -type f -executable -name mid_chain_parity | head -n 1)
          [ -n "$f" ] || { echo "as03-bench: mid_chain_parity was not built" >&2; exit 1; }
          cp "$f" $out/bin/
        '';
      });
      # AFTERSHOCK upstream delta: as-hk + #2123 (5caa025c: a checkpoint restore settles the last commit) + #2118 (27988641: gqa_warmup before the drafter's capture)
      engineAsUp1 = ocEngine "basalt-qwen4-as-up1" ocU072Src (ocDirs (asHk ++ [ ./patches/overclock/asup ]));
      # AS-04 research: as-up1 + BASALT_QWEN4_QSA_TRACE (selection traces, env-gated)
      engineAsTrace = ocEngine "basalt-qwen4-as-trace" ocU072Src (ocDirs (asHk ++ [ ./patches/overclock/asup ./patches/overclock/astrace ]));
      # AS-03 candidates: the bench tree + the kernel patch + a one-line MID_I8_CAND define (c1 PAD, c2 PAD|HALF, c3 PFO, c4 PAD|HALF|PFO)
      mkAs03Cand = n: (mkCandidate {
        src = ocU072Src; patches = ocDirs (asHk ++ [ ./patches/overclock/as03b ./patches/overclock/as03k ] ++ (if n == "0" then [ ] else [ ./patches/overclock/as03-c${n} ])); withTests = true; pname = "basalt-qwen4-as03-c${n}"; version = "0.7.2";
        extraNativeBuildInputs = [ pkgs.python3 cuda135.cuda_nvdisasm ]; ctestExclude = "platform_cpu_test|model_layering|pdl_order"; pdlOrderCuobjdump = cuda135.cuda_cuobjdump;
      }).overrideAttrs (old: {
        doCheck = false;
        installPhase = old.installPhase + ''
          f=$(find . -maxdepth 4 -type f -executable -name mid_chain_parity | head -n 1)
          [ -n "$f" ] || { echo "as03-c${n}: mid_chain_parity was not built" >&2; exit 1; }
          cp "$f" $out/bin/
        '';
      });
      # STARFIRE candidates built from the COMMITTED local tree work/starfire/basalt (B01 + B07/B10/B11 integration 183b00d), NOT from the
      # flake's pinned basalt input. The tree already carries the production patch chain: `patches = [ ]` applies nothing. CUDA 13.5,
      # 120-real, tests on (`ctest -L cpu` runs in the check phase). The tree is its own git repo, ignored by the outer .gitignore, so the
      # flake's git filter cannot see it; `builtins.fetchTree { type = "git"; url = "file://..." }` copies the repo at exactly that rev
      # (the committed state, working-tree dirt excluded by git itself). The flake's own .git is filtered out: it holds the outer repo's
      # object database (megabytes) and CMake never reads it.
      # 183b00d (B07/B10/B11 integration) did not compile: kv_idx_q8_on in decode/layer.cpp referenced KvPlan before
      # its definition; dfde339 moves the definition below its dependencies (body unchanged). This rev is the first
      # committed rev of the tree that builds.
      starfireSrcRev = "dfde339c7103603941b5c10949a04395b684e482";
      starfireSrc = lib.cleanSourceWith {
        filter = name: type: type == "dir" || baseNameOf name != ".git";
        src = builtins.fetchTree { type = "git"; url = "file:///home/celes/sources/celesrenata/qwen-4-35b-a3b-rtx-5090/work/starfire/basalt"; rev = starfireSrcRev; };
      };
      starfireCandidatesCpuTests = mkCandidate {
        src = starfireSrc; patches = [ ]; withTests = true; pname = "basalt-qwen4-starfire-candidates"; version = "0.7.2";
        extraNativeBuildInputs = [ pkgs.python3 cuda135.cuda_nvdisasm ];
        # model_layering and pdl_order are excluded as on every other cpu-tests output (the sandbox lacks /sys and git); the checkPhase's
        # pdl_order block stays inert because pdlOrderCuobjdump is not passed.
        ctestExclude = "platform_cpu_test|model_layering|pdl_order";
      };
      # STARFIRE SGLang stack candidates (S1 4f98a74, S2 ef86b71, S3 e4453fa; outer-repo commits over 417409e): the S1/S2/S3
      # applicable diffs in patches/starfire/basalt-sglang/ (verified SHAs c8385b1b…5941 / 11de8d76…d1e3 / dd97946b…3616) are
      # written against work/upstream/basalt @ a8c99e07 and target src/kernels/cuda/{gdn_window,iq_kernels} plus
      # src/models/qwen4exp/kernels/qsa_dec_attn*. The patched tree at work/upstream/basalt (S1/S2/S3 applied via git apply
      # on 2026-12-28; each TU compiled with nvcc 13.5 -arch=sm_120a) is gitignored by the outer repo, so the flake cannot
      # take it as a path input, and pure eval forbids builtins.storePath. The build that produced the recorded evidence in
      # results/starfire/candidates/receipts.json (sglang_stack_patched_build_2026-12-28) was evaluated from the tree while
      # it was briefly git-visible: its src input is the plain store path /nix/store/p3pdgyhb530kxqwscyg3g96xk7s1yghb-source
      # (narHash sha256-uEeJUmTC7EWw4kdtBsXWi6EL/Sb9s1dCjHlieRvEhYc=, narSize 32649544; S1/S2/S3 markers verified present).
      # That store path is NOT validly addressable in pure eval: a `file://` fetchurl of it produces a NAR whose hash does
      # not match its own recorded narHash (plain store paths are content-unregistered, so NAR serialization differs), and
      # builtins.storePath is pure-eval-forbidden. The attribute below therefore pins the recorded build's src and output
      # identities and, without --impure, fails closed with an actionable message instead of building anything unverified.
      # To rebuild: `git add -f work/upstream/basalt` (temporarily, to make the tree a flake path input), replace the two
      # values below with builtins.storePath /nix/store/p3pdgyhb530kxqwscyg3g96xk7s1yghb-source and the store path of the
      # new output, build, then `git restore --staged work/upstream/basalt`.
      starfireSglangPatchedSrc =
        if builtins.hasAttr "storePath" builtins
        then builtins.storePath "/nix/store/p3pdgyhb530kxqwscyg3g96xk7s1yghb-source"
        else throw "starfire-candidates-sglang-patched: src /nix/store/p3pdgyhb530kxqwscyg3g96xk7s1yghb-source requires --impure (builtins.storePath); see the comment above. Pure-eval rebuild needs the tree git-visible via `git add -f work/upstream/basalt`.";
      starfireCandidatesSglangPatched = mkCandidate {
        src = starfireSglangPatchedSrc; patches = [ ]; withTests = true;
        pname = "basalt-qwen4-starfire-candidates-sglang-patched"; version = "0.7.2";
        extraNativeBuildInputs = [ pkgs.python3 cuda135.cuda_nvdisasm ];
        ctestExclude = "platform_cpu_test|model_layering|pdl_order";
      };
      # Evidence pin: the recorded build output of the attribute above (built 2026-12-28 from the same src).
      starfireSglangPatchedRecordedBuild = "/nix/store/xl0a30jzz6bz8mrw2wf683j84p2kysq0-basalt-qwen4-starfire-candidates-sglang-patched-0.7.2";
      # Keep the old alias for backwards compatibility
      starfireCandidatesSglangCpuTests = starfireCandidatesCpuTests;
      # AS-03 engine: c072w + as03e (the as03k kernel patch with MID_I8_CAND default 3 = PAD|HALF); applies on the c072w set, no HAWKEYE
      as03Eng = [ ./patches/overclock/c072 ./patches/overclock/c072d ./patches/overclock/c072w ./patches/overclock/as03e ];
      engineAs03Eng = ocEngine "basalt-qwen4-as03-eng" ocU072Src (ocDirs as03Eng);
      engineAs03EngTests = mkCandidate {
        src = ocU072Src; patches = ocDirs as03Eng; withTests = true; pname = "basalt-qwen4-as03-eng-tests"; version = "0.7.2";
        extraNativeBuildInputs = [ pkgs.python3 cuda135.cuda_nvdisasm ]; ctestExclude = "platform_cpu_test|model_layering|pdl_order"; pdlOrderCuobjdump = cuda135.cuda_cuobjdump;
      };
      # AFTERSHOCK AS-06 arm F: as-hk (HAWKEYE + narrow verifier switch) + as04 memory switches + as03e (PAD+HALF) + #2123 (5caa025c)
      asF = asHk ++ [ ./patches/overclock/as04 ./patches/overclock/as03e ./patches/overclock/as2123 ];
      engineAsF = ocEngine "basalt-qwen4-as06-f" ocU072Src (ocDirs asF);
      # LEVIATHAN LV-03/LV-04: arm F + the opt-in PLE overlap probe (--exp ple_trace=1, ple_skip=1) and, if built, ple_async
      lv03 = asF ++ [ ./patches/leviathan/lv03 ];
      engineLv03 = ocEngine "basalt-qwen4-lv03" ocU072Src (ocDirs lv03);
      # LEVIATHAN LV-00: arm F + upstream #2148/#2149 (serve layer; patches/overclock/lv05up)
      lv05Up = asF ++ [ ./patches/overclock/lv05up ];
      engineAsFTests = mkCandidate {
        src = ocU072Src; patches = ocDirs asF; withTests = true; pname = "basalt-qwen4-as06-f-tests"; version = "0.7.2";
        extraNativeBuildInputs = [ pkgs.python3 cuda135.cuda_nvdisasm ]; ctestExclude = "platform_cpu_test|model_layering|pdl_order"; pdlOrderCuobjdump = cuda135.cuda_cuobjdump;
      };
      # CROWN accuracy track: arm F + LV-01 BASIN + serve fixes (lv05up) + patches/crown/acc (ple_file, hc_bf16, ...)
      crownAcc = asLv01 ++ [ ./patches/overclock/lv05up ./patches/crown/acc ];
      engineCrownAcc = ocEngine "basalt-qwen4-crown-acc" ocU072Src (ocDirs crownAcc);
      engineCrownAccTests = mkCandidate {
        src = ocU072Src; patches = ocDirs crownAcc; withTests = true; pname = "basalt-qwen4-crown-acc-tests"; version = "0.7.2";
        extraNativeBuildInputs = [ pkgs.python3 cuda135.cuda_nvdisasm ]; ctestExclude = "platform_cpu_test|model_layering|pdl_order"; pdlOrderCuobjdump = cuda135.cuda_cuobjdump;
      };
      engineLv05Up = ocEngine "basalt-qwen4-lv05-up" ocU072Src (ocDirs lv05Up);
      # LEVIATHAN LV-05 debug engines (not stacked into any default): arm F + astrace + lv05dbg (score trace, env-gated) and + lv05dbgrnd (FP32 pooled rows hold E4M3-rounded values)
      lv05Dbg = asF ++ [ ./patches/overclock/astrace ./patches/overclock/lv05dbg ];
      engineLv05Dbg = ocEngine "basalt-qwen4-lv05-dbg" ocU072Src (ocDirs lv05Dbg);
      engineLv05DbgRnd = ocEngine "basalt-qwen4-lv05-dbgrnd" ocU072Src (ocDirs (lv05Dbg ++ [ ./patches/overclock/lv05dbgrnd ]));
      engineLv05UpTests = mkCandidate {
        src = ocU072Src; patches = ocDirs lv05Up; withTests = true; pname = "basalt-qwen4-lv05-up-tests"; version = "0.7.2";
        extraNativeBuildInputs = [ pkgs.python3 cuda135.cuda_nvdisasm ]; ctestExclude = "platform_cpu_test|model_layering|pdl_order"; pdlOrderCuobjdump = cuda135.cuda_cuobjdump;
      };
      # LEVIATHAN LV-02: arm F + the opt-in verification-window stats (BASALT_QWEN4_LV02_STATS) and what follows from them
      lv02Dirs = asF ++ [ ./patches/overclock/lv02 ];
      engineLv02 = ocEngine "basalt-qwen4-lv02" ocU072Src (ocDirs lv02Dirs);
      # ctest -L cpu runs in the check phase; the output also ships lv02_expert_bench and lv02_stats_parity (GPU tests, never run by the build)
      engineLv02Tests = (mkCandidate {
        src = ocU072Src; patches = ocDirs lv02Dirs; withTests = true; pname = "basalt-qwen4-lv02-tests"; version = "0.7.2";
        extraNativeBuildInputs = [ pkgs.python3 cuda135.cuda_nvdisasm ]; ctestExclude = "platform_cpu_test|model_layering|pdl_order"; pdlOrderCuobjdump = cuda135.cuda_cuobjdump;
      }).overrideAttrs (old: {
        installPhase = old.installPhase + ''
          f=$(find . -maxdepth 4 -type f -executable -name lv02_expert_bench | head -n 1)
          [ -n "$f" ] || { echo "lv02-tests: lv02_expert_bench was not built" >&2; exit 1; }
          cp "$f" $out/bin/
          g=$(find . -maxdepth 4 -type f -executable -name lv02_stats_parity | head -n 1)
          [ -n "$g" ] || { echo "lv02-tests: lv02_stats_parity was not built" >&2; exit 1; }
          cp "$g" $out/bin/
        '';
      });
      # LEVIATHAN LV-01 BASIN: arm F + opt-in full-history tiered KV (--kv nvfp4 --kv-resident N streams K/V from pinned host RAM)
      asLv01 = asF ++ [ ./patches/overclock/lv01 ];
      engineLv01 = ocEngine "basalt-qwen4-lv01" ocU072Src (ocDirs asLv01);
      engineLv01Tests = (mkCandidate {
        src = ocU072Src; patches = ocDirs asLv01; withTests = true; pname = "basalt-qwen4-lv01-tests"; version = "0.7.2";
        extraNativeBuildInputs = [ pkgs.python3 cuda135.cuda_nvdisasm ]; ctestExclude = "platform_cpu_test|model_layering|pdl_order"; pdlOrderCuobjdump = cuda135.cuda_cuobjdump;
      }).overrideAttrs (old: {
        # conversation_store_test and ple_reader_concurrency_test pass in 8-12 s on gremlin-2/4 but time out (120 s, also on three
        # consecutive reruns) on the gremlin-1 offload builder, where the daemon kept sending this build. Build where sched.py
        # placed it; every test still runs and must pass.
        preferLocalBuild = true;
        # the GPU-labelled parity programs are built by withTests but not installed: keep them for the gpuq jobs (never run by the build)
        installPhase = old.installPhase + ''
          for t in kv_stream_parity kv_nvfp4_parity; do
            f=$(find . -maxdepth 4 -type f -executable -name "$t" | head -n 1)
            if [ -z "$f" ]; then echo "lv01-tests: $t was not built" >&2; exit 1; fi
            cp "$f" $out/bin/$t
          done
        '';
      });
      # CROWN base (CR-00): arm F + LV-01 BASIN (0001-0011) + LV-00 serve fixes (#2148 allowed_tools, #2149 truncated tool calls)
      crownBase = asF ++ [ ./patches/overclock/lv01 ./patches/overclock/lv05up ];
      crownUp = crownBase ++ [
        ./patches/crown/up2252-monitor ./patches/crown/up2219-fifo-cancel ./patches/crown/up2253-worker-sync
        ./patches/crown/up2251-grammar ./patches/crown/up2177-draft-vocab ./patches/crown/up2194-draft-vocab-24k
        ./patches/crown/up2230-midchain-staging ./patches/crown/up2232-gdn-fork
      ];
      engineCrownBase = ocEngine "basalt-qwen4-crown-base" ocU072Src (ocDirs crownBase);
      engineCrownBaseTests = (mkCandidate {
        src = ocU072Src; patches = ocDirs crownBase; withTests = true; pname = "basalt-qwen4-crown-base-tests"; version = "0.7.2";
        extraNativeBuildInputs = [ pkgs.python3 cuda135.cuda_nvdisasm ]; ctestExclude = "platform_cpu_test|model_layering|pdl_order"; pdlOrderCuobjdump = cuda135.cuda_cuobjdump;
      }).overrideAttrs (old: {
        # conversation_store_test and ple_reader_concurrency_test pass in 8-12 s on gremlin-2/4 but time out (120 s, also on three
        # consecutive reruns) on the gremlin-1 offload builder, where the daemon kept sending this build. Build where sched.py
        # placed it; every test still runs and must pass.
        preferLocalBuild = true;
        # the GPU-labelled parity programs are built by withTests but not installed: keep them for the gpuq jobs (never run by the build)
        installPhase = old.installPhase + ''
          for t in kv_stream_parity kv_nvfp4_parity; do
            f=$(find . -maxdepth 4 -type f -executable -name "$t" | head -n 1)
            if [ -z "$f" ]; then echo "crown-base-tests: $t was not built" >&2; exit 1; fi
            cp "$f" $out/bin/$t
          done
        '';
      });
      engineCrownUp = ocEngine "basalt-qwen4-crown-up" ocU072Src (ocDirs crownUp);
      engineCrownUpTests = (mkCandidate {
        src = ocU072Src; patches = ocDirs crownUp; withTests = true; pname = "basalt-qwen4-crown-up-tests"; version = "0.7.2";
        extraNativeBuildInputs = [ pkgs.python3 cuda135.cuda_nvdisasm ]; ctestExclude = "platform_cpu_test|model_layering|pdl_order"; pdlOrderCuobjdump = cuda135.cuda_cuobjdump;
      }).overrideAttrs (old: {
        # conversation_store_test and ple_reader_concurrency_test pass in 8-12 s on gremlin-2/4 but time out (120 s, also on three
        # consecutive reruns) on the gremlin-1 offload builder, where the daemon kept sending this build. Build where sched.py
        # placed it; every test still runs and must pass.
        preferLocalBuild = true;
        # the GPU-labelled parity programs are built by withTests but not installed: keep them for the gpuq jobs (never run by the build)
        installPhase = old.installPhase + ''
          for t in kv_stream_parity kv_nvfp4_parity mid_chain_parity dec_moe_parity; do
            f=$(find . -maxdepth 4 -type f -executable -name "$t" | head -n 1)
            if [ -z "$f" ]; then echo "crown-up-tests: $t was not built" >&2; exit 1; fi
            cp "$f" $out/bin/$t
          done
        '';
      });
      # CROWN upstream expansion II (Amendment II s7): crown-up + #2284 DFlash2 proposal ownership (ported; see docs/crown/CR04B_UPSTREAM.md)
      crownUp2 = crownUp ++ [
        ./patches/crown/up2284-dflash2-ownership
        ./patches/crown/up2385-hc-wide-window ./patches/crown/up2387-bf16-router-gate   # exact, on by default
        ./patches/crown/up2gates-env                                                   # BASALT_QWEN4_{COST_DEPTH,PREFILL_YIELD,REPLY_REUSE}, default off
        ./patches/crown/up2323-cost-aware-depth ./patches/crown/up2331-interruptible-prefill ./patches/crown/up2380-reply-reuse
        # #2322 (solo DFlash2 graph reuse) is blocked by dependency: see docs/crown/CR04B_UPSTREAM.md
      ];
      engineCrownUp2 = ocEngine "basalt-qwen4-crown-up2" ocU072Src (ocDirs crownUp2);
      engineCrownUp2Tests = (mkCandidate {
        src = ocU072Src; patches = ocDirs crownUp2; withTests = true; pname = "basalt-qwen4-crown-up2-tests"; version = "0.7.2";
        extraNativeBuildInputs = [ pkgs.python3 cuda135.cuda_nvdisasm ]; ctestExclude = "platform_cpu_test|model_layering|pdl_order"; pdlOrderCuobjdump = cuda135.cuda_cuobjdump;
      }).overrideAttrs (old: {
        preferLocalBuild = true;
        installPhase = old.installPhase + ''
          for t in kv_stream_parity kv_nvfp4_parity mid_chain_parity dec_moe_parity hc_fp8_mix_parity hc_fused_parity mmvf_multi_parity; do
            f=$(find . -maxdepth 4 -type f -executable -name "$t" | head -n 1)
            if [ -z "$f" ]; then echo "crown-up2-tests: $t was not built" >&2; exit 1; fi
            cp "$f" $out/bin/$t
          done
        '';
      });
      # CROWN release candidate (Amendment III, step 1): crown-up + #2284 DFlash2 proposal ownership + crown-mem (CR-07 elastic memory, CR-08 prefix reuse)
      # patches/crown/rc is basalt crown-rc (git -C /tmp/wt-crown-rc) minus crown-up2, one squashed commit; tree id checked against crown-rc
      crownRc0 = crownUp ++ [ ./patches/crown/up2284-dflash2-ownership ./patches/crown/rc ];   # the step 1 candidate (engine gpchdg6m, the control of step 2)
      # step 2 (RECLAMATION) keeps bundle B (#2385, #2387): +3.9% on the mixed-context point, neutral elsewhere, parity and greedy identity unchanged (docs/crown/CR10_RECLAMATION.md)
      crownRc = crownRc0 ++ [ ./patches/crown/rc-b-hc ];
      engineCrownRc = ocEngine "basalt-qwen4-crown-rc" ocU072Src (ocDirs crownRc);
      engineCrownRcTests = (mkCandidate {
        src = ocU072Src; patches = ocDirs crownRc; withTests = true; pname = "basalt-qwen4-crown-rc-tests"; version = "0.7.2";
        extraNativeBuildInputs = [ pkgs.python3 cuda135.cuda_nvdisasm ]; ctestExclude = "platform_cpu_test|model_layering|pdl_order"; pdlOrderCuobjdump = cuda135.cuda_cuobjdump;
      }).overrideAttrs (old: {
        preferLocalBuild = true;  # as crown-up-tests: two CPU tests time out on the gremlin-1 offload builder
        installPhase = old.installPhase + ''
          for t in kv_stream_parity kv_nvfp4_parity kv_host_vmm_probe mid_chain_parity dec_moe_parity hc_fp8_mix_parity hc_fused_parity mmvf_multi_parity; do
            f=$(find . -maxdepth 4 -type f -executable -name "$t" | head -n 1)
            if [ -z "$f" ]; then echo "crown-rc-tests: $t was not built" >&2; exit 1; fi
            cp "$f" $out/bin/$t
          done
        '';
      });
      # CROWN packs (FEAT-001): crown-rc has no K8V5; crownRc ++ the k8v5 patch dir is the single engine for every family. K8V5 is inert without --kv k8v5.
      crownRcK8v5Patches = ocDirs crownRc ++ builtins.filter (f: lib.hasSuffix ".patch" (toString f)) (ocDirs [ ./patches/crown/k8v5 ]);
      engineCrownRcK8v5 = ocEngine "basalt-qwen4-crown-rc-k8v5" ocU072Src crownRcK8v5Patches;
      engineCrownRcK8v5Tests = (mkCandidate {
        src = ocU072Src; patches = crownRcK8v5Patches; withTests = true; pname = "basalt-qwen4-crown-rc-k8v5-tests"; version = "0.7.2";
        extraNativeBuildInputs = [ pkgs.python3 cuda135.cuda_nvdisasm ]; ctestExclude = "platform_cpu_test|model_layering|pdl_order"; pdlOrderCuobjdump = cuda135.cuda_cuobjdump;
      }).overrideAttrs (old: {
        preferLocalBuild = true;
        installPhase = old.installPhase + ''
          for t in kv_stream_parity kv_nvfp4_parity kv_host_vmm_probe mid_chain_parity dec_moe_parity hc_fp8_mix_parity hc_fused_parity mmvf_multi_parity; do
            f=$(find . -maxdepth 4 -type f -executable -name "$t" | head -n 1)
            if [ -z "$f" ]; then echo "crown-rc-k8v5-tests: $t was not built" >&2; exit 1; fi
            cp "$f" $out/bin/$t
          done
        '';
      });
      # CROWN step 2 (RECLAMATION): crown-rc + bundle B (#2385, #2387: exact, on by default) + the up2 env gates (default off) + C #2323 + E #2331, #2380
      # patches/crown/rc-* are cherry-picks (-x) of basalt crown-up2 f8f9f2f28..7e4144b81 onto basalt crown-rc (qfn_serve.cpp: the gates' log lines kept next to crown-mem's kv_ledger_say)
      crownRecl = crownRc ++ [
        ./patches/crown/rc-gates ./patches/crown/rc-c-depth ./patches/crown/rc-e-yield ./patches/crown/rc-e-reply
      ];
      # CROWN KTOP-NORM (terminal directive, bounded experiment): crown-rc + opt-in BASALT_QWEN4_KTOP=<r> / BASALT_QWEN4_KTOP_NORM=token_alpha
      # (sglang PR 57197 Eq. 4); patches/crown/ktop-norm = git format-patch of basalt basalt-crown-ktop since 6161f9cbe (crown-rc tree)
      crownKtop = crownRc ++ [ ./patches/crown/ktop-norm ];
      engineCrownKtop = ocEngine "basalt-qwen4-crown-ktop" ocU072Src (ocDirs crownKtop);
      engineCrownKtopTests = (mkCandidate {
        src = ocU072Src; patches = ocDirs crownKtop; withTests = true; pname = "basalt-qwen4-crown-ktop-tests"; version = "0.7.2";
        extraNativeBuildInputs = [ pkgs.python3 cuda135.cuda_nvdisasm ]; ctestExclude = "platform_cpu_test|model_layering|pdl_order"; pdlOrderCuobjdump = cuda135.cuda_cuobjdump;
      }).overrideAttrs (old: {
        preferLocalBuild = true;  # as crown-rc-tests
        installPhase = old.installPhase + ''
          for t in kv_stream_parity kv_nvfp4_parity kv_host_vmm_probe mid_chain_parity dec_moe_parity dec_commit_parity route_plan_parity hc_fp8_mix_parity hc_fused_parity mmvf_multi_parity; do
            f=$(find . -maxdepth 4 -type f -executable -name "$t" | head -n 1)
            if [ -z "$f" ]; then echo "crown-ktop-tests: $t was not built" >&2; exit 1; fi
            cp "$f" $out/bin/$t
          done
        '';
      });
      engineCrownRecl = ocEngine "basalt-qwen4-crown-rc2" ocU072Src (ocDirs crownRecl);
      engineCrownReclTests = (mkCandidate {
        src = ocU072Src; patches = ocDirs crownRecl; withTests = true; pname = "basalt-qwen4-crown-rc2-tests"; version = "0.7.2";
        extraNativeBuildInputs = [ pkgs.python3 cuda135.cuda_nvdisasm ]; ctestExclude = "platform_cpu_test|model_layering|pdl_order"; pdlOrderCuobjdump = cuda135.cuda_cuobjdump;
      }).overrideAttrs (old: {
        preferLocalBuild = true;
        installPhase = old.installPhase + ''
          for t in kv_stream_parity kv_nvfp4_parity kv_host_vmm_probe mid_chain_parity dec_moe_parity hc_fp8_mix_parity hc_fused_parity mmvf_multi_parity; do
            f=$(find . -maxdepth 4 -type f -executable -name "$t" | head -n 1)
            if [ -z "$f" ]; then echo "crown-rc2-tests: $t was not built" >&2; exit 1; fi
            cp "$f" $out/bin/$t
          done
        '';
      });
      # CROWN upstream track 3 (rc2): crown-rc + accepted upstream ports (#2378 tools, #2436 prefill cancel sync, #2415 verifier width; #2418 not applicable: it needs aa9651e3f); announced in docs/crown/CR04C_UPSTREAM.md, must not change afterwards
      # (the RECLAMATION probe engine formerly called basalt-crown-rc2 is crownRecl above; same pname, same store path)
      crownRc2 = crownRc ++ [
        ./patches/crown/up2378-batch-identity ./patches/crown/up2436-prefill-cancel-sync ./patches/crown/up2415-verifier-width
      ];
      engineCrownRc2 = ocEngine "basalt-qwen4-crown-rc2" ocU072Src (ocDirs crownRc2);
      engineCrownRc2Tests = (mkCandidate {
        src = ocU072Src; patches = ocDirs crownRc2; withTests = true; pname = "basalt-qwen4-crown-rc2-tests"; version = "0.7.2";
        extraNativeBuildInputs = [ pkgs.python3 cuda135.cuda_nvdisasm ]; ctestExclude = "platform_cpu_test|model_layering|pdl_order"; pdlOrderCuobjdump = cuda135.cuda_cuobjdump;
      }).overrideAttrs (old: {
        preferLocalBuild = true;
        installPhase = old.installPhase + ''
          for t in kv_stream_parity kv_nvfp4_parity kv_host_vmm_probe mid_chain_parity dec_moe_parity hc_fp8_mix_parity hc_fused_parity mmvf_multi_parity prefill_cancel_stream_sync_test; do
            f=$(find . -maxdepth 4 -type f -executable -name "$t" | head -n 1)
            if [ -z "$f" ]; then echo "crown-rc2-tests: $t was not built" >&2; exit 1; fi
            cp "$f" $out/bin/$t
          done
        '';
      });
      # CROWN upstream track 3 (rc2-pc): rc2 + #2434 prefix checkpoint batching (issue #2429). The patch dir carries upstream 67bf76a6f and cf1bf951f (qwen4exp prompt folding, which
      # crown-rc lacks and #2434 builds on) and cb72dff29 (#2434; its merge 42b23672e only follows upstream's file split). rc2 itself is unchanged.
      crownRc2Pc = crownRc2 ++ [ ./patches/crown/up2434-prefix-batching ];
      engineCrownRc2Pc = ocEngine "basalt-qwen4-crown-rc2-pc" ocU072Src (ocDirs crownRc2Pc);
      engineCrownRc2PcTests = (mkCandidate {
        src = ocU072Src; patches = ocDirs crownRc2Pc; withTests = true; pname = "basalt-qwen4-crown-rc2-pc-tests"; version = "0.7.2";
        extraNativeBuildInputs = [ pkgs.python3 cuda135.cuda_nvdisasm ]; ctestExclude = "platform_cpu_test|model_layering|pdl_order"; pdlOrderCuobjdump = cuda135.cuda_cuobjdump;
      }).overrideAttrs (old: {
        preferLocalBuild = true;
        installPhase = old.installPhase + ''
          for t in kv_stream_parity kv_nvfp4_parity kv_host_vmm_probe mid_chain_parity dec_moe_parity hc_fp8_mix_parity hc_fused_parity mmvf_multi_parity prefill_cancel_stream_sync_test; do
            f=$(find . -maxdepth 4 -type f -executable -name "$t" | head -n 1)
            if [ -z "$f" ]; then echo "crown-rc2-pc-tests: $t was not built" >&2; exit 1; fi
            cp "$f" $out/bin/$t
          done
        '';
      });
      # CROWN release closeout P1 (rc2-p1): rc2 + #2361 (upstream d8103e666, one ring-write launch per layer for a DFlash2 batch commit). #2545 (GDN fold) and #2509 (SpecPolicy)
      # do not apply to rc2 (they need upstream's verify_kernels split cc2da3ef4, batch draft graphs and window chains). rc2 itself is unchanged; qualified separately (CR15_RC2_PROTOCOL.md section 2).
      crownRc2P1 = crownRc2 ++ [ ./patches/crown/up2361-dflash2-batch-commit ];
      engineCrownRc2P1 = ocEngine "basalt-qwen4-crown-rc2-p1" ocU072Src (ocDirs crownRc2P1);
      # CROWN FEAT-003 diagnostic (sanitizer baseline): crown-up without #2230, tests only, ships mid_chain_parity
      crownUpNo2230 = builtins.filter (d: d != ./patches/crown/up2230-midchain-staging) crownUp;
      engineCrownUpNo2230 = ocEngine "basalt-qwen4-crown-up-no2230" ocU072Src (ocDirs crownUpNo2230);   # the native-decode probe's middle arm
      engineCrownUpNo2230Tests = (mkCandidate {
        src = ocU072Src; patches = ocDirs crownUpNo2230; withTests = true; pname = "basalt-qwen4-crown-up-no2230-tests"; version = "0.7.2";
        extraNativeBuildInputs = [ pkgs.python3 cuda135.cuda_nvdisasm ]; ctestExclude = "platform_cpu_test|model_layering|pdl_order"; pdlOrderCuobjdump = cuda135.cuda_cuobjdump;
      }).overrideAttrs (old: {
        preferLocalBuild = true;
        installPhase = old.installPhase + ''
          for t in mid_chain_parity; do
            f=$(find . -maxdepth 4 -type f -executable -name "$t" | head -n 1)
            if [ -z "$f" ]; then echo "crown-up-no2230-tests: $t was not built" >&2; exit 1; fi
            cp "$f" $out/bin/$t
          done
        '';
      });
      # CROWN CR-07/CR-08 (elastic heterogeneous memory, prefix reuse): arm F + lv01 BASIN + lv05up (#2148/#2149) + crown/mem
      # (git -C /tmp/wt-crown-mem format-patch lv01-basin..crown-mem). Only *.patch files count, so the dir may hold just .keep.
      # crownBase (docs/crown/CROWN_BASE.md, flake ef27147 attr basalt-crown-base) is defined above: the same list, the same patch trees (checked by git tree ids)
      crownMemPatches = ocDirs crownBase
        ++ builtins.filter (f: lib.hasSuffix ".patch" (toString f)) (ocDirs [ ./patches/crown/mem ]);
      engineCrownMem = ocEngine "basalt-qwen4-crown-mem" ocU072Src crownMemPatches;
      engineCrownMemTests = (mkCandidate {
        src = ocU072Src; patches = crownMemPatches; withTests = true; pname = "basalt-qwen4-crown-mem-tests"; version = "0.7.2";
        extraNativeBuildInputs = [ pkgs.python3 cuda135.cuda_nvdisasm ]; ctestExclude = "platform_cpu_test|model_layering|pdl_order"; pdlOrderCuobjdump = cuda135.cuda_cuobjdump;
      }).overrideAttrs (old: {
        preferLocalBuild = true;  # as engineLv01Tests: two CPU tests time out on the gremlin-1 offload builder
        # GPU-labelled programs built by withTests, installed for the gpuq jobs (never run by the build); missing optional ones are skipped
        installPhase = old.installPhase + ''
          for t in kv_stream_parity kv_nvfp4_parity kv_host_vmm_probe; do
            f=$(find . -maxdepth 4 -type f -executable -name "$t" | head -n 1)
            if [ -z "$f" ]; then echo "crown-mem-tests: $t was not built" >&2; exit 1; fi
            cp "$f" $out/bin/$t
          done
        '';
      });
      # CROWN CR-03 (sparse-indexer accuracy): the LV-01 BASIN + LV-05 serving-fix stack with the scaled indexer key formats.
      # patches/crown/indexer is generated by tools/crown/cr03_build.sh (git format-patch of /tmp/wt-crown-idx crown-idx); only *.patch files are applied
      # (the dir also holds a README so an empty dir is tracked). indexer-dbg adds the selection/score traces for the Stage 0 screen.
      crownDirs = ds: builtins.concatMap (d: builtins.map (f: d + "/${f}") (lib.filter (f: lib.hasSuffix ".patch" f) (builtins.attrNames (builtins.readDir d)))) ds;
      crownIdx = crownBase ++ [ ./patches/crown/indexer ];
      crownIdxDbg = crownIdx ++ [ ./patches/crown/indexer-dbg ];
      crownPatches = ds: ocDirs (builtins.filter (d: !(lib.hasPrefix (toString ./patches/crown) (toString d))) ds) ++ crownDirs (builtins.filter (d: lib.hasPrefix (toString ./patches/crown) (toString d)) ds);
      engineCrownIdx = ocEngine "basalt-qwen4-crown-idx" ocU072Src (crownPatches crownIdx);
      engineCrownIdxDbg = ocEngine "basalt-qwen4-crown-idx-dbg" ocU072Src (crownPatches crownIdxDbg);
      crownIdx2179t = crownIdx ++ [ ./patches/crown/indexer-2179t ];   # CR-03 #2179: the parity/bench test only (the A/B baseline)
      crownIdx2179 = crownIdx ++ [ ./patches/crown/indexer-2179 ];     # test + the butterfly kernel
      engine2179 = ocEngine "basalt-qwen4-crown-idx-2179" ocU072Src (crownPatches crownIdx2179);
      crownIdxTestsOf = pname: ds: (mkCandidate {
        src = ocU072Src; patches = crownPatches ds; withTests = true; inherit pname; version = "0.7.2";
        extraNativeBuildInputs = [ pkgs.python3 cuda135.cuda_nvdisasm ]; ctestExclude = "platform_cpu_test|model_layering|pdl_order"; pdlOrderCuobjdump = cuda135.cuda_cuobjdump;
      }).overrideAttrs (old: {
        preferLocalBuild = true;
        # the GPU-labelled parity programs are built by withTests but not installed: keep them for the gpuq jobs (never run by the build)
        installPhase = old.installPhase + ''
          for t in kv_stream_parity kv_nvfp4_parity qsa_scores_parity conversation_snapshot_test prompt_split_state_test qsa_key_format_parity; do
            f=$(find . -maxdepth 4 -type f -executable -name "$t" | head -n 1)
            if [ -z "$f" ]; then echo "crown-idx-tests: $t was not built" >&2; exit 1; fi
            cp "$f" $out/bin/$t
          done
        '';
      });
      engineCrownIdxTests = crownIdxTestsOf "basalt-qwen4-crown-idx-tests" crownIdx;
      engineCrownIdx2179tTests = crownIdxTestsOf "basalt-qwen4-crown-idx-2179t-tests" crownIdx2179t;
      engineCrownIdx2179Tests = crownIdxTestsOf "basalt-qwen4-crown-idx-2179-tests" crownIdx2179;
      # CROWN K8V5 (docs/crown/CR07B_K8V5.md): crown-mem + crown/k8v5 (git -C /tmp/wt-crown-k8v5 format-patch 05b28adc4..crown-k8v5): --kv k8v5 under --kv-resident
      crownK8v5Patches = crownMemPatches
        ++ builtins.filter (f: lib.hasSuffix ".patch" (toString f)) (ocDirs [ ./patches/crown/k8v5 ]);
      engineCrownK8v5 = ocEngine "basalt-qwen4-crown-k8v5" ocU072Src crownK8v5Patches;
      engineCrownK8v5Tests = (mkCandidate {
        src = ocU072Src; patches = crownK8v5Patches; withTests = true; pname = "basalt-qwen4-crown-k8v5-tests"; version = "0.7.2";
        extraNativeBuildInputs = [ pkgs.python3 cuda135.cuda_nvdisasm ]; ctestExclude = "platform_cpu_test|model_layering|pdl_order"; pdlOrderCuobjdump = cuda135.cuda_cuobjdump;
      }).overrideAttrs (old: {
        preferLocalBuild = true;
        installPhase = old.installPhase + ''
          for t in kv_stream_parity kv_nvfp4_parity kv_k8v5_parity conversation_snapshot_test prompt_split_state_test; do
            f=$(find . -maxdepth 4 -type f -executable -name "$t" | head -n 1)
            if [ -z "$f" ]; then echo "crown-k8v5-tests: $t was not built" >&2; exit 1; fi
            cp "$f" $out/bin/$t
          done
        '';
      });
      # CROWN CR-02B (bounded NVFP4 F6 KV writer evaluation): crown-mem + patches/crown/f6kv (git -C /tmp/wt-crown-f6 format-patch crown-mem..crown-f6)
      crownF6Patches = crownMemPatches
        ++ builtins.filter (f: lib.hasSuffix ".patch" (toString f)) (ocDirs [ ./patches/crown/f6kv ]);
      engineCrownF6 = ocEngine "basalt-qwen4-crown-f6" ocU072Src crownF6Patches;
      engineCrownF6Tests = (mkCandidate {
        src = ocU072Src; patches = crownF6Patches; withTests = true; pname = "basalt-qwen4-crown-f6-tests"; version = "0.7.2";
        extraNativeBuildInputs = [ pkgs.python3 cuda135.cuda_nvdisasm ]; ctestExclude = "platform_cpu_test|model_layering|pdl_order"; pdlOrderCuobjdump = cuda135.cuda_cuobjdump;
      }).overrideAttrs (old: {
        preferLocalBuild = true;
        installPhase = old.installPhase + ''
          for t in kv_stream_parity kv_nvfp4_parity kv_nvfp4_f6_parity kv_host_vmm_probe; do
            f=$(find . -maxdepth 4 -type f -executable -name "$t" | head -n 1)
            if [ -z "$f" ]; then echo "crown-f6-tests: $t was not built" >&2; exit 1; fi
            cp "$f" $out/bin/$t
          done
        '';
      });
      engineOcMainM = ocEngine "basalt-qwen4-oc-main-m" ocMainMSrc [ ];
      engineOcFold = ocEngine "basalt-qwen4-oc-fold2050" ocFold2050Src [ ];
      engineOcStack = ocEngine "basalt-qwen4-oc-stack2098" ocFold2050Src (builtins.map (f: ./patches/overclock/stack + "/${f}") (builtins.attrNames (builtins.readDir ./patches/overclock/stack)));
      ocStackPatches = builtins.map (f: ./patches/overclock/stack + "/${f}") (builtins.attrNames (builtins.readDir ./patches/overclock/stack));
      engineOcStackTests = (mkCandidate {
        src = ocFold2050Src; patches = ocStackPatches; withTests = true; pname = "basalt-qwen4-oc-stack2098-tests"; version = "0.7.2";
        extraNativeBuildInputs = [ pkgs.python3 cuda135.cuda_nvdisasm ]; ctestExclude = "platform_cpu_test|model_layering|pdl_order"; pdlOrderCuobjdump = cuda135.cuda_cuobjdump;
      }).overrideAttrs (old: {
        installPhase = old.installPhase + ''
          for n in gdn_fold_parity gdn_commit_fuse_bench qsa_seg_parity qsa_prompt_attn_parity; do
            f=$(find . -maxdepth 4 -type f -executable -name "$n" | head -n 1)
            if [ -n "$f" ]; then cp "$f" $out/bin/; fi
          done
        '';
      });
      engineOcPr2035 = ocEngine "basalt-qwen4-oc-pr2035" ocPr2035Src [ ];
      engineOcPr2022 = ocEngine "basalt-qwen4-oc-pr2022" ocPr2022Src [ ];
      engineOcPr2037 = ocEngine "basalt-qwen4-oc-pr2037" ocPr2037Src [ ];
      engineTests = mk { withTests = true; pname = "basalt-qwen4-tests"; };
      wrappers = pkgs.callPackage ./nix/wrappers.nix { basalt = engine; };
      # Pinned by the nixpkgs revision above; Hypothesis drives the FOXFIRE property tests.
      foxfirePython = pkgs.python3.withPackages (ps: with ps; [ pytest hypothesis pyyaml numpy safetensors requests ml-dtypes ]);
      # `basalt serve` runs `python -m serve.server` (third_party basalt requirements.txt): jinja2, regex, psutil, pillow, pypdf, tqdm,
      # pyyaml, numpy. foxfire-python lacks them, so FL-02 to FL-04 pass this interpreter with `--python`. Not used by FL-01.
      serveEnv = pkgs.python3.withPackages (ps: with ps; [ numpy jinja2 markupsafe regex pyyaml tqdm pillow pypdf psutil ]);
      qwen4 = pkgs.symlinkJoin { name = "qwen4-rtx"; paths = [ wrappers engine ]; };
    in
    {
      packages.${system} = {
        # GPU development tools (gpuq, boundary switch, telemetry, Gremlin build scheduler, benchmark and OmniRoute probes): nix/foxfire-gpu-tools.nix
        foxfire-gpu-tools = pkgs.callPackage ./nix/foxfire-gpu-tools.nix { };
        # the Python environment `basalt serve --python` needs (serve.server); pass it as my.foxfire.serveEnv outside esnixi
        foxfire-serve-env = serveEnv;
        default = foxfire64;
        foxfire64 = foxfire64;
        basalt-foxfire64 = engine64;
        inherit qwen4 wrappers;
        # the interpreter FL-01 freezes and runs with (executor, fl_step.py); staged by `nix copy` like the engine
        foxfire-python = foxfirePython;
        serve-python = serveEnv;
        basalt = engine;
        basalt-tests = engineTests;
        # STARFIRE candidate engine compiled from the committed local tree work/starfire/basalt (mkCandidate: CUDA 13.5, 120-real, tests on)
        starfire-candidates = starfireCandidatesCpuTests;
        # STARFIRE SGLang stack candidates (S1/S2/S3): same committed tree at starfireSrcRev (see the comment above the derivation;
        # the S1/S2/S3 patches target files this tree does not carry, so none is applied — recorded in results/starfire/candidates/receipts.json)
        starfire-candidates-sglang = starfireCandidatesSglangCpuTests;
        # STARFIRE SGLang patched tree: work/upstream/basalt with S1/S2/S3 applied via git apply
        starfire-candidates-sglang-patched = starfireCandidatesSglangPatched;
        basalt-server = engineServer;
        basalt-fp4-candidate = engineFp4;
        basalt-spectre-candidate = engineSpectre;
        basalt-upstream-assimilation = engineUpstream;
        basalt-upstream-cuda135 = engineUpstream135;
        basalt-upstream-diag = engineUpstreamDiag;
        basalt-upstream-cpu-tests = engineUpstreamCpuTests;
        basalt-upstream-kvreport = engineUpstreamKvReport;
        basalt-upstream-f6 = engineUpstreamF6;
        basalt-upstream-kv = engineUpstreamKv;
        basalt-ncu-replay = engineNcuReplay;
        basalt-upstream-occupancy = engineUpstreamOccupancy;
        basalt-upstream-dflash2 = engineUpstreamDflash2;
        basalt-upstream-dflash2-cpu-tests = engineUpstreamDflash2CpuTests;
        basalt-upstream-gridlock = engineUpstreamGridlock;
        basalt-upstream-gridlock-cpu-tests = engineUpstreamGridlockCpuTests;
        basalt-upstream-wildfire2 = engineUpstreamWildfire2;
        basalt-upstream-wildfire2-cpu-tests = engineUpstreamWildfire2CpuTests;
        basalt-expert-e2e = engineExpertE2e;
        basalt-ghostwire-candidate = engineGhostwire;
        basalt-up07-r0d = engineUp07R0d;
        basalt-up07-r0d-cuda135 = engineUp07R0d135;
        basalt-up07-r0d-cuda135-real = engineUp07R0d135Real;
        basalt-up07-r0d-cuda135-real-front = engineUp07R0d135RealFront;
        basalt-up07-r0d-cpu-tests = engineUp07R0dCpuTests;
        basalt-up07-r0d-cuda135-cpu-tests = engineUp07R0d135CpuTests;
        basalt-up07-r0d-g1 = engineUp07R0dG1;
        basalt-photon-v3 = enginePhotonV3;
        basalt-photon-v3-cpu-tests = enginePhotonV3CpuTests;
        basalt-photon-bench-v2 = enginePhotonBenchV2;
        basalt-photon-bench-v3 = enginePhotonBenchV3;
        basalt-up07-r0d-g1-cpu-tests = engineUp07R0dG1CpuTests;
        basalt-up07-batch-a = engineUp07BatchA;
        basalt-up07-batch-a-cuda135 = engineUp07BatchA135;
        basalt-up07-batch-a-cpu-tests = engineUp07BatchACpuTests;
        basalt-up07-mtpwin = engineUp07Mtpwin;
        basalt-up07-mtpwin-cpu-tests = engineUp07MtpwinCpuTests;
        basalt-up07-mtpwin-c135 = engineUp07MtpwinC135;
        basalt-up07-mtpwin-c135-cpu-tests = engineUp07MtpwinC135CpuTests;
        basalt-up07-hawkeye = engineUp07Hawkeye;
        basalt-up07-hawkeye2 = engineUp07Hawkeye2;
        basalt-up07-hawkeye2-cpu-tests = engineUp07Hawkeye2CpuTests;
        basalt-up07-hawkeye2-gpu-tests = engineUp07Hawkeye2GpuTests;
        basalt-up07-hawkeye3 = engineUp07Hawkeye3;
        basalt-up07-hawkeye3-cpu-tests = engineUp07Hawkeye3CpuTests;
        basalt-oc-u072 = engineOcU072;
        basalt-oc-c072 = engineOcC072;
        basalt-oc-c072d = engineOcC072d;
        basalt-oc-gdn-t1 = engineOcGdnT1;
        basalt-oc-gdn-s2 = engineOcGdnS2;
        basalt-oc-gdn-s3 = engineOcGdnS3;
        basalt-oc-c072w = engineOcC072w;
        basalt-oc-hcq8 = engineOcHcq8;
        basalt-oc-cwh = engineOcCwh;
        basalt-oc-foldx = engineOcFoldx;
        basalt-oc-cwhn = engineOcCwhn;
        basalt-as-hk = engineAsHk;
        basalt-as-hk-tests = engineAsHkTests;
        basalt-as-up1 = engineAsUp1;
        basalt-as-trace = engineAsTrace;
        basalt-as02 = engineAsLa;
        basalt-as02-tests = engineAsLaTests;
        basalt-as03-bench = engineAs03Bench;
        basalt-as04 = engineAs04;
        basalt-as04-tests = engineAs04Tests;
        basalt-as03-c0 = mkAs03Cand "0";
        basalt-as03-c1 = mkAs03Cand "1";
        basalt-as03-c2 = mkAs03Cand "2";
        basalt-as03-c3 = mkAs03Cand "3";
        basalt-as03-c4 = mkAs03Cand "4";
        basalt-as03-eng = engineAs03Eng;
        basalt-as06-f = engineAsF;
        basalt-lv03 = engineLv03;
        basalt-lv05-up = engineLv05Up;
        basalt-crown-acc = engineCrownAcc;
        basalt-crown-acc-tests = engineCrownAccTests;
        basalt-lv05-dbg = engineLv05Dbg;
        basalt-lv05-dbgrnd = engineLv05DbgRnd;
        basalt-as06-f-tests = engineAsFTests;
        basalt-lv05-up-tests = engineLv05UpTests;
        basalt-lv02 = engineLv02;
        basalt-lv02-tests = engineLv02Tests;
        basalt-lv01 = engineLv01;
        basalt-lv01-tests = engineLv01Tests;
        basalt-crown-base = engineCrownBase;
        basalt-crown-base-tests = engineCrownBaseTests;
        basalt-crown-up = engineCrownUp;
        basalt-crown-up-tests = engineCrownUpTests;
        basalt-crown-up2 = engineCrownUp2;
        basalt-crown-up2-tests = engineCrownUp2Tests;
        basalt-crown-rc = engineCrownRc;
        basalt-crown-rc-tests = engineCrownRcTests;
        basalt-crown-rc-k8v5 = engineCrownRcK8v5;
        basalt-crown-rc-k8v5-tests = engineCrownRcK8v5Tests;
        basalt-crown-recl = engineCrownRecl;
        basalt-crown-recl-tests = engineCrownReclTests;
        basalt-crown-rc2 = engineCrownRc2;
        basalt-crown-rc2-tests = engineCrownRc2Tests;
        basalt-crown-ktop = engineCrownKtop;
        basalt-crown-ktop-tests = engineCrownKtopTests;
        basalt-crown-rc2-pc = engineCrownRc2Pc;
        basalt-crown-rc2-p1 = engineCrownRc2P1;
        basalt-phx-u073 = enginePhxU073;
        basalt-phx-main = enginePhxMain;
        basalt-phx-main-w = enginePhxMainW;
        basalt-phx-main-wr = enginePhxMainWR;
        basalt-phx-parity-base = phxParityBase;
        basalt-phx-parity-fix = phxParityFix;
        basalt-phx-main-wp = enginePhxMainWP;
        basalt-phx-main-wpf = enginePhxMainWPF;
        basalt-phx-main-wdf = enginePhxMainWDF;
        basalt-phx-main-wf = enginePhxMainWF;
        basalt-phx-main-wd = enginePhxMainWD;
        basalt-phx-main-wa = enginePhxMainWA;
        basalt-phx-qsadbg = enginePhxQsaDbg;
        basalt-phx-qsar = enginePhxQsaR;
        basalt-phx-fp8h = enginePhxFp8H;
        basalt-phx-fp8b = enginePhxFp8B;
        basalt-phx-hown = enginePhxHOwn;
        basalt-phx-hinv = enginePhxHInv;
        basalt-phx-bis155 = enginePhxBis155;
        basalt-phx-bisr3a = enginePhxBisR3A;
        basalt-phx-bisr3b = enginePhxBisR3B;
        basalt-phx-bisr3c = enginePhxBisR3C;
        basalt-phx-bisc21 = enginePhxBisC21;
        basalt-phx-bisc42 = enginePhxBisC42;
        basalt-phx-bisc63 = enginePhxBisC63;
        basalt-phx-bis310 = enginePhxBis310;
        basalt-phx-bis465 = enginePhxBis465;
        basalt-crown-rc2-pc-tests = engineCrownRc2PcTests;
        basalt-crown-up-no2230 = engineCrownUpNo2230;
        basalt-crown-up-no2230-tests = engineCrownUpNo2230Tests;
        basalt-crown-mem = engineCrownMem;
        basalt-crown-mem-tests = engineCrownMemTests;
        basalt-crown-idx = engineCrownIdx;
        basalt-crown-idx-tests = engineCrownIdxTests;
        basalt-crown-idx-dbg = engineCrownIdxDbg;
        basalt-crown-idx-2179 = engine2179;
        basalt-crown-idx-2179-tests = engineCrownIdx2179Tests;
        basalt-crown-idx-2179t-tests = engineCrownIdx2179tTests;
        basalt-crown-k8v5 = engineCrownK8v5;
        basalt-crown-k8v5-tests = engineCrownK8v5Tests;
        basalt-crown-f6 = engineCrownF6;
        basalt-crown-f6-tests = engineCrownF6Tests;
        basalt-as03-eng-tests = engineAs03EngTests;
        basalt-oc-main-m = engineOcMainM;
        basalt-oc-fold2050 = engineOcFold;
        basalt-oc-stack2098 = engineOcStack;
        basalt-oc-stack2098-tests = engineOcStackTests;
        basalt-oc-pr2035 = engineOcPr2035;
        basalt-oc-pr2022 = engineOcPr2022;
        basalt-oc-pr2037 = engineOcPr2037;
        basalt-integrated = engineIntegrated;
        basalt-integrated-cpu-tests = engineIntegratedCpuTests;
        basalt-pi-unity = piEngine "basalt-qwen4-pi-unity" piUnity;
        basalt-pi-df2-solo = piEngine "basalt-qwen4-pi-df2-solo" piDf2Solo;
        basalt-pi-df2-batched = piEngine "basalt-qwen4-pi-df2-batched" piDf2Batched;
        basalt-pi-i8head = piEngine "basalt-qwen4-pi-i8head" piI8Head;
        basalt-pi-nw03 = piEngine "basalt-qwen4-pi-nw03" piNw03;
        basalt-pi-nw04 = piEngine "basalt-qwen4-pi-nw04" piNw04;
        basalt-pi-unity-cpu-tests = piTests "basalt-qwen4-pi-unity-cpu-tests" piUnity "qwen4exp_dense_i8_test";
        basalt-pi-df2-solo-cpu-tests = piTests "basalt-qwen4-pi-df2-solo-cpu-tests" piDf2Solo "qwen4exp_dflash2_checks_test|qwen4exp_dflash2_report_test";
        basalt-pi-df2-batched-cpu-tests = piTests "basalt-qwen4-pi-df2-batched-cpu-tests" piDf2Batched "qwen4exp_dflash2_checks_test|qwen4exp_dflash2_report_test";
        basalt-pi-i8head-cpu-tests = piTests "basalt-qwen4-pi-i8head-cpu-tests" piI8Head "mtp_plan_bytes_test|qwen4exp_dense_i8_test";
        basalt-up07-e2e = engineUp07E2e;
        basalt-up07-bck = engineUp07Bck;
        basalt-up07-bcf = engineUp07Bcf;
        basalt-up07-bcf-cpu-tests = engineUp07BcfCpuTests;
        # WILDFIRE wf-07 kernel-class microbenchmark (dp4a vs BF16 mma vs block-scaled E2M1 mma); built with nvcc only, no GPU; run in a window
        fp4-microbench = cuda.backendStdenv.mkDerivation {
          pname = "fp4-microbench"; version = "1";
          src = ./tools/wildfire/microbench;
          nativeBuildInputs = [ cuda.cuda_nvcc cuda.cuda_cuobjdump cuda.cuda_nvdisasm ];
          buildInputs = [ cuda.cuda_cudart (lib.getOutput "static" cuda.cuda_cudart) ];
          dontConfigure = true;
          buildPhase = "nvcc -O3 -std=c++17 -lineinfo -gencode arch=compute_120a,code=sm_120a -o fp4_microbench fp4_microbench.cu";
          installPhase = "mkdir -p $out/bin && cp fp4_microbench $out/bin/ && cuobjdump -sass -res-usage $out/bin/fp4_microbench > $out/sass.txt";
        };
        # WILDFIRE X-RAY: Nsight tooling from the same pinned nixpkgs and CUDA 13.3 package set as the control (13.5 variants not used)
        nsight-systems = cuda.nsight_systems;
        nsight-compute = cuda.nsight_compute;
        nsight-closure = pkgs.symlinkJoin { name = "nsight-closure"; paths = [ cuda.nsight_systems cuda.nsight_compute ]; };
      };
      apps.${system}.default = { type = "app"; program = "${foxfire64}/bin/foxfire"; };
      nixosModules = rec {
        default = import ./nix/module.nix { inherit self; };
        qwen4-rtx-exp = default;
        foxfire = { lib, ... }: {
          imports = [ ./deploy/foxfire/nixos/foxfire.nix ];
          my.foxfire.engine64 = lib.mkDefault "${engine64}";
          my.foxfire.serveEnv = lib.mkDefault "${serveEnv}";
          my.foxfire.expertProfile = lib.mkDefault "${engine64}/data/profiles/qwen4exp-40x256.prof";
        };
      };
      checks.${system} = {
        # builds BUILD_TESTING=ON and runs only `ctest -L cpu` in the sandbox (no GPU device)
        basalt-cpu-tests = engineTests;
        basalt-f6-golden = f6GoldenCheck;
      } // (import ./nix/checks.nix { inherit self nixpkgs pkgs system foxfirePython; });
      devShells.${system}.foxfire = pkgs.mkShell { packages = [ foxfirePython self.packages.${system}.foxfire-gpu-tools ]; };
    };
}
