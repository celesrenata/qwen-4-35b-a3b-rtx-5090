import hashlib,json,sys,urllib.request,time
port=int(sys.argv[1])
assert port in (18083,18598)
def get(path,body=None):
    req=urllib.request.Request("http://127.0.0.1:%d/"%port+path,data=json.dumps(body).encode() if body else None,headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=35) as r: return json.load(r)
def sha(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True).encode()).hexdigest()
def profile():
    h=get("health")
    assert h["loaded"] and h["status"]=="ok" and h["max_context"]==262144
    e=get("metrics")["engine"]
    for k,v in dict(max_context=262144,batch_slots=16,spec=8,kv="nvfp4",kv_resident=40960).items():
        if e.get(k)!=v:raise RuntimeError((k,e.get(k),v))
    return {k:e[k] for k in ("max_context","batch_slots","spec","kv","kv_resident","arena_mib","vram_free_mib")}
prompts=["Output only the decimal result of 347 times 19.", "Write a Python function lower_bound(a,x) using binary search. Code only.", "Return JSON with the first eight prime numbers in an array named primes.","The secret code for the blue door is 483927.\n"+"The lighthouse is west of the old harbor.\n"*940+"Give only the six digit code for the blue door."]
print(json.dumps(profile()),flush=True)
for i,p in enumerate(prompts):
    body=dict(model="qwen4-35b-a3b",messages=[dict(role="user",content=p)],temperature=0,reasoning_effort="none",stream=False,max_tokens=96,logprobs=True,top_logprobs=0)
    t=time.monotonic()
    j=get("v1/chat/completions",body)
    c=j["choices"][0]
    parts=c["logprobs"]
    toks=[[k,x["bytes"]] for k in sorted(parts) for x in (parts[k] or [])]
    assert toks and all(isinstance(x[1],list) for x in toks)
    reply=c["message"].get("content","")
    r=dict(i=i,prompt=sha(body),tokens=sha(toks),count=len(toks),message=sha(c["message"]),finish=c["finish_reason"],usage=j["usage"]["completion_tokens"],prompt_n=j["usage"]["prompt_tokens"])
    if i in (0,3):r["answer"]=reply.strip() in ("6593","483927") and reply.strip()==("6593" if i==0 else "483927")
    if len(sys.argv)>2:
        ref=json.loads(open(sys.argv[2]).readlines()[i+1])
        diff=[k for k in r if r[k]!=ref[k]]
        if diff:
            print(json.dumps(dict(mismatch=diff,**r)),flush=True)
            sys.exit(3)
    print(json.dumps(dict(elapsed=round(time.monotonic()-t,4),**r)),flush=True)
print(json.dumps(profile()))
