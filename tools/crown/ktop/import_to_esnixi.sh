#!/usr/bin/env bash
# Copy one store path's closure from a gremlin to esnixi (only the paths esnixi lacks) and root it in /var/lib/foxfire/gcroots.
#   import_to_esnixi.sh HOST OUT ROOTNAME
set -euo pipefail
host="$1"; out="$2"; name="$3"
E=root@192.168.133.3
ssh -n "$host" "nix-store -qR $out" > /tmp/ktop-closure.$$
missing=$(ssh "$E" 'export PATH=/run/current-system/sw/bin:$PATH; while read p; do nix-store --check-validity "$p" 2>/dev/null || echo "$p"; done' < /tmp/ktop-closure.$$)
rm -f /tmp/ktop-closure.$$
if [ -n "$missing" ]; then
  echo "importing $(echo "$missing" | wc -l) paths"
  ssh -n "$host" "nix-store --export $(echo $missing)" | ssh "$E" "/run/current-system/sw/bin/nix-store --import" >/dev/null
fi
ssh -n "$E" "export PATH=/run/current-system/sw/bin:\$PATH; nix-store --check-validity $out && mkdir -p /var/lib/foxfire/gcroots && nix-store --add-root /var/lib/foxfire/gcroots/$name -r $out >/dev/null && echo rooted $name at $out"
