# services.qwen4-rtx-exp: Basalt's server for Qwen4-35B-A3B on the RTX 5090, EXPERIMENTAL.
# Never wantedBy anything (started by hand or by a queued job), loopback only, port 18082. It follows the GPU lease convention of inkling2-rtx
# (an exclusive flock on the lease file around the server).
# Homelab operating policy of 2026-12-09 (docs/OPERATING_POLICY.md): the production-protection pieces of the earlier design are gone. There is
# no ExecStartPre guard on production or on GPU memory in use, no ExecStopPost that restores production, no RuntimeMaxSec, no qwen4-window tool.
# Stopping Inkling to run this is the operator's normal step. Restart = "no": an experiment never loops.
{ self }:
{ config, lib, pkgs, ... }:
let
  cfg = config.services.qwen4-rtx-exp;
  inherit (lib) mkOption mkEnableOption mkIf types;
  loopback = [ "127.0.0.1" "::1" ];
  healthUrl = "http://${if cfg.host == "::1" then "[::1]" else cfg.host}:${toString cfg.port}/health";
  launcher =
    if cfg.gpuLaunch != null then "${pkgs.python3}/bin/python3 ${cfg.gpuLaunch}"
    else "${pkgs.util-linux}/bin/flock --exclusive ${cfg.gpuLockFile}";
  args = [
    "--model" cfg.modelPath "--host" cfg.host "--port" (toString cfg.port) "--alias" cfg.modelAlias
    "--kv" cfg.kv "--parallel" (toString cfg.slots) "--max-context" (toString cfg.maxContext)
    "--expert-profile" cfg.expertProfile "--vision" "off"
  ] ++ lib.optionals (cfg.pleIo != null) [ "--ple-io" cfg.pleIo ]
    ++ [ "--spec" (if cfg.mtp then toString cfg.specWindow else "1") ]
    ++ cfg.extraArgs;
