#!/usr/bin/env python3
"""B5 read-only scan (18 processes): (1) sha256 of every file of the Inkling harness tree, (2) corpus MANIFEST
verification, (3) every inkling2-quality results.json / plan.json under the sibling repos with its run identity.
Usage: b5_scan.py <out.json>. Writes nothing under the sibling repos."""
import hashlib, json, os, sys
from multiprocessing import Pool
sys.dont_write_bytecode = True
CR = "/Users/celes/sources/celesrenata"
INK = CR + "/inkling-2-mini-rtx-5090"
IQ = INK + "/tools/inkling2-quality"
ROOTS = [INK + "/results", INK + "/.worktrees", INK + "/tools", CR + "/qwen3-27b-5090", CR + "/qwen-4-35b-a3b-rtx-5090/results",
         CR + "/qwen-4-35b-a3b-rtx-5090/.agents"]
SKIP = {"__pycache__", ".git", "node_modules"}

def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return path, h.hexdigest(), os.path.getsize(path)

def identify(path):
    try:
        d = json.load(open(path))
    except Exception as e:
        return {"path": path, "error": repr(e)[:80]}
    run = d.get("run") if isinstance(d.get("run"), dict) else d
    ph = run.get("prompt_hashes") or d.get("prompt_hashes")
    if not isinstance(ph, dict):
        return None
    flat = sorted(v for t in ph.values() if isinstance(t, dict) for v in t.values() if isinstance(v, str) and len(v) == 64)
    return {"path": path, "profile": run.get("profile"), "seed": run.get("seed"), "kv": run.get("kv"),
            "harness_git_rev": run.get("harness_git_rev"), "model": run.get("model"),
            "tokens": (run.get("tokens") or {}).get("reason"), "approx": (run.get("tokens") or {}).get("approx"),
            "split_argv": [a for a in (run.get("argv") or []) if a in ("qualification", "holdout", "regression", "development")],
            "tests": {t: len(v) for t, v in ph.items() if isinstance(v, dict)},
            "n_hashes": len(flat), "hash_set_digest": hashlib.sha256("\n".join(flat).encode()).hexdigest(),
            "sha256": sha(path)[1], "complete": d.get("complete")}

def main():
    out = sys.argv[1]
    tree, results = [], []
    for dp, dn, fn in os.walk(IQ):
        dn[:] = [x for x in dn if x not in SKIP]
        tree += [os.path.join(dp, f) for f in fn]
    cand = []
    for r in ROOTS:
        for dp, dn, fn in os.walk(r):
            dn[:] = [x for x in dn if x not in SKIP]
            cand += [os.path.join(dp, f) for f in fn if f in ("results.json", "plan.json")]
    with Pool(18) as p:
        hashes = p.map(sha, sorted(tree), chunksize=8)
        idents = [x for x in p.map(identify, sorted(set(cand)), chunksize=4) if x]
    files = {os.path.relpath(a, IQ): {"sha256": b, "bytes": c} for a, b, c in hashes}
    mf = json.load(open(IQ + "/corpus/MANIFEST.json"))
    bad = [f["file"] for f in mf["files"]
           if files.get("corpus/" + f["file"], {}).get("sha256") != f["sha256"]]
    corpus_files = [k for k in files if k.startswith("corpus/") and k != "corpus/MANIFEST.json" and not k.startswith("corpus/LICENSES")]
    listed = {"corpus/" + f["file"] for f in mf["files"]}
    doc = {"harness_tree_files": len(files), "harness_tree_bytes": sum(v["bytes"] for v in files.values()),
           "manifest_files": len(mf["files"]), "manifest_mismatch": bad, "unlisted_corpus_files": sorted(set(corpus_files) - listed),
           "manifest_total_bytes": mf["total_bytes"], "files": files, "runs_with_prompt_hashes": idents}
    json.dump(doc, open(out, "w"), indent=1, sort_keys=True)
    print(len(files), "files;", len(mf["files"]), "manifest entries; mismatch", len(bad), "; candidates", len(cand), "; runs", len(idents))

if __name__ == "__main__":
    main()
