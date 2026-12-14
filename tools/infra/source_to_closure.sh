#!/usr/bin/env bash
# Source change -> engine closure ready to ship, timed per phase. Run from the Mac (orchestration only, no build here).
#   source_to_closure.sh FLAKE_TREE ATTR [HOST|auto]
# FLAKE_TREE: a checked-out flake (git worktree). Only the files the flake reads are staged (flake.nix, flake.lock, nix/, patches/, pins/,
# plus tests/engine, tools/wildfire/microbench, tools/deploy/qwen4-window.sh when present): 0.9 MB instead of 57 MB; the drvPath is the same.
# HOST=auto picks the gremlin with the lowest 1-minute load that has at least 40 GB available memory (read-only uptime/free).
# Phases: stage, eval, reuse-or-build, export (delta of the one output path to /dev/null, plus its zstd size), then a 3-day GC root on HOST and on a SECOND gremlin
# (REPLICAS=0 disables the second copy; the default is two nodes holding the bits, because a rebuilt CUDA candidate has different bits and GC cannot be undone).
# Reuse: an output that already exists on HOST, or on any pool gremlin or gremlin-1, is copied (nix copy, keeps the narHash) and NOT rebuilt.
# It never touches esnixi. Shipping to esnixi stays the owner's step: `nix-store --export OUT | ssh root@esnixi nix-store --import`.
set -euo pipefail
tree="$1"; attr="$2"; host="${3:-auto}"
here="$(cd "$(dirname "$0")" && pwd)"
now() { python3 -c 'import time;print(time.time())'; }
dt() { python3 -c "print(round($2-$1,2))"; }
if [ "$host" = auto ]; then
  best=""; bl=999
  for h in ${FOXFIRE_HOSTS:-gremlin-2 gremlin-3 gremlin-4}; do  # gremlin-1 holds the primary candidate store: opt in via FOXFIRE_HOSTS
    r=$(ssh -n -o ConnectTimeout=5 "$h" 'echo $(cut -d" " -f1 /proc/loadavg) $(awk "/MemAvailable/{print int(\$2/1048576)}" /proc/meminfo)' 2>/dev/null) || continue
    l=${r% *}; m=${r#* }
    if [ "$m" -ge 40 ] && python3 -c "import sys;sys.exit(0 if $l<$bl else 1)"; then best=$h; bl=$l; fi
  done
  host="$best"; echo "picked $host (load $bl)"
fi
name="loop-$(date +%H%M%S)"
t0=$(now)
stage=$(mktemp -d); trap 'rm -rf "$stage"' EXIT
(cd "$tree" && git archive HEAD flake.nix flake.lock nix patches pins $(for p in tests/engine tools/wildfire/microbench tools/deploy/qwen4-window.sh tools/gpuq tools/infra tools/aftershock/switch_at_boundary.sh tools/phoenix/telemetry.sh tools/phoenix/find_import.sh tools/phoenix/import_engine.sh tools/phoenix/fetch_runs.sh tools/phoenix/conc_probe.py tools/phoenix/qsa_ab_client.py tools/phoenix/omniroute_validate.py tools/release/rel_bench.py tools/release/omniroute_release_validate.py tools/release/omniroute_image_check.py tools/release/omniroute_qwen4_only.py; do [ -e "$p" ] && echo "$p"; done) | tar -x -C "$stage")
ssh -n "$host" "mkdir -p ff-meas ff-loop"; scp -q "$here/gcroots.sh" "$here/quarantine.tsv" "$host:ff-meas/"
rsync -a "$stage/" "$host:ff-loop/$name/"
t1=$(now)
drv=$(ssh -n "$host" "cd ff-loop/$name && nix eval --raw path:\$(pwd)#$attr.drvPath")
t2=$(now)
out=$(ssh -n "$host" "nix-store -q --outputs $drv")
ssh -n "$host" "nix copy --from ssh-ng://gremlin-1 --derivation $drv 2>/dev/null || true"
reused=0
if ssh -n "$host" "test -e $out"; then reused=1; reuse_from=$host
else
  for src in gremlin-1 ${FOXFIRE_HOSTS:-gremlin-2 gremlin-3 gremlin-4}; do
    [ "$src" = "$host" ] && continue
    if ssh -n "$src" "test -e $out" 2>/dev/null && ssh -n "$host" "NIX_SSHOPTS='-o StrictHostKeyChecking=accept-new' nix copy --from ssh-ng://$src $out" 2>/dev/null; then reused=1; reuse_from=$src; break; fi
  done
fi
[ "$reused" = 1 ] && echo "reused existing output from $reuse_from (no rebuild): $out" >&2
# the build runs detached on the gremlin and is polled, so a dropped ssh session (the Mac reaches the gremlins over WireGuard) does not kill it
# no --builders override: an unprivileged user cannot set it, and nix may offload to a builder in /etc/nix/machines (the build log says where it ran)
if [ "$reused" = 0 ]; then
ssh -n "$host" "mkdir -p ~/ff-meas/build"
ssh -n "$host" "nohup ~/ff-pyenv/bin/python ~/ff-stage/tools/infra/measure.py ~/ff-meas/build/$name.json -- nix build -L --no-link $drv^out > ~/ff-meas/build/$name.log 2>&1 < /dev/null &"
until ssh -n -o ConnectTimeout=10 "$host" "test -e ~/ff-meas/build/$name.json" 2>/dev/null; do sleep 10; done
ssh -n "$host" "grep -q '\"rc\": 0' ~/ff-meas/build/$name.json" || { echo "build failed, see $host:ff-meas/build/$name.log"; exit 1; }
fi
t3=$(now)
nar=$(ssh -n "$host" "nix-store --export $out | wc -c")
zst=$(ssh -n "$host" "nix-store --export $out | zstd -3 -c | wc -c")
t4=$(now)
ssh -n "$host" "bash ~/ff-meas/gcroots.sh add $name $out --days 3 --note 'source_to_closure.sh'" >/dev/null
replica=""
if [ "${REPLICAS:-1}" != 0 ]; then   # second node: another pool gremlin (never esnixi); replicate_roots.sh refuses a path whose narHash differs
  for r in ${FOXFIRE_HOSTS:-gremlin-2 gremlin-3 gremlin-4}; do [ "$r" = "$host" ] && continue
    if ssh -n -o ConnectTimeout=5 "$r" true 2>/dev/null; then ssh -n "$r" "mkdir -p ff-meas"; bash "$here/replicate_roots.sh" "$r" "$host" 3 "$name=$out" >&2 && replica=$r && break; fi
  done
fi
echo "{\"host\":\"$host\",\"attr\":\"$attr\",\"drv\":\"$drv\",\"out\":\"$out\",\"stage_s\":$(dt $t0 $t1),\"eval_s\":$(dt $t1 $t2),\"build_s\":$(dt $t2 $t3),\"export_s\":$(dt $t3 $t4),\"export_bytes\":$nar,\"export_zstd3_bytes\":$zst,\"total_s\":$(dt $t0 $t4),\"reused\":$reused,\"replica\":\"$replica\"}"
