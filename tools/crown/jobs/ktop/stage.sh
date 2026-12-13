#!/bin/bash
# Copy the KTOP harness (python tools, library, slice, job scripts) to esnixi. Run from the qwen worktree root. Never copies packs or secrets.
set -e
D=/var/lib/foxfire/crown/ktop/jobs; H=root@192.168.133.3
ssh -o ConnectTimeout=30 $H "mkdir -p $D"
scp -q tools/crown/ktop/{aggregate.py,gate.py,ktop_probe.py,ktop_spec_probe.py,slice.json} tools/crown/jobs/ktop/*.sh $H:$D/
ssh -o ConnectTimeout=30 $H "cd $D && sha256sum aggregate.py gate.py ktop_probe.py ktop_spec_probe.py slice.json ktop_lib.sh job_crown_ktop_*.sh | tee staged.sha256 | head -20"
