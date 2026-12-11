#!/usr/bin/env python3
"""LV-03: resolve dymoo drafter repos via the HF API, download DFly2 files, hash them, dump safetensors headers."""
import argparse, hashlib, json, os, struct, sys, urllib.request

HF = "https://huggingface.co"
REPOS = ["dymoo/Qwen4-35B-A3B-DFlash2", "dymoo/Qwen4-35B-A3B-DFly2"]
COLLECTION = "dymoo/qwen4-35b-a3b-open-speculative-and-quantization-suite"
FETCH = {"dymoo/Qwen4-35B-A3B-DFly2": ["model.safetensors", "config.json", "reference_model.py", "eval_report.json",
                                       "eval_dfly2_v2_live.json", "golden_parity.json", "README.md", "LICENSE"],
         "dymoo/Qwen4-35B-A3B-DFlash2": ["README.md", "LICENSE"]}

def get(url, rng=None):
    req = urllib.request.Request(url, headers={"Range": rng} if rng else {})
    return urllib.request.urlopen(req, timeout=120)

def api(path):
    with get(f"{HF}/api/{path}") as r:
        return json.load(r)

def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()

def st_header(p):
    with open(p, "rb") as f:
        n = struct.unpack("<Q", f.read(8))[0]
        h = json.loads(f.read(n))
    h.pop("__metadata__", None)
    return {k: {"dtype": v["dtype"], "shape": v["shape"]} for k, v in h.items()}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", required=True)
    ap.add_argument("--dest", default=os.path.expanduser("~/work/lv03-dymoo-drafters"))
    a = ap.parse_args()
    out = {"collection": {}, "repos": {}}
    col = api(f"collections/{COLLECTION}")
    out["collection"] = {"lastUpdated": col["lastUpdated"], "items": [i["id"] for i in col["items"]]}
    for repo in REPOS:
        m = api(f"models/{repo}")
        r = {"sha": m["sha"], "lastModified": m["lastModified"], "license": (m.get("cardData") or {}).get("license"),
             "files": [s["rfilename"] for s in m["siblings"]], "has_weights": any(s["rfilename"].endswith((".safetensors", ".gguf", ".bin")) for s in m["siblings"]),
             "downloaded": {}}
        d = os.path.join(a.dest, repo.split("/")[1]); os.makedirs(d, exist_ok=True)
        for fn in FETCH[repo]:
            if fn not in r["files"]:
                continue
            p = os.path.join(d, fn)
            if not os.path.exists(p):
                with get(f"{HF}/{repo}/resolve/{m['sha']}/{fn}") as rs, open(p + ".part", "wb") as f:
                    while (b := rs.read(1 << 20)):
                        f.write(b)
                os.rename(p + ".part", p)
            r["downloaded"][fn] = {"bytes": os.path.getsize(p), "sha256": sha256_file(p)}
            if fn.endswith(".safetensors"):
                r["tensors"] = st_header(p)
        with open(os.path.join(d, "SHA256SUMS"), "w") as f:
            for fn, v in r["downloaded"].items():
                f.write(f"{v['sha256']}  {fn}\n")
        out["repos"][repo] = r
    # other collection members: flag any that look like a drafter and have weights
    out["other_members"] = {}
    for it in out["collection"]["items"]:
        if it in REPOS:
            continue
        m = api(f"models/{it}")
        out["other_members"][it] = {"sha": m["sha"], "tags": m.get("tags", [])[:12], "pipeline": m.get("pipeline_tag"),
                                   "files": [s["rfilename"] for s in m["siblings"]][:12]}
    json.dump(out, open(a.json, "w"), indent=1)
    print(json.dumps({k: {"sha": v["sha"], "license": v["license"], "has_weights": v["has_weights"]} for k, v in out["repos"].items()}, indent=1))

if __name__ == "__main__":
    sys.exit(main())
