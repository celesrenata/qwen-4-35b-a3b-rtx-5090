#!/run/current-system/sw/bin/bash
set -eu
export PATH=/run/current-system/sw/bin
d=/run/sf3940b
mkdir "$d"
for x in window restore; do sed 's/sf33/sf3940b/g' /run/sf33/$x > "$d/$x"; chmod 700 "$d/$x"; done
cat > "$d/bench" <<'END'
#!/run/current-system/sw/bin/bash
set -eu
export PATH=/run/current-system/sw/bin
trap 'touch /run/sf3940b/finish' EXIT
for t in $(seq 1 60); do test ! -e /run/sf3940b/ready || break; sleep 1; done
test -e /run/sf3940b/ready
exec 8</var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt
cd /home/celes/sources/celesrenata/qwen-4-35b-a3b-rtx-5090/results/starfire/S0.39-40
setpriv --reuid=celes --regid=users --init-groups bash -c 'export HOME=/home/celes USER=celes LOGNAME=celes LANE=0; source env.sh; exec /etc/profiles/per-user/celes/bin/python3 -Bu run.py > campaign.log 2>&1'
END
chmod 700 "$d/bench"
curl -fs localhost:18083/metrics | setpriv --reuid=celes --regid=users --init-groups /etc/profiles/per-user/celes/bin/python3 -c 'import sys,json;l=json.load(sys.stdin)["live"];assert l["state"]=="idle" and not l["queued"] and not l["slots"]["active"]'
systemd-run --unit=sf3940b-window -p RuntimeMaxSec=3000 -p ExecStopPost=/run/sf3940b/restore -p TimeoutStopSec=160 /run/sf3940b/window
systemd-run --unit=sf3940b-bench -p RuntimeMaxSec=2880 /run/sf3940b/bench
