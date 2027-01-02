let base = (builtins.getFlake (toString ../../..)).packages.x86_64-linux.basalt-phx-fp8h;
in assert base.outPath == builtins.getEnv "B";
base.overrideAttrs (old: {
  pname = "basalt-ff66-stock-bfaaa75";
  version = "0.12.0";
  src = builtins.path {path=./upstream; name="basalt-bfaaa75"; filter=path: type: builtins.baseNameOf path != ".git";};
  patches = [];
  cmakeFlags = old.cmakeFlags ++ [ "-DBASALT_PYTHON_ENV=OFF" ];
  postConfigure = "";
  installPhase = ''
    mkdir -p "$out"
    cp -r "$NIX_BUILD_TOP/$sourceRoot"/{bin,data,serve,tools,pyproject.toml,LICENSE} "$out/"
  '';
})
