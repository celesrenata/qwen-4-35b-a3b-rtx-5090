#!/run/current-system/sw/bin/bash
# Installs the FOXFIRE runtime units into /run/systemd/system (the NixOS /etc tree is read-only; foxfire.nix is the permanent form) and starts the watcher.
set -eu
D=/var/lib/foxfire/deploy
mkdir -p /var/lib/foxfire/telemetry /var/lib/foxfire/service-home
[ -e /var/lib/foxfire/primary.env ] || cp $D/primary.env /var/lib/foxfire/primary.env
for u in foxfire-qwen4 foxfire-front foxfire-telemetry foxfire-primary-watch; do install -m 0644 $D/$u.service /run/systemd/system/$u.service; done
chmod +x $D/*.sh
systemctl daemon-reload
systemctl restart foxfire-primary-watch
