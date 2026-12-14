#!/usr/bin/env bash
# Root a Gremlin-built engine there, copy its closure to esnixi, root it there and print bin/basalt's sha256.
# Usage: import_engine.sh GREMLIN_HOST STORE_PATH GCROOT_NAME
set -euo pipefail
H=$1 OUT=$2 NAME=$3
ssh "$H" "FOXFIRE_MAX_GB=300 bash ~/ff-meas/gcroots.sh add $NAME $OUT --days 21" | tail -1
T=/tmp/imp-$NAME.nar
ssh "$H" "nix-store --export \$(nix-store -qR $OUT) > $T"
scp -q "$H:$T" "$T"; ssh "$H" rm -f "$T"
scp -q "$T" root@192.168.133.3:"$T"; rm -f "$T"
ssh root@192.168.133.3 "nix-store --import < $T > /dev/null && rm -f $T && nix-store --add-root /var/lib/foxfire/gcroots/keep-$(basename "$OUT") --indirect -r $OUT > /dev/null && sha256sum $OUT/bin/basalt"
