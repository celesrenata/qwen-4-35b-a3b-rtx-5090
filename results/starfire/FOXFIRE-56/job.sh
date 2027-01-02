set -euo pipefail
cd /home/celes/sources/celesrenata/qwen-4-35b-a3b-rtx-5090/results/starfire/FOXFIRE-56
test ! -e STOP
test ! -e campaign.log
! systemctl is-active --quiet foxfire-qwen4 || exit 1
exec 8</var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt
export B=/nix/store/rz4xlqhchivq1b85z0kmv9icxlb9l794-basalt-qwen4-phx-fp8h-0.7.2 py=/nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env/bin/python3; export PYTHONPATH="$B:$B/tools:$PWD/../S0.21";
setpriv --reuid=celes --regid=users --init-groups bash -c 'export HOME=/home/celes USER=celes LOGNAME=celes LANE=0 PATH=/etc/profiles/per-user/celes/bin:/run/current-system/sw/bin; exec bash runtime.sh >campaign.log 2>&1' < <("$py" -B pack.py) &
pid=$!
while kill -0 "$pid" 2>/dev/null;do
 if ! journalctl -b -k --no-pager | awk '/NVRM: Xid/{bad=1} END{exit (bad || NR==0)}' || ! timeout 5 nvidia-smi --query-gpu=temperature.gpu,memory.free --format=csv,noheader,nounits | awk -F, '{print; if ($1>=85 || $2<768) exit 1} END{if(!NR)exit 1}' >> "$GPUQ_JOB_DIR/health";then
   setpriv --reuid=celes --regid=users --init-groups touch STOP
   pkill -TERM -P "$pid" || true
   kill -TERM "$pid" || true
   exit 1
 fi
 sleep 1
done
wait "$pid"
grep -q 'PASS campaign' campaign.log