in
{
  options.services.qwen4-rtx-exp = {
    enable = mkEnableOption "the experimental Qwen4-35B-A3B service (declares the unit; never started automatically)";
    package = mkOption { type = types.package; default = self.packages.${pkgs.stdenv.hostPlatform.system}.default; description = "Package providing bin/qwen4-api."; };
    modelPath = mkOption { type = types.str; default = ""; description = "Converted .basalt pack, outside /home and /root."; };
    expertProfile = mkOption { type = types.nullOr types.str; default = null; description = "Expert profile file for qwen4exp-40x256 (required: serve refuses without one). A placeholder is acceptable for first light; replace with a measured profile."; };
    host = mkOption { type = types.str; default = "127.0.0.1"; description = "Loopback only."; };
    port = mkOption { type = types.port; default = 18082; description = "Experimental port. 18081 is production."; };
    modelAlias = mkOption { type = types.str; default = "qwen4-35b-a3b"; };
    kv = mkOption { type = types.enum [ "fp16" "int8" "q4_0" "nvfp4" "k8v4" "k8v5" ]; default = "nvfp4"; description = "Engine --kv value, one of fp16 (the engine default), int8, q4_0, nvfp4, k8v4, k8v5 (options.cpp). nvfp4 is Hadamard-rotated 4-bit (qfn_run.cpp); whether it matches the trained representation is Gate Q3. int8 is what upstream reports as working."; };
    slots = mkOption { type = types.ints.positive; default = 6; };
    maxContext = mkOption { type = types.ints.positive; default = 262144; };
    mtp = mkOption { type = types.bool; default = true; description = "MTP speculation on. false passes --spec 1: no speculation, the drafter is not loaded and prompt lookup is off (src/models/qwen4exp/cli/options.cpp, normalize_speculation_options)."; };
    specWindow = mkOption { type = types.ints.between 2 16; default = 8; description = "--spec window with MTP on. 8 is the engine default reported upstream (issue #1256). Gate Q6/backlog item 9 tune it."; };
    pleIo = mkOption { type = types.nullOr (types.enum [ "ram" "direct" ]); default = null; description = "N-gram table I/O: `ram` (mmap + mlock) or `direct` (SSD reads with a row cache), the two values options.cpp accepts. null: engine default. Gate Q2 decides."; };
    extraArgs = mkOption { type = types.listOf types.str; default = [ ]; };
    extraEnv = mkOption { type = types.attrsOf types.str; default = { }; };
    gpuLockFile = mkOption { type = types.str; default = "/run/arcane-gpu/5090.lock"; description = "The host's GPU lease, the same one inkling2-rtx takes."; };
    gpuLaunch = mkOption { type = types.nullOr types.path; default = null; description = "The host's gpu_launch.py, if used by production."; };
    readyTimeoutSec = mkOption { type = types.ints.positive; default = 900; };
    user = mkOption { type = types.str; default = "vllm"; };
    group = mkOption { type = types.str; default = "vllm"; };
  };
  config = mkIf cfg.enable {
    assertions = [
      { assertion = builtins.elem cfg.host loopback; message = "services.qwen4-rtx-exp.host must be loopback."; }
      { assertion = cfg.port != 18081; message = "services.qwen4-rtx-exp.port must not be the production port 18081."; }
      { assertion = cfg.modelPath != ""; message = "services.qwen4-rtx-exp.modelPath must be set."; }
      { assertion = cfg.expertProfile != null; message = "services.qwen4-rtx-exp.expertProfile must be set (serve refuses qwen4exp-40x256 without one)."; }
      { assertion = !(lib.hasPrefix "/home/" cfg.modelPath || lib.hasPrefix "/root/" cfg.modelPath); message = "services.qwen4-rtx-exp.modelPath must live outside /home and /root (ProtectHome)."; }
    ];
    # D3: the isolated FOXFIRE artifact hierarchy (staged runtime, packs, profile, repo checkout, run roots). Production's trees are not touched.
    systemd.tmpfiles.rules = map (d: "d /var/lib/foxfire${d} 0750 ${cfg.user} ${cfg.group} -") [ "" "/repo" "/packs" "/engine" "/runs" "/stage" ];
    systemd.services.qwen4-rtx-exp = {
      description = "Qwen4-35B-A3B on RTX 5090 (Basalt) - EXPERIMENTAL";
      wantedBy = [ ];                       # never started at boot
      startLimitIntervalSec = 600;
      startLimitBurst = 2;
      after = [ "network.target" ];
      environment = { HOME = "/var/lib/qwen4-rtx-exp"; XDG_CACHE_HOME = "/var/lib/qwen4-rtx-exp/cache"; ARCANE_GPU_LOCK = cfg.gpuLockFile; } // cfg.extraEnv;
      serviceConfig = {
        User = cfg.user;
        Group = cfg.group;
        ExecStart = "${launcher} ${cfg.package}/bin/qwen4-api ${lib.escapeShellArgs args}";
        ExecStartPost = "${pkgs.curl}/bin/curl --silent --fail --output /dev/null --retry 1000 --retry-delay 2 --retry-connrefused --retry-max-time ${toString cfg.readyTimeoutSec} ${healthUrl}";
        TimeoutStartSec = cfg.readyTimeoutSec;
        TimeoutStopSec = 60;
        KillSignal = "SIGTERM";
        Restart = "no";
        SyslogIdentifier = "qwen4-rtx-exp";
        StateDirectory = "qwen4-rtx-exp";
        StateDirectoryMode = "0750";
        ReadWritePaths = [ (builtins.dirOf cfg.gpuLockFile) ];
        UMask = "0027";
        LimitCORE = 0;
        PrivateTmp = true;
        IPAddressAllow = "localhost";
        IPAddressDeny = "any";
        NoNewPrivileges = true;
        ProtectHome = true;
        ProtectSystem = "strict";
      };
    };
  };
}
