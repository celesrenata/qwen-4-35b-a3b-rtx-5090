set -euo pipefail
B=/tmp/sf46-build
test ! -e campaign.log
test ! -e job.id
test ! -e STOP
grep -q 'all passed' "$B/cpu.log"
grep -q 'Linking .*engine/bin/basalt' "$B/build.log"
(cd "$B"; sha256sum -c ready.sha256)
cp "$B"/{cpu.log,build.log,ready.sha256} .
cmp "$B/engine/src/models/qwen4exp/serve/qfn_slots.cpp" /tmp/sf39-celes/qfn_slots.cpp.orig
(cd ../S0.41; sha256sum -c checksums.sha256)
test "$(readlink /tmp/sf39-celes/target.basalt)" = /proc/self/fd/8
systemctl is-active --quiet foxfire-gpuq
systemctl is-active --quiet foxfire-qwen4
journalctl -b -k --no-pager | awk '/NVRM: Xid/{bad=1} END{exit (bad || NR==0)}' 
curl -fsS localhost:18083/metrics | python3 -c 'import sys,json;l=json.load(sys.stdin)["live"];assert l["state"]=="idle" and not l["queued"] and not l["slots"]["active"]'
sha256sum job.sh run.py bench.py guard35.env ladder.gz env.sh concurrent.patch > inputs.sha256
ssh -T -oBatchMode=yes root@localhost "test ! -e /var/lib/foxfire/primary.disabled && gpuq submit sf46-concurrent $PWD/job.sh --cap 1150" | tee job.id
