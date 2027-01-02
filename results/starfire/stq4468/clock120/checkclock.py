import sys,datetime,json,csv
from pathlib import Path
def samples(root):
    return [(datetime.datetime.strptime(t,'%Y/%m/%d %H:%M:%S.%f').timestamp(),int(sm),int(mem),float(power),float(temp),int(util),any(s.strip()!='Not Active' for s in flags)) for t,sm,mem,power,temp,util,*flags in csv.reader((root/'clocks.csv').open())]
def window(root,name,data):
    r=json.loads((root/name/'results.jsonl').read_text())
    a,b=r['start_ns']/1e9,r['end_ns']/1e9
    assert abs(b-a-r['elapsed'])<.05
    return [x for x in data if a<=x[0]<=b]
from statistics import mean,pstdev
def measure(root,name):
    data=window(root,name,samples(root))
    assert len(data)>90 and len({x[2] for x in data})==1
    sm=[x[1] for x in data]
    return len(data),min(sm),max(sm),mean(sm),pstdev(sm)/mean(sm),sum(x[6] for x in data)
if __name__=='__main__':
    root=Path(sys.argv[1])
    if sys.argv[2]=='best':
        trials=[(measure(root,x.name)[4],x.name) for x in root.glob('trial*-base')]
        print(min(trials)[1])
    else:
        stats=measure(root,sys.argv[2])
        print(sys.argv[2],stats)
        count,lo,hi,avg,cv,flags=stats
        sys.exit(0 if hi-lo<=8 and abs(avg-int(sys.argv[3]))<=10 and not flags else 2)
