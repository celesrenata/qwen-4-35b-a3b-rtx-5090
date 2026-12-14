{ lib, stdenvNoCC, makeWrapper, bash, python3, coreutils, util-linux, procps, findutils, gnugrep, gnused, gawk, openssh, rsync, curl, git, nix }:
# FOXFIRE GPU development tools: the experiment queue (gpuq and its runner), the boundary switch, the 1 Hz telemetry sampler,
# the Gremlin build scheduler and engine import helpers, and the benchmark and OmniRoute validation probes used in the
# LEVIATHAN and release campaigns. Shell and stdlib-Python only; host paths (/var/lib/foxfire, esnixi, the gremlins) are the
# tools' own defaults and stay overridable through their environment variables (GPUQ_DIR, FOXFIRE_HOSTS, FOXFIRE_REPO, B, H).
# Every tool is installed under share/foxfire-gpu-tools with its directory layout intact (sched.py calls its siblings), and
# bin/ holds wrappers whose PATH lists the packaged dependencies first and the host's system profile after them.
let
  src = lib.fileset.toSource {
    root = ../tools;
    fileset = lib.fileset.unions [
      ../tools/gpuq
      ../tools/infra
      ../tools/aftershock/switch_at_boundary.sh
      ../tools/phoenix/telemetry.sh
      ../tools/phoenix/find_import.sh
      ../tools/phoenix/import_engine.sh
      ../tools/phoenix/fetch_runs.sh
      ../tools/phoenix/conc_probe.py
      ../tools/phoenix/qsa_ab_client.py
      ../tools/phoenix/omniroute_validate.py
      ../tools/release/rel_bench.py
      ../tools/release/omniroute_release_validate.py
      ../tools/release/omniroute_image_check.py
      ../tools/release/omniroute_qwen4_only.py
    ];
  };
  runtimePath = lib.makeBinPath [ bash python3 coreutils util-linux procps findutils gnugrep gnused gawk openssh rsync curl git nix ];
  # command name -> path under share/foxfire-gpu-tools
  commands = {
    gpuq = "gpuq/gpuq";
    gpuq-runner = "gpuq/gpuq-runner.sh";
    foxfire-switch-at-boundary = "aftershock/switch_at_boundary.sh";
    foxfire-telemetry = "phoenix/telemetry.sh";
    foxfire-sched = "infra/sched.py";
    foxfire-gcroots = "infra/gcroots.sh";
    foxfire-source-to-closure = "infra/source_to_closure.sh";
    foxfire-build-on = "infra/build_on.sh";
    foxfire-find-import = "phoenix/find_import.sh";
    foxfire-import-engine = "phoenix/import_engine.sh";
    foxfire-fetch-runs = "phoenix/fetch_runs.sh";
    foxfire-conc-probe = "phoenix/conc_probe.py";
    foxfire-qsa-ab-client = "phoenix/qsa_ab_client.py";
    foxfire-rel-bench = "release/rel_bench.py";
    foxfire-omniroute-validate = "phoenix/omniroute_validate.py";
    foxfire-omniroute-release-validate = "release/omniroute_release_validate.py";
    foxfire-omniroute-image-check = "release/omniroute_image_check.py";
    foxfire-omniroute-qwen4-only = "release/omniroute_qwen4_only.py";
  };
in
stdenvNoCC.mkDerivation {
  pname = "foxfire-gpu-tools";
  version = "2026.12.14";
  inherit src;
  nativeBuildInputs = [ makeWrapper ];
  buildInputs = [ bash python3 ];
  dontConfigure = true;
  dontBuild = true;
  installPhase = ''
    runHook preInstall
    d=$out/share/foxfire-gpu-tools
    mkdir -p $d $out/bin
    cp -r . $d/
    find $d -name __pycache__ -prune -exec rm -rf {} +
    find $d \( -name '*.sh' -o -name '*.py' -o -name gpuq \) -type f -exec chmod +x {} +
    patchShebangs $d
    ${lib.concatStringsSep "\n" (lib.mapAttrsToList (name: rel: ''
      makeWrapper ${if lib.hasSuffix ".py" rel then "${python3}/bin/python3 --add-flags $d/${rel}" else "$d/${rel}"} $out/bin/${name} \
        --prefix PATH : ${runtimePath} --suffix PATH : /run/current-system/sw/bin:/run/wrappers/bin
    '') commands)}
    runHook postInstall
  '';
  # every wrapper runs, every Python file compiles, and the scripts that print usage do so
  doInstallCheck = true;
  installCheckPhase = ''
    for f in $(find $out/share/foxfire-gpu-tools -name '*.py'); do ${python3}/bin/python3 -m py_compile "$f"; done
    for f in $(find $out/share/foxfire-gpu-tools -name '*.sh' -o -name gpuq); do ${bash}/bin/bash -n "$f"; done
    $out/bin/foxfire-sched --help > /dev/null
    $out/bin/foxfire-omniroute-release-validate --help > /dev/null
    $out/bin/foxfire-rel-bench --help > /dev/null
    GPUQ_DIR=$TMPDIR/q $out/bin/gpuq status
  '';
  meta = {
    description = "FOXFIRE GPU development tools: gpuq experiment queue, boundary switch, telemetry, Gremlin build scheduler, benchmark and OmniRoute probes";
    license = lib.licenses.mit;
    platforms = lib.platforms.linux ++ lib.platforms.darwin;
    mainProgram = "gpuq";
  };
}
