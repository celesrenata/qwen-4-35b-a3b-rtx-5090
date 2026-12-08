#!/usr/bin/env python3
"""Retrieval cells 64K/128K/256K x depth 10/50/90 x 3 needles, two repeats, greedy, via the stdin serve protocol.
  run_retrieval.py --tag TAG --pack PACK --engine DIR --out OUTROOT --data r0mkv-prompts.json [--kv int8|nvfp4] [--repeats 2] [--ctx 64K,128K,256K]
Pass = "<needle>=<value>" in the final answer (text after </think>); 320 new tokens leave room for the low-effort thinking.
Writes OUT/TAG/retrieval.json {cell: {"passes":[bool..], "ctx","depth","gen":[text..]}} (compare_r0mkv.py: ref passes = all repeats, new passes = any repeat)."""
import argparse, json, pathlib, re, subprocess, sys, time
UP = "/nix/store/r0sqhl7xdhhmy74r6wqcd78vqwr7cpay-basalt-qwen4-upstream-ref-0.6.2"; sys.path.insert(0, UP + "/tools")
PROF = UP + "/data/profiles/qwen4exp-40x256.prof"
K = "/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt"
ap = argparse.ArgumentParser()
ap.add_argument("--tag", required=True); ap.add_argument("--pack", required=True); ap.add_argument("--engine", required=True)
ap.add_argument("--out", required=True); ap.add_argument("--data", required=True); ap.add_argument("--kv", default="int8")
ap.add_argument("--repeats", type=int, default=2); ap.add_argument("--ctx", default="64K,128K,256K"); ap.add_argument("--max-new", type=int, default=320)
a = ap.parse_args()
from model_file import ModelFile
from tokenizer import Tokenizer
tok = Tokenizer.from_metadata(json.loads(ModelFile(K).read("meta"))["gguf_kv"])
D = json.load(open(a.data)); O = pathlib.Path(a.out) / a.tag; O.mkdir(parents=True, exist_ok=True)
args = [a.engine + "/bin/basalt", "--serve", "--model", a.pack, "--kv", a.kv, "--max-context", "262144", "--max-running", "1", "--gpu", "0",
        "--ple-io", "ram", "--expert-profile", PROF, "--prefill", "16384"]
pr = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=open(O / "engine.err", "a"), text=True, bufsize=1)
for l in pr.stdout:
    if l.startswith("READY"): break
else: sys.exit("no READY")
def req(line):
    pr.stdin.write(line + "\n"); pr.stdin.flush(); toks = []; done = ""
    for l in pr.stdout:
        l = l.rstrip("\n")
        if l.startswith("T "): toks.append(int(l.split()[1]))
        elif l.startswith("DONE") or l.startswith("ERR"): done = l; break
    return toks, done
res = {}
try:
    for rep in range(a.repeats):
        for cell, v in D["retrieval"].items():
            if v["ctx"] not in a.ctx.split(","): continue
            t0 = time.time(); t, d = req(f"GEN {a.max_new} temperature=0 {','.join(map(str, v['ids']))}")
            txt = tok.decode(t); ans = txt.split("</think>", 1)[1] if "</think>" in txt else ""
            ok = bool(re.search(rf"{v['needle']}\s*[=:]\s*{v['value']}\b", ans))   # graded on the final answer after </think>
            r = res.setdefault(cell, {"passes": [], "gen": [], "ctx": v["ctx"], "depth": v["depth"], "seconds": [], "value_anywhere": [], "max_new": a.max_new})
            r["passes"].append(ok); r["value_anywhere"].append(v["value"] in txt); r["gen"].append(txt); r["seconds"].append(round(time.time() - t0, 1))
            json.dump(res, open(O / "retrieval.json", "w"))
finally:
    try: pr.stdin.write("QUIT\n"); pr.stdin.flush(); pr.wait(timeout=120)
    except Exception: pr.kill()
print("ok", a.tag, {c: all(r["passes"]) for c, r in res.items()})
