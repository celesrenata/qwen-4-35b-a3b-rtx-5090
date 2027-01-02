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
    description = "STARFIRE screening build: basalt qwen4exp @ dfde339 + recovered B07 B10 and S1 S3, all default-off candidates in one binary";
    homepage = "https://github.com/jesdga95/basalt";
    license = lib.licenses.mit;
    platforms = [ "x86_64-linux" ];
  };
}
