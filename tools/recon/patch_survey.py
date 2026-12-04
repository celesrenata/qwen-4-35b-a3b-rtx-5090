#!/usr/bin/env python3
"""For each RATFIRE patch: which areas it touches and whether `git apply --check` passes alone on the Qwen4 Basalt pin. Read-only."""
import glob, os, re, subprocess, sys, json
INK = "/Users/celes/sources/celesrenata/inkling-2-mini-rtx-5090"
PIN = os.path.join(os.path.dirname(__file__), "..", "..", "third_party", "basalt")
def area(p):
    if p.startswith("src/models/inkling2") or p.startswith("include/basalt/models/inkling2") or "inkling2" in p: return "inkling2-model"
    if p.startswith("src/models/qwen4exp") or "qwen4exp" in p: return "qwen4exp-model"
    if p.startswith("serve/"): return "serve"
    if p.startswith("tools/convert") : return "convert"
    if p.startswith("tests/"): return "tests"
    if p.startswith(("src/kernels", "include/basalt/kernels", "src/core", "include/basalt/core")): return "shared-kernels-core"
    return "other:" + p.split("/")[0]
rows = []
for d in ("patches", "patches-expert", "patches-fuse", "patches-iq", "patches-prefill", "patches-ratfire-iq", "patches-ultra"):
    for f in sorted(glob.glob(f"{INK}/{d}/*.patch")):
        txt = open(f, errors="replace").read()
        files = sorted(set(re.findall(r"^diff --git a/(\S+)", txt, re.M)))
        areas = sorted({area(p) for p in files})
        r = subprocess.run(["git", "-C", PIN, "apply", "--check", f], capture_output=True, text=True)
        rows.append({"dir": d, "patch": os.path.basename(f), "files": len(files), "areas": areas, "applies_alone_on_pin": r.returncode == 0})
json.dump(rows, open(os.path.join(os.path.dirname(__file__), "..", "..", "recon", "patch_survey.json"), "w"), indent=1)
import collections
c = collections.Counter(); 
for r in rows: c[(tuple(r["areas"]), r["applies_alone_on_pin"])] += 1
print(len(rows), "patches;", sum(r["applies_alone_on_pin"] for r in rows), "apply alone on the pin")
for (a, ok), n in sorted(c.items(), key=lambda x: -x[1]): print(f"{n:3d} applies={ok!s:5} {', '.join(a)}")
