#!/run/current-system/sw/bin/bash
set -eu
export PATH=/run/current-system/sw/bin
d=/run/sf3940c
mkdir "$d"
for x in window restore; do sed 's/sf33/sf3940c/g' /run/sf33/$x > "$d/$x"; chmod 700 "$d/$x"; done
cat > "$d/bench" <<'END'
#!/run/current-system/sw/bin/bash
set -eu
export PATH=/run/current-system/sw/bin
trap 'touch /run/sf3940c/finish' EXIT
for t in $(seq 1 60); do test ! -e /run/sf3940c/ready || break; sleep 1; done
test -e /run/sf3940c/ready
exec 8</var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt
cd /home/celes/sources/celesrenata/qwen-4-35b-a3b-rtx-5090/results/starfire/S0.39-40
setpriv --reuid=celes --regid=users --init-groups bash -c 'export HOME=/home/celes USER=celes LOGNAME=celes LANE=0; source env.sh; exec /etc/profiles/per-user/celes/bin/python3 -Bu run.py > campaign.log 2>&1'
END
chmod 700 "$d/bench"
curl -fs localhost:18083/metrics | setpriv --reuid=celes --regid=users --init-groups /etc/profiles/per-user/celes/bin/python3 -c 'import sys,json;l=json.load(sys.stdin)["live"];assert l["state"]=="idle" and not l["queued"] and not l["slots"]["active"]'
systemd-run --unit=sf3940c-window -p RuntimeMaxSec=3000 -p ExecStopPost=/run/sf3940c/restore -p TimeoutStopSec=160 /run/sf3940c/window
systemd-run --unit=sf3940c-bench -p RuntimeMaxSec=2880 /run/sf3940c/bench
