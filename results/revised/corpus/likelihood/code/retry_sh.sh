#!/usr/bin/env bash
# retry N DELAY cmd... : run cmd until it succeeds, sleeping DELAY seconds (doubling) between attempts.
set -u

retry() {
    local attempts=$1 delay=$2
    shift 2
    local n=1
    until "$@"; do
        local rc=$?
        if (( n >= attempts )); then
            echo "retry: giving up after $n attempts (last exit $rc): $*" >&2
            return "$rc"
        fi
        echo "retry: attempt $n failed (exit $rc), sleeping ${delay}s" >&2
        sleep "$delay"
        delay=$(( delay * 2 ))
        n=$(( n + 1 ))
    done
}

retry 4 2 curl --fail --silent --show-error "https://status.example.org/healthz"
