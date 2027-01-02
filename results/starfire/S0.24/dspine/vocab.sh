set -euo pipefail
curl -fsSL --max-time 20 --max-filesize 262144 -r 0-262143 "https://huggingface.co/tencent/Qwen4-35B-A3B-DSpine2-b8/resolve/$(cat revision.txt)/model.safetensors" | python3 -c 'import sys,json,struct;b=sys.stdin.buffer.read();n=int.from_bytes(b[:8],"little");h=json.loads(b[8:8+n]);assert h==json.load(open("header.json"));v=struct.unpack_from("<8192q",b,8+n);assert len(set(v))==8192 and min(v)>=0 and max(v)<248320;print(json.dumps(v))' > core.tmp
trap 'rm -f core.tmp base.tmp' EXIT
export B=/nix/store/rz4xlqhchivq1b85z0kmv9icxlb9l794-basalt-qwen4-phx-fp8h-0.7.2 py=/nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env/bin/python3; export PYTHONPATH="$B:$B/tools:$PWD/../S0.21";  ssh -T root@localhost "cd $B && $py -B -" > base.tmp <<'PY'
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
python3 - <<'PY'
import json
a,b=[set(json.load(open(x+'.tmp'))) for x in ('core','base')]
print('core,base,shared,core missing from base',len(a),len(b),len(a&b),len(a-b))
PY
