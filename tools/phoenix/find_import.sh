#!/usr/bin/env bash
# Find the newest Gremlin build of a flake attr's pname (newest by store-path mtime among complete outputs) and import it
# to esnixi with import_engine.sh. Prints "OUT SHA".  Usage: find_import.sh PNAME GCROOT_NAME [EXCLUDE_PATH]
set -euo pipefail
PN=$1 NAME=$2 EX=${3:-none}
best="" bh="" bt=0
for h in gremlin-1 gremlin-2 gremlin-3 gremlin-4; do
  while read -r t p; do
    [ -z "$p" ] && continue; [ "$p" = "$EX" ] && continue
    if [ "$t" -gt "$bt" ]; then bt=$t; best=$p; bh=$h; fi
  done < <(ssh -o ConnectTimeout=5 "$h" "for p in /nix/store/*-basalt-qwen4-$PN-*; do case \$p in *.drv) ;; *) [ -x \$p/bin/basalt ] && echo \$(stat -c %Y \$p) \$p;; esac; done 2>/dev/null")
done
[ -n "$best" ] || { echo "no build of $PN" >&2; exit 1; }
S=$(bash "$(dirname "$0")/import_engine.sh" "$bh" "$best" "$NAME-$(basename "$best" | cut -c1-8)" | tail -1 | cut -d" " -f1)
echo "$best $S"
