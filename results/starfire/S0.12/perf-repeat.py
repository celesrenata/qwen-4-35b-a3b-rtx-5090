import sys,hashlib,json,urllib.request,time,concurrent.futures,threading,statistics,os
cap=int(sys.argv[1]);leg=sys.argv[2]
tasks=json.load(open(sys.argv[3]))
base='http://127.0.0.1:18598/'
clock=time.monotonic
def fetch(path,body=None):
    data=None if body is None else json.dumps(body).encode()
    return urllib.request.urlopen(urllib.request.Request(base+path,data,{'Content-Type':'application/json'}),timeout=55)
def profile():
    j=json.load(fetch('metrics'))['engine']
    print('profile',json.dumps({k:j.get(k) for k in ('max_context','batch_slots','kv','kv_resident','spec','expert_slots','arena_mib','vram_free_mib')}),file=sys.stderr)
    assert j['max_context']==32768 and j['spec']==8 and j['kv']=='nvfp4'
    assert j['batch_slots'] in ([1,0] if cap==1 else [4])
def one(t):
    req=dict(model='qwen4-35b-a3b',stream=True,stream_options={'include_usage':True},messages=[dict(role='user',content=t['text'])],max_tokens=256,temperature=0,reasoning_effort='none')
    barrier.wait(timeout=5)
    start=clock(); times=[]; toks=[]; finish=None;usage={}
    with fetch('v1/chat/completions',req) as r:
        for raw in r:
            if not raw.startswith(b'data:'):continue
            line=raw[5:].strip()
            if line==b'[DONE]':break
            ev=json.loads(line)
            if ev.get('usage'):usage=ev['usage']
            for ch in ev.get('choices',[]):
                val=ch.get('delta',{}).get('content')
                if val:times.append(clock());toks.append(val)
                if ch.get('finish_reason'):finish=ch['finish_reason']
    count=usage['completion_tokens']; n=usage['prompt_tokens']
    assert finish in ('length','stop') and count>10 and len(times)>2
    assert abs(n-t['size'])<128
    lat=[(b-a)*1000 for a,b in zip(times,times[1:])]
    return dict(leg=leg,c=cap,length=t['length'],i=t['i'],sha=hashlib.sha256(''.join(toks).encode()).hexdigest(),prompt=n,count=count,finish=finish,ttft=times[0]-start,rate=(count-1)/(times[-1]-times[0]),chunks=len(times),lat=lat,start=start,end=clock())
profile()
with concurrent.futures.ThreadPoolExecutor(max_workers=cap) as ex:
    barrier=threading.Barrier(cap)
    list(ex.map(one,[dict(length=0,i=i,text='Explain in detail how to build a radix tree. '+str(i),size=40) for i in range(cap)]))
    for phase in range(2):
        list(ex.map(one,[dict(length=0,i=i,text="Warm "+str(phase)+"-"+str(i)+"\n"+tasks[-1]["text"],size=tasks[-1]["size"]) for i in range(cap)]))
    for off in range(0,len(tasks),cap):
        batch=tasks[off:off+cap]
        for res in ex.map(one,batch):print(json.dumps(res),flush=True)
profile()
