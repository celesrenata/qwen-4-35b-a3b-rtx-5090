#!/usr/bin/env python3
"""Copy the kept items of the held-out manifest into a run corpus (the layout the Gate v2 scripts read), after checking the manifest hash and every item's file sha256.
Dropped items are never copied. Exit 3 on any mismatch. usage: materialize.py MANIFEST CORPUS OUT"""
import hashlib, json, pathlib, shutil, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from dedup_heldout import canonical
def main(manifest, corpus, out):
    m = json.loads(pathlib.Path(manifest).read_text()); corpus, out = pathlib.Path(corpus), pathlib.Path(out)
    if hashlib.sha256(canonical(m).encode()).hexdigest() != m["manifest_sha256"]: print("manifest_sha256 does not match the manifest content"); return 3
    keep = set(m["kept"]); n = 0
    for r in m["items"]:
        if r["id"] not in keep: continue
        sub = pathlib.Path("likelihood") / r["group"] if r["kind"] == "likelihood" else pathlib.Path(r["kind"])
        src = corpus / sub / r["file"]
        if hashlib.sha256(src.read_bytes()).hexdigest() != r["file_sha256"]: print("file differs from the manifest:", src); return 3
        (out / sub).mkdir(parents=True, exist_ok=True); shutil.copyfile(src, out / sub / r["file"]); n += 1
    print(f"materialized {n} kept items of {len(m['items'])}; manifest_sha256 {m['manifest_sha256']}")
    return 0
if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:4]))
