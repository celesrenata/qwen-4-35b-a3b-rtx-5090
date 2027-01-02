set -e
"$py" -B make_patch.py
nice -n 12 nix build --offline --impure --expr 'import ./candidate.nix' --out-link ./candidate -L >candidate.log 2>&1
sha256sum candidate/bin/basalt >candidate.sha256
