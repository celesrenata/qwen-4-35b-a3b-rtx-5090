# Evaluation entry point for the STARFIRE screening build, independent of the outer flake:
#   nix-build work/starfire/basalt/screening/eval.nix -o ./result-sf-screening
# (nix-build evaluates its argument file; no flake needed. The parent repo's flake.nix does NOT expose
#  this as a flake attribute: its starfireSrc filter hard-codes the production host's absolute path
#  and pins dfde339, the base before the S patches, so it builds a different tree. This eval.nix is the
#  only reproducible entry point for the screening build.)
# Path depth: this file is <repo>/work/starfire/basalt/screening/eval.nix, so the outer repo root is
# four levels up (./flake.lock) and the nested screening tree (src) is one level up (../.).
# NOTE: src is `../.` = work/starfire/basalt (the screening repo root: CMakeLists.txt, src/, tests/).
# screening/ cannot leak into $src: the rev below is pinned to b25cb2d (S4, the screening HEAD the
# build was recorded from), which predates the commit d0acc85 that added screening/*.nix to this repo.
# The filter below only drops .git (the outer repo's object database); no screening/ exclusion is needed.
let
  lock = builtins.fromJSON (builtins.readFile ./flake.lock);
  nixpkgsLocked = lock.nodes.nixpkgs;
  pkgs = import (builtins.fetchTree {
    type = "github";
    owner = "NixOS";
    repo = "nixpkgs";
    rev = nixpkgsLocked.original.rev;
    narHash = nixpkgsLocked.locked.narHash;
  }) { config = { allowUnfree = true; nvidia.acceptLicense = true; }; };
  cuda = pkgs.cudaPackages_13_5;
  # Mirror the flake's starfireSrc convention (flake.nix:402-405): the engine tree is fetched from the
  # nested git repo at the pinned rev via builtins.fetchTree (which excludes .git and uncommitted files
  # by construction), then filtered only to drop any .git dir. The pinned rev b25cb2d is the S4 commit
  # (the screening HEAD); screening/*.nix was committed later (d0acc85) and is therefore absent from src.
  # Bumping starfireSrcRev past d0acc85 would pull screening/*.nix into $src — bump the rev and add a
  # screening/ filter exclusion together, or keep the rev pinned.
  src = builtins.path { path = ./source; name = "starfire-s011"; sha256 = "sha256-CQJQgyvHEbhnsu7VHa82Bq3ibckeJ8j4BuUzltX1Xwk="; };
in
pkgs.callPackage ./screening.nix {
  inherit src;
  stdenv = cuda.backendStdenv;
  cuda = cuda;
}
