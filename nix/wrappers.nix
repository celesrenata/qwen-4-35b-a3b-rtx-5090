# Wrapper names for programs Basalt really builds or ships. Nothing is invented.
#   qwen4-infer   = bin/basalt           CLI and `--serve` stdin/stdout engine mode
#   qwen4-plan    = bin/basalt-plan      memory planner (exists in the qwen4exp build)
#   qwen4-probe   = bin/basalt-probe     hardware and model probe
#   qwen4-bench   = bin/basalt-bench
#   qwen4-api     = python -m serve.server --engine-bin bin/basalt   (OpenAI/Anthropic-compatible server)
#   qwen4-convert = tools/convert/convert.py inside a pinned Python environment (CPU only; run on the build host)
{ lib, writeShellScriptBin, symlinkJoin, python3, basalt }:
let
  pyEnv = python3.withPackages (ps: with ps; [ numpy jinja2 markupsafe regex pyyaml tqdm pillow psutil ]);
  infer = writeShellScriptBin "qwen4-infer" ''exec ${basalt}/bin/basalt "$@"'';
  plan = writeShellScriptBin "qwen4-plan" ''exec ${basalt}/bin/basalt-plan "$@"'';
  probe = writeShellScriptBin "qwen4-probe" ''exec ${basalt}/bin/basalt-probe "$@"'';
  bench = writeShellScriptBin "qwen4-bench" ''exec ${basalt}/bin/basalt-bench "$@"'';
  api = writeShellScriptBin "qwen4-api" ''
    cd ${basalt}
    exec ${pyEnv}/bin/python -m serve.server --engine-bin ${basalt}/bin/basalt "$@"
  '';
  convert = writeShellScriptBin "qwen4-convert" ''
    exec ${pyEnv}/bin/python ${basalt}/tools/convert/convert.py "$@"
  '';
in
symlinkJoin { name = "qwen4-wrappers"; paths = [ infer plan probe bench api convert ]; }
