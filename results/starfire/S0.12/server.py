import pathlib,re,json,statistics
from collections import Counter
def summarize(path):
    items=[]
    for line in path.read_text().splitlines():
        m=re.search(r's(\d+) done\s+pp=(\d+)/(\d+)c [\d.]+s\s+(?:(\d+(?:\.\d+)?)t/s\s+)?tg=(\d+) ([\d.]+)t/s(?: acc=(\d+)% dl=([\d.]+))?',line)
        if m and int(m[2])>3000:
            items.append([float(x or 0) for x in m.groups()])
    reqs=[json.loads(x) for x in path.with_suffix('.jsonl').read_text().splitlines()]
    if not items:return []
    same=Counter((r['prompt'],r['count']) for r in reqs)==Counter((r[1],r[4]) for r in items)
    rows=[]
    for length in [4096,32100]:
        group=[r for r in items if abs(r[1]-length)<250]
        if not group:continue
        rows.append(dict(leg=path.stem,target=length,n=len(group),counts_verified=same,reuse_tokens=sum(r[2] for r in group),**{k:statistics.median(r[i] for r in group) for i,k in [(3,'pp'),(5,'tg'),(6,'acc'),(7,'dl')]}))
    return rows
print(json.dumps(sum([summarize(p) for p in sorted(pathlib.Path('.').glob('c[14]_*.log'))],[]),indent=2))
