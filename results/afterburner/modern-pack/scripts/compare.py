import sys, json, math, re, subprocess, pathlib
sys.path.insert(0,"/nix/store/r0sqhl7xdhhmy74r6wqcd78vqwr7cpay-basalt-qwen4-upstream-ref-0.6.2/tools")
from model_file import ModelFile
from tokenizer import Tokenizer
D=pathlib.Path("/var/lib/foxfire/afterburner-s3"); P=json.load(open(D/"data/prompts.json"))
K="/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt"
tok=Tokenizer.from_metadata(json.loads(ModelFile(K).read("meta"))["gguf_kv"])
ref,new=sys.argv[1],sys.argv[2]
def rows(path):
    r={}
    for l in pathlib.Path(path).read_text().splitlines():
        p=l.split("\t")
        if len(p)<4: continue
        r[int(p[0])]=(int(p[1]),-float(p[2]),{int(a):float(b) for a,b in (f.split(":") for f in p[4:] if ":" in f)})
    return r
rep={"tf":{}}
tot={"n":0,"dn":0,"kld":0,"flip":0,"nllr":0,"nllk":0,"maxd":0}
for n in P["tf"]:
    a=rows(D/"out"/ref/f"tf_{n}.tsv"); b=rows(D/"out"/new/f"tf_{n}.tsv")
    c=sorted(set(a)&set(b)); s=dict(n=len(c),nll_ref=0,nll_new=0,kld=0,flips=0,maxd=0,mass=0)
    for p in c:
        ta,na,al=a[p]; tb,nb,bl=b[p]; s["nll_ref"]+=na; s["nll_new"]+=nb; s["maxd"]=max(s["maxd"],abs(na-nb))
        ks=set(al)&set(bl)
        pa={k:math.exp(al[k]) for k in ks}; pb={k:math.exp(bl[k]) for k in ks}
        za=sum(pa.values()); zb=sum(pb.values()); s["mass"]+=min(za,zb)
        s["kld"]+=sum((pa[k]/za)*math.log((pa[k]/za)/(pb[k]/zb)) for k in ks if pa[k]>0 and pb[k]>0)
        if max(al,key=al.get)!=max(bl,key=bl.get): s["flips"]+=1
    for k in ("nll_ref","nll_new","kld","mass"): s[k]/=max(1,s["n"])
    rep["tf"][n]=s
    for k,v in (("n",s["n"]),): tot["n"]+=v
    tot["nllr"]+=s["nll_ref"]*s["n"]; tot["nllk"]+=s["nll_new"]*s["n"]; tot["kld"]+=s["kld"]*s["n"]; tot["flip"]+=s["flips"]; tot["maxd"]=max(tot["maxd"],s["maxd"])
N=tot["n"]; rep["tf_total"]=dict(n=N,nll_ref=tot["nllr"]/N,nll_new=tot["nllk"]/N,dnll=(tot["nllk"]-tot["nllr"])/N,kld_top256=tot["kld"]/N,top1_disagree=tot["flip"]/N,max_abs_dnll=tot["maxd"])
def load(t): return json.load(open(D/"out"/t/"results.json"))
A,B=load(ref),load(new)
def txt(r): return tok.decode(r["gen"])
ret={}
for n,v in P["retrieval"].items():
    for t,R in (("ref",A),("new",B)):
        s=txt(R["retrieval_"+n]); ok=sum(1 for k,val in v["keys"].items() if re.search(rf"{k}\s*[=:]\s*{val}",s)); ret.setdefault(n,{})[t]=f"{ok}/3"
rep["retrieval"]=ret
tl={}
for n,v in P["tools"].items():
    for t,R in (("ref",A),("new",B)):
        s=txt(R["tools_"+n]); ok="<tool_call>" in s and f"<function={v['fn']}>" in s and v["must"].lower() in s.lower(); tl.setdefault(n,{})[t]=bool(ok)
rep["tools"]=tl
cd={}
for n,v in P["coding"].items():
    for t,R in (("ref",A),("new",B)):
        s=txt(R["coding_"+n]); mm=re.search(r"```python\n(.*?)```",s,re.S); ok=False
        if mm:
            try:
                r=subprocess.run(["python3","-c",mm.group(1)+"\n"+v["test"]],capture_output=True,timeout=20); ok=r.returncode==0
            except Exception: pass
        cd.setdefault(n,{})[t]=ok
rep["coding"]=cd
same=sum(1 for k in A if k!="" and not k.startswith("tf_") and A[k]["gen"]==B[k]["gen"]); rep["identical_greedy_gens"]=f"{same}/{sum(1 for k in A if not k.startswith('tf_'))}"
json.dump(rep,open(D/"out"/f"compare_{ref}_vs_{new}.json","w"),indent=1); print(json.dumps(rep,indent=1))
