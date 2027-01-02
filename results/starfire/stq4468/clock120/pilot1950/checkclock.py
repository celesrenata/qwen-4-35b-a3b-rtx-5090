import sys,datetime,json,csv
from pathlib import Path
def samples(root):
    return [(datetime.datetime.strptime(t,'%Y/%m/%d %H:%M:%S.%f').timestamp(),int(sm),int(mem),float(power),float(temp),int(util),any(s.strip()!='Not Active' for s in flags)) for t,sm,mem,power,temp,util,*flags in csv.reader((root/'clocks.csv').open())]
def window(root,name,data):
    r=json.loads((root/name/'results.jsonl').read_text())
    a,b=r['start_ns']/1e9,r['end_ns']/1e9
    assert abs(b-a-r['elapsed'])<.05
    return [x for x in data if a<=x[0]<=b]
if __name__=='__main__':
    root=Path(sys.argv[1])
    data=window(root,sys.argv[2],samples(root))
    print(len(data),sorted(set(x[1:3] for x in data)))
    assert len(data)>90 and sum(abs(x[1]-1950)<=15 for x in data)>.95*len(data)
