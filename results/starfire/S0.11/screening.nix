# STARFIRE screening build — one derivation, all independent default-off candidates compiled together.
#
# Engine tree: the nested repo work/starfire/basalt (this file lives in work/starfire/basalt/screening/).
# Base commit 11c6f68f2a16d1656bbb4919d4f3794fd5c115b7 = the parent repo's work/starfire/basalt at
# dfde339c7103603941b5c10949a04395b684e482 (basalt 0.7.2 + the B01/B07/B10/B11 integration 183b00d + the
# KvPlan ordering fix dfde339), archived byte-for-byte with `git archive` and committed as the nested repo's
# initial commit. The nested repo then carries one commit per applicable S candidate, in patch-manifest order:
#   8df17b7 S1  patches/starfire/basalt-sglang/0001-gdn-rec-narrow-verify-window.patch
#   b41c023 S3  patches/starfire/basalt-sglang/0002-gu-lowm40-nvfp4-rows2-one-token.patch
#   28773ce S2  patches/starfire/basalt-sglang/0003-qsa-verify-deep-stage.patch
#   b25cb2d S4  patches/starfire/basalt-sglang/0004-pair-tile-ring-depth.patch   <- screening rev (default)
# Every candidate is default off (see ../results/starfire/screening-build.md); with every toggle unset the
# binary behaves as the all-off baseline (the B07/B10/B11 gates and the four S gates all read their
# environment variables / --exp flags, default off).
#
# Exclusions, each recorded in results/starfire/screening-build.md:
#   B11  — excluded by the task directive (round-2 GPU-screening disposition also excluded it). NOTE: the base
#          tree dfde339 nonetheless CARRIES the B11 gate from integration 183b00d (the pre-repair spelling
#          BASALT_QWEN4_GND_LAZY_AFTER_EXPERTS, which is off by default). It is inert with the variable unset
#          or 0, so the all-off equivalence holds; the repaired GDN spelling was not applied here.
#   S5   — rejected (worker-5 verdict "DO NOT BUILD"; receipts.json worker-5.verdict). No patch was ever written.
#   B01  — NOT a blocked item: the i8g8 spec has no applicable engine patch (its intended_target files, e.g.
#          qsa_key_format.hpp, do not exist in this tree). The tree instead carries the B01 ENGINE track from
#          commits 005e4a1/62f605f (BASALT_QWEN4_QSA_SELECTOR, default 0 = off), which is what compiles here.
#   adaptive drafting (AD1) — no applicable diff against this tree (its base is a8c99e0); not compiled here.
#
# Build configuration: identical to the flake's mkCandidate convention (flake.nix:54) — CUDA 13.5
# (cudaPackages_13_5), CMAKE_CUDA_ARCHITECTURES=120-real, Release, BUILD_TESTING=ON with `ctest -L cpu` in
# the check phase, ctestExclude "platform_cpu_test|model_layering|pdl_order". `patches = [ ]`: the tree
# already carries everything (the same convention as the flake's starfireCandidatesCpuTests).
#
# Reproduce (from the repository root, with this directory present):
#   nix-build work/starfire/basalt/screening/eval.nix -o ./result-sf-screening
# eval.nix pins nixpkgs from the outer repo's flake.lock and the engine tree from the nested repo at
# b25cb2d (the S4 screening HEAD), so the build is reproducible without --impure. This file alone is not
# a complete entry point: it takes src/stdenv/cuda as parameters (callPackage contract). The parent
# repo's flake.nix does NOT expose a `starfire-screening` attribute (its starfireSrc hard-codes the
# production host path and pins dfde339, the base before the S patches); eval.nix is the entry point.
{ lib
, stdenv
, cmake
, ninja
, cuda
, python3
, src
}:
let
  pname = "basalt-qwen4-starfire-screening";
  version = "0.7.2";
in
stdenv.mkDerivation {
  inherit pname src version;
  nativeBuildInputs = [ cmake ninja cuda.cuda_nvcc python3 ];
  buildInputs = [ cuda.cuda_cudart (lib.getOutput "static" cuda.cuda_cudart) cuda.libcublas ];
  cmakeFlags = [
    "-GNinja"
    "-DBASALT_MODELS=qwen4exp"
    "-DCMAKE_CUDA_ARCHITECTURES=120-real"
    "-DCMAKE_BUILD_TYPE=Release"
    "-DBUILD_TESTING=ON"
  ];
  enableParallelBuilding = true;
  doCheck = true;
  checkPhase = ''
    runHook preCheck
    ctest -L cpu -E '^(platform_cpu_test|model_layering|pdl_order)$' --output-on-failure -j1
    runHook postCheck
  '';
  installPhase = ''
    runHook preInstall
    mkdir -p $out
    cp -r "$NIX_BUILD_TOP/$sourceRoot/bin" $out/bin
    cp -r "$NIX_BUILD_TOP/$sourceRoot"/{data,serve,tools,requirements.txt,LICENSE} $out/
    find . -maxdepth 3 -type f -executable \( -name 'qwen4exp_*' -o -name platform_cpu_test \) -exec cp {} $out/bin/ \;
    runHook postInstall
  '';
  meta = {
    description = "STARFIRE screening build: basalt qwen4exp @ dfde339 + S1/S3/S2/S4 applicable diffs, all default-off candidates in one binary";
    homepage = "https://github.com/jesdga95/basalt";
    license = lib.licenses.mit;
    platforms = [ "x86_64-linux" ];
  };
}
