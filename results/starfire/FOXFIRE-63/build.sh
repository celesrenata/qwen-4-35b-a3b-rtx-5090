set -eu
source ../FOXFIRE-62/path.sh
nice -n 12 nix build --offline --impure --expr 'import ./build.nix' --out-link ./engine -L > build.log 2>&1
sha256sum engine/bin/basalt > engine.sha256
