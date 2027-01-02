"""Score identical targets after an explicit assistant prefix, with grading positions unchanged."""
from pathlib import Path
from tok import load
import json,sys
tok=load(sys.argv[1])
out=Path(sys.argv[2])
head=[248045,846,198]+tok.encode('Continue the following file exactly in the same style. Output only its continuation.\n')
turn=[248046,198,248045,74455,198,248068,271,248069,271]
prompts={}
for name,ids in json.load(open('prompts.json')).items():
    if not name.startswith('score-'):continue
    end=max(i for i in range(16000,16256) if ids[i]==198)+1
    start=max(i for i in range(500) if ids[i]==248045)+3
    body=ids[start:end]
    assert max(body)<248044
    n=end-len(head)-len(turn)
    if len(body)>n:body=body[-n:]
    prompts[name]=head+[198]*(n-len(body))+body+turn+ids[end:]
    assert len(prompts[name])==16449 and prompts[name][16384:]==ids[16384:]
text=json.dumps(prompts,separators=(',',':'))
Path('continuation/prompts.json').write_text(text)
(out/'continuation.json').write_text(text)
probe=Path('probe.py').read_text().replace("root/'prompts.json'","root/'continuation.json'").replace(",BASALT_QSA_DUMP=str(dump)","")
probe=probe[:probe.index("                blocks=read_ids")]+"                blocks={}\n"+probe[probe.index("                print(json.dumps(dict(case="):]
Path('continuation/probe3.py').write_text(probe)
(out/'probe3.py').write_text(probe)
run=Path('run.sh').read_text().replace('p/lock','p/lock3').replace('probe.py','probe3.py').replace(' nv-bf16 shared-bf16 nv-half shared-half','')
Path('continuation/run3.sh').write_text(run)
(out/'run3.sh').write_text(run)
