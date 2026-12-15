# Docker image of the FOXFIRE release engine `basalt serve` (Qwen4-35B-A3B on CUDA).
# Contents: the engine store path (bin/basalt + data/ + serve/) and the serveEnv Python environment `basalt serve
# --python` needs (serve.server: numpy, jinja2, ...). The model pack is NOT in the image: mount it at runtime and pass
# it as the PACK argument, mirroring deploy/foxfire/foxfire-primary-run.sh. Run with --gpus all; the NVIDIA driver is
# injected by the container runtime, the image ships only CUDA user-space from the nix closure.
# Output: a gzipped docker-archive tarball (${name}.tar.gz), loadable with `docker load`; tools/docker/push-ghcr.sh pushes it with crane.
{ lib, pkgs, engine, serveEnv, name, tag ? "latest" }:
let
  dt = pkgs.dockerTools;
in
dt.buildLayeredImage {
  inherit name tag;
  contents = [ engine serveEnv dt.caCertificates pkgs.bash ];
  extraCommands = ''
    mkdir -p tmp
    chmod 1777 tmp
  '';
  config = {
    User = "root";
    Env = [
      "PATH=${lib.makeBinPath [ engine serveEnv pkgs.bash ]}"
      # same defaults as deploy/foxfire/foxfire-primary-run.sh
      "CUDA_MODULE_LOADING=LAZY"
      "HOME=/tmp"
    ];
    # `basalt serve PACK --python INTERP ...` (foxfire-primary-run.sh): Cmd carries the engine-side defaults;
    # override Cmd, or mount a pack over /data and pass its path. Example:
    #   docker run --gpus all -v /path/to/pack:/data:ro IMAGE \
    #     /data/Qwen4-35B-A3B-NVFP4.basalt --python ${serveEnv}/bin/python3 --host 0.0.0.0 --port 8080
    Entrypoint = [ "${engine}/bin/basalt" "serve" ];
    Cmd = [
      "/data/model.basalt"
      "--python" "${serveEnv}/bin/python3"
      "--host" "0.0.0.0"
      "--port" "8080"
    ];
    ExposedPorts = { "8080/tcp" = { }; };
    WorkingDir = "/data";
  };
  meta.description = "FOXFIRE release engine: basalt serve for Qwen4-35B-A3B (pack mounted at runtime, --gpus all)";
  meta.mainProgram = "basalt";
}