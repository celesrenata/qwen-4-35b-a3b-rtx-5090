#!/usr/bin/env python3
"""Fetch safetensors headers (no weight bytes) for a HF repo at a pinned revision via HTTP range requests."""
import json, struct, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor

def rng(url, a, b):
    req = urllib.request.Request(url, headers={"Range": f"bytes={a}-{b}"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()

def header(url):
    n = struct.unpack("<Q", rng(url, 0, 7))[0]
    return json.loads(rng(url, 8, 8 + n - 1))

def main(repo, rev, out):
    idx = json.load(urllib.request.urlopen(f"https://huggingface.co/{repo}/resolve/{rev}/model.safetensors.index.json", timeout=60))
    shards = sorted(set(idx["weight_map"].values()))
    def one(s):
        h = header(f"https://huggingface.co/{repo}/resolve/{rev}/{s}")
        h.pop("__metadata__", None)
        return s, {k: {"dtype": v["dtype"], "shape": v["shape"], "shard": s} for k, v in h.items()}
    res = {}
    with ThreadPoolExecutor(8) as ex:
        for s, d in ex.map(one, shards):
            res.update(d)
    json.dump({"repo": repo, "revision": rev, "tensors": res}, open(out, "w"))
    print(repo, rev, len(res), "tensors", len(shards), "shards")

if __name__ == "__main__":
    main(*sys.argv[1:4])
