#!/usr/bin/env bash
# Run a command in private pid, net (loopback only) and mount-proc namespaces as the calling user (no root, no persistent change).
# Gives each test shard its own process table (ps/pgrep see only the shard) and its own loopback (fixed ports 18190.. never collide).
# usage: ns_run.sh CMD ARGS...   (Linux only; needs unprivileged user namespaces, on by default on the gremlins)
U=$(id -u); G=$(id -g)
exec unshare --user --map-root-user --pid --fork --kill-child --mount-proc --net -- \
  bash -c 'ip link set lo up && exec unshare --user --map-user="$0" --map-group="$1" -- "${@:3}"' "$U" "$G" "$@"
