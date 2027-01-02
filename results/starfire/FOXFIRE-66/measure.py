"""Paired HTTP measurements. No generated text or prompts in output."""
import concurrent.futures as cf, json, time, statistics, threading, re, hashlib, math
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from common import port
URL=f'http://127.0.0.1:{port}'
K=json.loads(Path('fixtures.json').read_text())
T=time.monotonic
def fixtures(kind,n,limit):
    keys=list(K) if kind=='mixed' else [kind]
    return [(keys[i%len(keys)],K[keys[i%len(keys)]]) for i in range(n)]
def metrics():
    with urlopen(URL+'/metrics',timeout=8) as f: lines=f.read().decode().splitlines()
    out={}
    for key in ['draft_tokens_total','draft_tokens_accepted_total','generation_tokens_total','prefix_cache_hit_tokens_total','engine_decode_busy_seconds_total','engine_decode_tokens_total','gpu_expert_slots']:
        v=[float(x.split()[-1]) for x in lines if re.match('^basalt_'+key+r'(?:\{| )',x)]
        if v:out[key]=sum(v)
    return out
def request(model,prompt,limit,barrier):
    body=dict(model=model,messages=[dict(role='user',content=prompt)],temperature=0,max_tokens=limit,stream=True,stream_options={'include_usage':True},reasoning_effort='none')
    req=Request(URL+'/v1/chat/completions',data=json.dumps(body).encode(),headers={'Content-Type':'application/json'})
    barrier.wait(30)
    start=T();first=last=finish=None;usage={};h=hashlib.sha256();reason=hashlib.sha256();done=False
    try:
        with urlopen(req,timeout=480) as f:
            for line in f:
                if not line.startswith(b'data:'):continue
                data=line[5:].strip()
                if data==b'[DONE]':done=True;break
                ev=json.loads(data)
                if ev.get('usage'):usage=ev['usage']
                for ch in ev.get('choices',[]):
                    d=ch.get('delta') or {}
                    piece=d.get('content') or d.get('reasoning_content')
                    if piece:
                        last=T()
                        if first is None:first=last
                        h.update((d.get("content") or "").encode())
                        reason.update((d.get("reasoning_content") or "").encode())
                    finish=ch.get('finish_reason') or finish
        n=usage.get('completion_tokens',0)
        if not (done and first and 0 < n <= limit and finish in ['stop','length']):raise ValueError('incomplete')
        return dict(start=start,end=T(),first=first,last=last,n=n,prompt=usage.get('prompt_tokens'),cached=(usage.get('prompt_tokens_details') or {}).get('cached_tokens'),finish=finish,sha=h.hexdigest(),reason_sha=reason.hexdigest())
    except Exception as exc:
        return dict(start=start,end=T(),error=type(exc).__name__,status=getattr(exc,'code',None))
def summarize(rows,before,after):
    if any('error' in r for r in rows):return dict(valid=False,errors=sum('error' in r for r in rows))
    wall=max(r['end'] for r in rows)-min(r['start'] for r in rows)
    overlap=min(r['last'] for r in rows)-max(r['first'] for r in rows)
    tokens=sum(r['n'] for r in rows)
    delta={k:after[k]-v for k,v in before.items() if k in after and k!='gpu_expert_slots'}
    def rate(a,b):
        if delta.get(b,0)>0 and a in delta:return delta[a]/delta[b]
    ttf=sorted(r['first']-r['start'] for r in rows)
    return dict(valid=overlap>0 and all(x>=0 for x in delta.values()),wall_s=wall,overlap_s=overlap,tokens=tokens,
        wall_tps=tokens/wall,window_tps=rate('engine_decode_tokens_total','engine_decode_busy_seconds_total'),
        acceptance=rate('draft_tokens_accepted_total','draft_tokens_total'),ttft_median=statistics.median(ttf),
        ttft_p95=ttf[math.ceil(.95*len(ttf))-1],min_generated=min(x['n'] for x in rows),
        stop_count=sum(r['finish']=='stop' for r in rows),delta=delta,slots=[m.get('gpu_expert_slots') for m in (before,after)])
def cell(model,kind,n,limit):
    jobs=fixtures(kind,n,limit)
    barrier=threading.Barrier(n)
    before=metrics();t0=time.time()
    with cf.ThreadPoolExecutor(n) as ex:
        fs=[ex.submit(request,model,prompt,limit,barrier) for _,prompt in jobs]
        rows=[f.result() for f in fs]
    t1=time.time()
    after=metrics()
    for i,r in enumerate(rows):r['kind']=jobs[i][0]
    return dict(kind=kind,c=n,limit=limit,t0=t0,t1=t1,rows=rows,**summarize(rows,before,after))
