import sys,sysconfig,hashlib,json
from pathlib import Path
from tok import load
tok=load(sys.argv[1])
src=Path(sys.argv[2])/'src'
lib=Path(sysconfig.get_path('stdlib'))
prior=json.loads(Path('../packed-index/extended.json').read_text())
prompts=prior[:]
labels=['warmup','warmup32','original128','original258']
manifest={}
targets=[lib/'argparse.py',src/'program/bench_main.cpp',lib/'tarfile.py',src/'program/quality_suite.cpp']
for i,path in enumerate(targets):
    n=[131072,258048][i//2]
    folder=lib if i%2==0 else src
    label=path.name
    code=tok.encode(path.read_text())
    cut=len(code)//2
    assert len(code)-cut>=1024
    head=[248045,846,198]+tok.encode('Continue the last source file in the same style for at least 1024 tokens. Output only the continuation.\n')
    tail=tok.encode('\n# file: '+label+'\n')+code[:cut-96]+[248046,198,248045,74455,198,248068,271,248069,271]+code[cut-96:cut]
    need=n-len(head)-len(tail)
    fill=[]
    files={}
    pool=sorted(lib.glob('*.py')) if folder==lib else sorted(src.rglob('*.cpp'))
    for p in (pool if i<2 else pool[::-1]):
        if p in targets or p.stat().st_size<3000:continue
        files[str(p.relative_to(folder))]=hashlib.sha256(p.read_bytes()).hexdigest()
        fill+=tok.encode('\n# file: '+str(p.relative_to(folder))+'\n'+p.read_text())
        if len(fill)>=need:break
    ids=head+fill[:need]+tail
    assert len(ids)==n and code[cut:cut+128] and tok.decode(code[cut:cut+128]) not in tok.decode(ids)
    prompts.append(ids)
    labels.append(label)
    manifest[label]=dict(files=files,target_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),cut=cut,reference=code[cut:cut+1024])
    print(label,n,len(files),flush=True)
Path('manifest.json').write_text(json.dumps(dict(labels=labels,targets=manifest,hashes=[hashlib.sha256(json.dumps(p).encode()).hexdigest() for p in prompts]),indent=2))
Path(sys.argv[3],'extended.json').write_text(json.dumps(prompts,separators=(',',':')))
