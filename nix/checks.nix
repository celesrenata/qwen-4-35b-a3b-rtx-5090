# Evaluates a NixOS configuration with the experimental module and asserts its remaining properties (loopback, port, no restart loop, and the absence of the removed production-protection hooks). Pure evaluation, no build.
{ self, nixpkgs, pkgs, system, foxfirePython }:
let
  sys = nixpkgs.lib.nixosSystem {
    inherit system;
    modules = [
      self.nixosModules.default
      ({ ... }: {
        nixpkgs.config = { allowUnfree = true; };
        boot.loader.grub.enable = false;
        fileSystems."/" = { device = "none"; fsType = "tmpfs"; };
        system.stateVersion = "26.11";
        users.users.vllm = { isSystemUser = true; group = "vllm"; };
        users.groups.vllm = { };
        services.qwen4-rtx-exp = { enable = true; modelPath = "/var/lib/vllm/models/q4.basalt"; expertProfile = "/var/lib/vllm/models/q4.prof"; };
      })
    ];
  };
  u = sys.config.systemd.services.qwen4-rtx-exp;
  sc = u.serviceConfig;
  checks = [
    { ok = u.wantedBy == [ ]; msg = "unit must not be wantedBy anything"; }
    { ok = !(u ? conflicts) || u.conflicts == [ ]; msg = "unit must not declare Conflicts"; }
    { ok = !(u ? partOf) || u.partOf == [ ]; msg = "unit must not be PartOf the production unit"; }
    { ok = sc.Restart == "no"; msg = "experiment must not restart on failure"; }
    { ok = !(sc ? ExecStartPre) && !(sc ? ExecStopPost) && !(sc ? RuntimeMaxSec); msg = "policy 2026-12-09: no production guard, no restore hook, no runtime cap"; }
    { ok = builtins.match ".*--port 18082.*" sc.ExecStart != null; msg = "must listen on 18082"; }
    { ok = builtins.match ".*18081.*" sc.ExecStart == null; msg = "must never mention the production port"; }
    { ok = builtins.match ".*--host 127.0.0.1.*" sc.ExecStart != null; msg = "must bind loopback"; }
  ];
  failed = builtins.filter (c: !c.ok) checks;
in
{
  module-eval = pkgs.runCommand "qwen4-module-eval" { } (
  if failed == [ ] then "echo ok > $out"
  else throw ("module safety checks failed: " + builtins.concatStringsSep "; " (map (c: c.msg) failed))
);

  # FOXFIRE CPU-only tools: pytest + Hypothesis over tests/, with tools/recon reused (no network, no GPU).
  foxfire-tests = pkgs.runCommand "foxfire-tests" { nativeBuildInputs = [ foxfirePython ]; } ''
    cp -r ${self} src && chmod -R u+w src && cd src
    export HOME=$TMPDIR HYPOTHESIS_STORAGE_DIRECTORY=$TMPDIR/hyp
    # These modules read gitignored local caches (recon/raw/*, fetched checkpoint headers and sources) that a committed tree
    # does not contain. They are run on the development machine, not here; this check does not claim to cover them.
    python -m pytest tests -p no:cacheprovider -q \
      --ignore=tests/quantize/test_policies.py \
      --ignore=tests/quantize/test_quantizer_compat.py \
      --ignore=tests/test_regen_docs.py \
      --deselect tests/quantize/test_f6_contract.py::test_native_and_ratfire_readers_are_the_same_source_file \
      --deselect tests/quantize/test_modelopt_adapter.py::test_r0_plan_changes_nothing \
      --deselect tests/quantize/test_modelopt_adapter.py::test_r4_plan_quantizes_only_non_expert_bf16_weights_and_leaves_every_routed_expert
    echo ok > $out
  '';

  # tools/recon scripts must at least byte-compile; keeps the reused helpers healthy.
  recon-syntax = pkgs.runCommand "recon-syntax" { nativeBuildInputs = [ foxfirePython ]; } ''
    PYTHONPYCACHEPREFIX=$TMPDIR/pyc python -m py_compile ${self}/tools/recon/*.py
    echo ok > $out
  '';
}
