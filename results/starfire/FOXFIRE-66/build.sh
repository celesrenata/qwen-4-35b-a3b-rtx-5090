set -eu
source path.sh
test "$(git -C upstream rev-parse HEAD)" = bfaaa75abfc799cfb14060f20594a42783511bbd
test -z "$(git -C upstream status --porcelain)"
nice -n 12 nix build --offline --impure --expr 'import ./build.nix' --out-link ./stock -L >build.log 2>&1
sha256sum stock/bin/basalt >stock.sha256
