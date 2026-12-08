#!/usr/bin/env bash
# Bounded, named GC roots for experimental engine candidates. Run it ON the node that holds the store paths.
# Roots live in ~/gcroots-foxfire-infra (indirect roots made with `nix-store --add-root --indirect`), one symlink per root,
# named <name>@<expiry YYYY-MM-DD>. A manifest (roots.tsv) records name, store path, deriver, created, expiry, note.
# This script never runs a garbage collection, never touches any other gcroots-* directory, and `expire` only prints
# unless --apply is given (and then only removes the symlink, never a store path).
#   gcroots.sh add NAME STOREPATH [--days N] [--note TEXT]   default 21 days, refuses beyond MAX_ROOTS or MAX_GB
#   gcroots.sh add-inputs NAME DRV [--days N]               one root for all valid build-input outputs of a derivation (toolchain)
#   gcroots.sh list                                          roots, expiry, closure size
#   gcroots.sh expire [--apply]                              expired roots (default: print only)
#   gcroots.sh remove NAME                                   remove one root symlink (the path becomes collectable by the NEXT gc)
#   gcroots.sh dead                                          read-only: how many store paths a gc would delete right now
set -euo pipefail
DIR="${FOXFIRE_GCROOT_DIR:-$HOME/gcroots-foxfire-infra}"
MAX_ROOTS="${FOXFIRE_MAX_ROOTS:-40}"
MAX_GB="${FOXFIRE_MAX_GB:-60}"
DEF_DAYS="${FOXFIRE_ROOT_DAYS:-21}"
MAN="$DIR/roots.tsv"
mkdir -p "$DIR"; touch "$MAN"
QUAR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/quarantine.tsv"
# refuse to root a path whose local narHash is a quarantined (divergent) one; quarantine.tsv travels with this script
quarantined() { [ -f "$QUAR" ] || return 1; local h; h=$(nix-store -q --hash "$1" 2>/dev/null) || return 1; grep -v '^#' "$QUAR" | awk -F'\t' -v p="$1" -v h="$h" '$1==p && $2==h {f=1} END{exit !f}'; }
today() { date +%F; }
plus_days() { date -d "+$1 days" +%F; }
cmd="${1:-list}"; shift || true
case "$cmd" in
  add)
    name="$1"; path="$2"; shift 2
    days="$DEF_DAYS"; note=""
    while [ $# -gt 0 ]; do case "$1" in --days) days="$2"; shift 2;; --note) note="$2"; shift 2;; *) echo "bad arg $1" >&2; exit 2;; esac; done
    [[ "$name" =~ ^[A-Za-z0-9._-]+$ ]] || { echo "name must match [A-Za-z0-9._-]+" >&2; exit 2; }
    nix-store --check-validity "$path"   # fails if the path is not valid in this store
    ! quarantined "$path" || { echo "refusing: $path has a quarantined (divergent) narHash on this node, see quarantine.tsv" >&2; exit 4; }
    n=$(find "$DIR" -maxdepth 1 -type l | wc -l)
    [ "$n" -lt "$MAX_ROOTS" ] || { echo "refusing: $n roots already (MAX_ROOTS=$MAX_ROOTS); run expire/remove" >&2; exit 3; }
    used_kb=$(cut -f9 "$MAN" | awk '{s+=$1} END{print s+0}')
    this_kb=$(( $(nix path-info -S "$path" | awk '{print $2}') / 1024 ))
    [ $(( (used_kb + this_kb) / 1048576 )) -le "$MAX_GB" ] || { echo "refusing: closure total would exceed MAX_GB=$MAX_GB (counted per root, shared paths counted twice)" >&2; exit 3; }
    exp=$(plus_days "$days")
    link="$DIR/$name@$exp"
    ls "$DIR"/"$name"@* >/dev/null 2>&1 && { echo "root $name already exists; remove it first" >&2; exit 3; }
    nix-store --add-root "$link" --indirect -r "$path" >/dev/null
    deriver=$(nix path-info --derivation "$path" 2>/dev/null || echo -)
    printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$name" "$path" "$deriver" "$(today)" "$exp" "${note:--}" "$USER" "$(hostname)" "$this_kb" >> "$MAN"
    echo "root $link -> $(readlink "$link") expires $exp"
    ;;
  add-inputs)
    # One root that keeps every VALID output in a derivation's build closure (toolchain, stdenv, sources): a text store path whose
    # references are those outputs. Without it, rooting an engine keeps its runtime closure but lets the nvcc/cublas/gcc build inputs go.
    name="$1"; drv="$2"; shift 2
    days="$DEF_DAYS"; while [ $# -gt 0 ]; do case "$1" in --days) days="$2"; shift 2;; *) echo "bad arg $1" >&2; exit 2;; esac; done
    nix-store -qR --include-outputs "$drv" | grep -v '\.drv$' | grep -vxF "$(nix-store -q --outputs "$drv")" > "$DIR/.inputs-$name.list" || true
    bundle=$(nix build --impure --no-link --print-out-paths --expr "let l = builtins.filter (s: s != \"\") (builtins.split \"\n\" (builtins.readFile $DIR/.inputs-$name.list)); in builtins.toFile \"ff-inputs-$name\" (builtins.concatStringsSep \"\n\" (map (p: \"\${builtins.storePath p}\") (builtins.filter builtins.isString l)))")
    rm -f "$DIR/.inputs-$name.list"
    echo "bundle $bundle references $(nix-store -q --references "$bundle" | wc -l) paths"
    exec bash "$0" add "inputs-$name" "$bundle" --days "$days" --note "build-input closure of $drv"
    ;;
  list)
    printf '%-28s %-10s %8s  %s\n' NAME EXPIRES CLOSURE STOREPATH
    for l in "$DIR"/*@*; do [ -L "$l" ] || continue
      b=$(basename "$l"); name=${b%@*}; exp=${b##*@}; p=$(readlink "$l")
      sz=$(nix path-info -S "$p" 2>/dev/null | awk '{printf "%.0fMiB", $2/1048576}')
      printf '%-28s %-10s %8s  %s\n' "$name" "$exp" "${sz:-GONE}" "$p"
    done ;;
  expire)
    apply=0; [ "${1:-}" = "--apply" ] && apply=1
    for l in "$DIR"/*@*; do [ -L "$l" ] || continue
      exp=${l##*@}
      if [[ "$exp" < "$(today)" ]]; then
        if [ $apply = 1 ]; then rm -f "$l"; echo "removed $l"; else echo "would remove $l"; fi
      fi
    done
    [ $apply = 1 ] && echo "store paths are untouched; they become collectable at the next gc, which this script never runs" || true ;;
  remove)
    for l in "$DIR/$1"@*; do [ -L "$l" ] && rm -f "$l" && echo "removed $l"; done ;;
  dead)
    nix-store --gc --print-dead | wc -l ;;
  *) echo "usage: $0 add|list|expire|remove|dead" >&2; exit 2 ;;
esac
