#!/usr/bin/env bash
# Run a command in private pid, net (loopback only) and mount-proc namespaces as the calling user (no root, no persistent change).
# Gives each test shard its own process table (ps/pgrep see only the shard) and its own loopback (fixed ports 18190.. never collide).
# The first process in the pid namespace is a bash that stays alive as the command's parent and reaps orphans (a pid 1 that does not reap
# leaves zombies, which tests that check "no leftover child" read as survivors).
# usage: ns_run.sh CMD ARGS...   (Linux only; needs unprivileged user namespaces, on by default on the gremlins)
U=$(id -u); G=$(id -g)
exec unshare --user --map-root-user --pid --fork --kill-child --mount-proc --net -- \
  bash -c 'ip link set lo up || exit 125; U=$0; G=$1; shift 2
           trap "" INT   # pid 1 itself ignores SIGINT; the command below keeps the default
           unshare --user --map-user="$U" --map-group="$G" -- "$@"; exit $?' "$U" "$G" "$@"
