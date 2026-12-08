#!/run/current-system/sw/bin/bash
# Run several FEAT-002 payloads back to back inside one GPU session. usage: payload_multi.sh "payload args" "payload args" ...
S=/var/lib/foxfire/r0mkv/scripts
for p in "$@"; do echo "== $p $(date -Is)"; bash $S/$p; echo "== rc=$? $(date -Is)"; done
