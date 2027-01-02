import sys,hashlib,json,urllib.request,time,concurrent.futures,threading,statistics,os
cap=int(sys.argv[1]);leg=sys.argv[2]
tasks=json.load(open(sys.argv[3]))
base='http://127.0.0.1:18598/'
clock=time.monotonic
def fetch(path,body=None):
    data=None if body is None else json.dumps(body).encode()
    return urllib.request.urlopen(urllib.request.Request(base+path,data,{'Content-Type':'application/json'}),timeout=55)
native='_native' in leg
reverse='rev' in leg
def profile():
    j=json.load(fetch('metrics'))['engine']
    print('profile',json.dumps({k:j.get(k) for k in ('max_context','batch_slots','kv','kv_resident','spec','expert_slots','arena_mib','vram_free_mib')}),file=sys.stderr)
    assert j['max_context']==32768 and j['spec'] in ((0,1) if native else (8,)) and j['kv']=='nvfp4' and j['batch_slots']==4
def one(t):
    i=t['i']; rank=3-i%4 if reverse else i%4
    req=dict(model='qwen4-35b-a3b',stream=True,stream_options={'include_usage':True},messages=[dict(role='user',content=t['text'])],max_tokens=256,temperature=0,reasoning_effort='none')
    if i>=0:req.update(logprobs=True,top_logprobs=2)
    gate.wait(timeout=10)
    time.sleep(.025*rank)
    start=clock(); out=[]; tokens=[]; finish=None;usage={}
    with fetch('v1/chat/completions',req) as r:
        for raw in r:
            if not raw.startswith(b'data:'):continue
            line=raw[5:].strip()
            if line==b'[DONE]':break
            ev=json.loads(line)
            if ev.get('usage'):usage=ev['usage']
            for ch in ev.get('choices',[]):
                val=ch.get('delta',{}).get('content')
                if val:out.append(val)
                for tok in (ch.get('logprobs') or {}).get('content') or []:
                    tokens.append([bytes(tok['bytes']).hex(),tok['logprob'],[[bytes(a['bytes']).hex(),a['logprob']] for a in tok.get('top_logprobs',[])]])
                if ch.get('finish_reason'):finish=ch['finish_reason']
    assert usage and out
    return dict(i=i,leg=leg,rank=rank,start=start,end=clock(),n=usage['completion_tokens'],prompt=usage['prompt_tokens'],sha=hashlib.sha256(''.join(out).encode()).hexdigest(),finish=finish,tokens=tokens)
profile()
gate=threading.Barrier(4)
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
    list(ex.map(one,[dict(i=i-4,text='Explain in detail how to build a radix tree. '+str(i)) for i in range(4)]))
    for k in (0,4,8):
        for res in ex.map(one,tasks[k:k+4]):print(json.dumps(res),flush=True)
profile()
