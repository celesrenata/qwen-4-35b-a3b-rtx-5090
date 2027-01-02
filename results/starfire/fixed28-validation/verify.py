"""Offline replay of logged throughput, exact generation comparisons and scored-row summaries."""
import json,hashlib,lzma,subprocess,sys
from pathlib import Path
assert __debug__
def load(f):return json.loads(Path(f).read_text())
def digest(b):return hashlib.sha256(b).hexdigest()
lock=Path('validate.lock').read_text()
for path in ('../packed-index/bench.json','../longfix16k/prompts.json','../longfix16k/continuation/prompts.json','../longfix16k/confirm/prompts.json','../longfix16k/distributed/prompts.json','bench.py','long.py','probe.py','probe2.py','probe3.py','probe4.py','validate.sh'):
    assert digest(Path(path).read_bytes()) in lock,path
assert digest(lzma.decompress(Path('../continuations1024/prompts.json.xz').read_bytes())) in lock
for f in ['wave.py','wave.sh']:
    assert digest(Path(f).read_bytes()) in Path('wave.lock').read_text()
for name in ['original','continuation']:
    assert load(name+'-hashes.json')['fp32']==load('../trace24/'+name+'-hashes.json')['stock']
for cmd,files in [(['metrics.py','bench','long'],['bench','long']),(['waves.py'],['waves']),(['history.py'],['history'])]:
    old=[load(f+'.json') for f in files]
    subprocess.run([sys.executable,'-B',*cmd],check=True,stdout=subprocess.DEVNULL)
    assert old==[load(f+'.json') for f in files]
for name,cmd in [('telemetry',['telemetry.py','raw/gpu.csv','raw/progress.log']),('accuracy',['accuracy.py'])]:
    assert load(name+'.json')==json.loads(subprocess.check_output([sys.executable,'-B',*cmd]))
for name in ['bench','long']:
    d=load(name+'.json')
    assert all(x['first']==None for x in d['pairs'].values())
    for key,item in d['metrics'].items():
        assert item['mib']['fp32']-item['mib']['fixed']==(4 if key.startswith('20480/') else 40)
assert all(v['first'] is None for v in load('history.json').values())
for path in ['queue.txt','wave-queue.txt']:
    assert 'succeeded attempt' in Path(path).read_text()
h=load('wave-after.json')
assert h['ready']['ready'] and h['smoke'] and h['context']==262144 and h['argv_sha256']==load('../history132/fix/after.json')['argv_sha256']
print('Paired performance, generation comparisons, grading, input hashes and service restoration verified.')
