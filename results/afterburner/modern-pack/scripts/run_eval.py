import sys, json, subprocess, os, pathlib, time
UP="/nix/store/r0sqhl7xdhhmy74r6wqcd78vqwr7cpay-basalt-qwen4-upstream-ref-0.6.2"
FX="/nix/store/srg316fy5xkj8ydvpnqjmya4hhjmi14y-basalt-qwen4-up07-r0d-cuda135-0.7.0"
PROF=UP+"/data/profiles/qwen4exp-40x256.prof"
tag,pack,kv=sys.argv[1],sys.argv[2],sys.argv[3]
D=pathlib.Path("/var/lib/foxfire/afterburner-s3"); O=D/"out"/tag; O.mkdir(parents=True,exist_ok=True)
P=json.load(open(D/"data/prompts.json"))
ppl=O/"ppl.tsv"
args=[FX+"/bin/basalt","--serve","--model",pack,"--kv",kv,"--max-context","32768","--max-running","1","--gpu","0","--ple-io","ram","--expert-profile",PROF,"--prefill","16384","--ppl-out",str(ppl)]
err=open(O/"engine.err","w")
pr=subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=err,text=True,bufsize=1)
for l in pr.stdout:
    if l.startswith("READY"): break
else: sys.exit("no READY")
def req(line):
    pr.stdin.write(line+"\n"); pr.stdin.flush(); toks=[]; done=""
    for l in pr.stdout:
        l=l.rstrip("\n")
        if l.startswith("T "): toks.append(int(l.split()[1]))
        elif l.startswith("DONE") or l.startswith("ERR"): done=l; break
    return toks,done
res={}
for n,ids in P["tf"].items():
    off=ppl.stat().st_size if ppl.exists() else 0
    t,d=req(f"GEN 1 temperature=0 score=1 score_top=256 {','.join(map(str,ids))}")
    time.sleep(1)
    b=ppl.read_bytes()[off:] if ppl.exists() else b""
    (O/f"tf_{n}.tsv").write_bytes(b); res["tf_"+n]=d
for grp,mx in (("retrieval",48),("tools",200),("coding",500)):
    for n,v in P[grp].items():
        t0=time.time(); t,d=req(f"GEN {mx} temperature=0 {','.join(map(str,v['ids']))}")
        res[f"{grp}_{n}"]={"gen":t,"done":d,"s":time.time()-t0}
json.dump(res,open(O/"results.json","w"))
pr.stdin.write("QUIT\n"); pr.stdin.flush()
try: pr.wait(timeout=120)
except Exception: pr.kill()
print("ok",tag)
