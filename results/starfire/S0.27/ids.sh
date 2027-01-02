export B=/nix/store/rz4xlqhchivq1b85z0kmv9icxlb9l794-basalt-qwen4-phx-fp8h-0.7.2 py=/nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env/bin/python3; export PYTHONPATH="$B:$B/tools:$PWD/../S0.21";  ssh -T root@localhost "cd $B && $py -B -" > base.json <<'PY'
from serve.engine.modelfile import ModelFile
import json
m=ModelFile('/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt')
d=json.loads(m.read('meta'))
import struct
b=m.read('mtp/draft_vocab')
ids=struct.unpack('<%di'%(len(b)//4),b)
n=next((i for i in range(1,len(ids)) if ids[i]<=ids[i-1]),len(ids))
print(json.dumps(ids[:n]))
PY
