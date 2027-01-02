"""Reject timing comparisons if startup expert streaming thresholds differ."""
import re,json,sys,datetime,pathlib,math
def gate(stdout,log,prefix='c4_'):
    starts=re.findall(r'^(\S+) free=\d+ (\S+)',stdout,re.M)
    probes=re.findall(r'^(\d\d-\d\d \d\d:\d\d:\d\d) basalt generate: prompt chunks stream every expert from (\d+) tokens on \(([\d.]+) GB/s link\)',log,re.M)
    rows=[]
    for leg,t in starts:
        if not leg.startswith(prefix):continue
        dt=datetime.datetime.fromisoformat(t).replace(tzinfo=None)
        hits=[(int(n),float(b)) for when,n,b in probes if 0 <= (datetime.datetime.strptime(str(dt.year)+'-'+when,'%Y-%m-%d %H:%M:%S')-dt).total_seconds()<=10]
        if len(hits)!=1:raise ValueError('missing or ambiguous probe '+leg)
        rows.append((leg,*hits[0]))
    if len(rows)<2 or len(set(x[0] for x in rows))!=len(rows):raise ValueError('incomplete or duplicate arms')
    return rows,len(set(r[1] for r in rows))==1
if __name__=='__main__':
    rows,ok=gate(*(pathlib.Path(f).read_text() for f in sys.argv[1:]))
    print(json.dumps(dict(rows=rows,threshold_consistent=ok)))
    sys.exit(0 if ok else 3)
