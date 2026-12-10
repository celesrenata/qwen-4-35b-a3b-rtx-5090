. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# AS-04 tiered KV: PCIe bandwidth / latency / scattered zero-copy gather on esnixi (pcie_bench.cu, built with nvcc 13.5 on esnixi, rpath /run/opengl-driver/lib). Attempt 1 (20261209-215322) never ran: libcuda not found, and its grader crashed to an empty verdict that the runner counted as succeeded.
# Verdict: pass when the bench printed valid JSON with H2D >= 1 GB/s at 256 MiB (a working measurement), the numbers are the result.
B=/var/lib/foxfire/aftershock/pcie; mkdir -p $B
[ "$(sha256sum /var/lib/foxfire/aftershock/pcie_bench | cut -d" " -f1)" = 29f6cff671135c8388cae6e10b5ba9212b60aa56179a7d9ddde73733b8e7321d ] || { echo hash >&2; exit 2; }
nvidia-smi -q | grep -A3 "PCIe Generation\|Link Width" > $B/link.txt
/var/lib/foxfire/aftershock/pcie_bench > $B/pcie.json
$SERVE_PY/bin/python3 -c "
import json; d=json.load(open('$B/pcie.json'))
h=[c for c in d['copy'] if c['dir']=='h2d' and c['bytes']==256<<20][0]
print('pass' if h['GBps']>=1 else 'fail')" > $GPUQ_JOB_DIR/verdict || echo fail > $GPUQ_JOB_DIR/verdict
exit 0
