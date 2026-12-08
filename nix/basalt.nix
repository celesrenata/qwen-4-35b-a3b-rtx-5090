# Basalt (jesdga95/basalt, MIT) built for the qwen4exp model only (Qwen4-35B-A3B runs on the Flash-Next engine), sm_120. New FOXFIRE candidates: CUDA 13.5 + "120-real" through flake.nix mkCandidate (docs/phoenix/CUDA135_COMPARISON.md).
# Modelled on inkling-2-mini-rtx-5090/nix/basalt.nix. The build runs in the nix sandbox, which has no /dev/nvidia*:
# it touches no GPU. `withTests` builds the parity programs (shipped, never run by the build).
{ lib, stdenv, cmake, ninja, cuda, src, patches ? [ ], withTests ? false, pname ? "basalt-qwen4", jobs ? 8, version ? "0.6.2"
, cudaArchitectures ? "120"
, frontLoad ? null # path of a list file for ninja-front-load.awk (nix/ninja-front-load.txt): start the longest CUDA TUs first. null keeps every existing derivation unchanged
, extraNativeBuildInputs ? [ ], ctestExclude ? "platform_cpu_test|model_layering", pdlOrderCuobjdump ? null }:
stdenv.mkDerivation ({
  inherit pname src patches;
  inherit version; # CMakeLists.txt project() at the pinned rev (default 0.6.2; PHOENIX UP07 passes its own through mk)
  nativeBuildInputs = [ cmake ninja cuda.cuda_nvcc ] ++ extraNativeBuildInputs;
  # libcublas: tools/vision links CUDA::cublas (Inkling's build hit a configure error without it)
  buildInputs = [ cuda.cuda_cudart (lib.getOutput "static" cuda.cuda_cudart) cuda.libcublas ];
  cmakeFlags = [
    "-GNinja"
    "-DBASALT_MODELS=qwen4exp" # required by cmake/models.cmake (no default); leaves the other models out
    "-DCMAKE_CUDA_ARCHITECTURES=${cudaArchitectures}" # default "120": every existing derivation keeps its identity. FOXFIRE CUDA 13.5: "120-real" (cmake/target_arch.cmake accepts it) drops the embedded compute_120 PTX; new candidates only
    "-DCMAKE_BUILD_TYPE=Release"
    "-DBUILD_TESTING=${if withTests then "ON" else "OFF"}"
  ];
  enableParallelBuilding = true;
  # Compile parallelism. The default 8 bounds a build on the production host, where Inkling serves requests, and keeps every
  # existing derivation (control, candidates) byte-identical. New candidates should pass `jobs = null`: no -j is added here, so
  # nixpkgs' ninja hook uses the building host's NIX_BUILD_CORES (gremlin-1: 16, esnixi: 12), or pass an explicit number.
  ninjaFlags = lib.optional (jobs != null) "-j${toString jobs}";
  # Only the `cpu` label (no GPU or driver needed). platform_cpu_test and model_layering cannot run in the sandbox
  # (they read /sys/devices/system/cpu and `git ls-files`), the same two exclusions as the Inkling build.
  doCheck = withTests;
  checkPhase = ''
    runHook preCheck
    ctest -L cpu -E '^(${ctestExclude})$' --output-on-failure -j1${lib.optionalString (pdlOrderCuobjdump != null) ("\n" + ''
      # PHOENIX UP07: upstream's pdl_order test (CMakeLists.txt) needs python3 and cuobjdump next to nvcc, which the sandbox lacks;
      # run the same audit (the SASS of the three kernel targets against tools/pdl_order.allow, no GPU) with the cuobjdump package
      python3 "$NIX_BUILD_TOP/$sourceRoot/tools/check_pdl_order.py" --cuobjdump ${pdlOrderCuobjdump}/bin/cuobjdump \
        CMakeFiles/kernels.dir CMakeFiles/kernels_tile.dir CMakeFiles/model_qwen4exp_kernels.dir'')}
    runHook postCheck
  '';
  # basalt_ship_to_bin puts the executables in <source>/bin; the engine finds data/ and sibling programs relative to bin/.
  installPhase = ''
    runHook preInstall
    mkdir -p $out
    cp -r "$NIX_BUILD_TOP/$sourceRoot/bin" $out/bin
    cp -r "$NIX_BUILD_TOP/$sourceRoot"/{data,serve,tools,requirements.txt,LICENSE} $out/
    ${lib.optionalString withTests ''
      find . -maxdepth 3 -type f -executable \( -name 'qwen4exp_*' -o -name platform_cpu_test \) -exec cp {} $out/bin/ \;
    ''}
    runHook postInstall
  '';
  meta = {
    description = "Basalt inference engine, qwen4exp (Qwen4-35B-A3B) only, sm_120";
    homepage = "https://github.com/jesdga95/basalt";
    license = lib.licenses.mit;
    platforms = [ "x86_64-linux" ];
  };
} // lib.optionalAttrs (frontLoad != null) {
  # Same build graph and commands, different order of the build statements: ninja starts equal-weight ready edges in file order, and the
  # five dec_moe*.cu TUs (300 to 363 s each) otherwise start 35 s late and set the tail. See .agents/tasks/foxfire-closeout/cuda-tail.md.
  postConfigure = ''
    awk -v boost=5 -v list=${frontLoad} -f ${./ninja-front-load.awk} build.ninja > build.ninja.new
    mv build.ninja.new build.ninja
  '';
})
