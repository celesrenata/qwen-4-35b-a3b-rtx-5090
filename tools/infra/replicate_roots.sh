#!/usr/bin/env bash
# Put a second copy of existing candidate outputs on a gremlin and give each a named, expiring GC root there (gcroots.sh).
# A path is rooted only if its narHash equals the source's. A path that is valid locally with different bits (a rebuilt,
# non-bit-identical copy) is refused: rooting it would retain the wrong bits under the original name.
#   replicate_roots.sh DEST_HOST SRC_HOST DAYS NAME=STOREPATH ...
set -euo pipefail
dest="$1"; src="$2"; days="$3"; shift 3
here="$(cd "$(dirname "$0")" && pwd)"
scp -q "$here/gcroots.sh" "$here/quarantine.tsv" "$dest:ff-meas/"
for spec in "$@"; do
  name="${spec%%=*}"; path="${spec#*=}"
  ssh "$dest" bash -s -- "$name" "$path" "$src" "$days" <<'REMOTE'
set -euo pipefail
name="$1"; path="$2"; src="$3"; days="$4"
export NIX_SSHOPTS='-o StrictHostKeyChecking=accept-new'
h() { grep -o '"narHash":"[^"]*"' | head -1; }
t0=$(date +%s%N)
nix copy --from "ssh-ng://$src" "$path" 2>&1 | grep -c '^copying path' | sed 's/^/copied_paths=/' || true
t1=$(date +%s%N)
a=$(ssh -n "$src" "nix path-info --json --json-format 1 $path" | h); b=$(nix path-info --json --json-format 1 "$path" | h)
if [ "$a" != "$b" ]; then echo "REFUSED $name: narHash differs here ($b) from $src ($a)"; exit 0; fi
echo "$name copy_ms=$(( (t1-t0)/1000000 )) narHash equal"
bash ~/ff-meas/gcroots.sh add "$name" "$path" --days "$days" --note "replica of $src; FOXFIRE infra step 3"
REMOTE
done
