# Python 3.13 test environment for the gremlins (nixpkgs from the node's registry; mirrors .venv: pytest, numpy, ml_dtypes, regex, ...)
# plus procps (`ps`, used by tests/wildfire/test_proc_scope.py and friends). Build, rooted in $HOME (rm the links to undo):
#   nix build --impure --out-link ~/ff-pyenv --expr 'import ./tools/infra/pyenv.nix'   (also needs: nix build nixpkgs#procps --out-link ~/ff-procps)
let p = (builtins.getFlake "nixpkgs").legacyPackages.x86_64-linux; in
p.python313.withPackages (ps: with ps; [ numpy pytest pytest-xdist hypothesis ml-dtypes psutil pyyaml safetensors pillow pypdf regex requests jinja2 filelock tqdm huggingface-hub sortedcontainers ])
