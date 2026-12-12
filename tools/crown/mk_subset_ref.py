#!/usr/bin/env python3
"""CROWN CR-02B: a derived BF16 quality reference holding only the conversations of a subset file (tools/crown/tier1_subset.json).
The source reference is never modified (its sha256 is checked against SHA256SUMS' entry first); the derived file has the same tensors and
metadata with conv_off, row_off, tokens, roles, topk_ids, topk_lp and leftover cut to the chosen conversations, in the source's order, so
`basalt-bench --quality` scores exactly those conversations with the engine's own estimator. Also writes SHA256SUMS next to it.
  mk_subset_ref.py --src REF.safetensors --subset tier1_subset.json --out-dir DIR [--max-context 5120]"""
import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path
import numpy as np
DT = {"I64": "<i8", "I32": "<i4", "U8": "u1", "F32": "<f4"}
def read(path):
    with open(path, "rb") as f:
        n = struct.unpack("<Q", f.read(8))[0]
        head = json.loads(f.read(n))
        base = 8 + n
        t = {}
        for k, e in head.items():
            if k == "__metadata__":
                continue
            f.seek(base + e["data_offsets"][0])
            t[k] = np.frombuffer(f.read(e["data_offsets"][1] - e["data_offsets"][0]), DT[e["dtype"]])
    return head, t
def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()
def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--src", required=True)
    ap.add_argument("--subset", required=True)
    ap.add_argument("--out-dir", required=True)
    a = ap.parse_args()
    src = Path(a.src)
    sums = (src.parent / "SHA256SUMS").read_text().split("\n")
    want = [l.split()[0] for l in sums if l.strip().endswith(src.name)]
    if not want or sha(src) != want[0]:
        print("source reference does not match SHA256SUMS", file=sys.stderr)
        return 2
    conv = json.load(open(a.subset))["conversations"]
    head, t = read(src)
    co, ro = t["conv_off"], t["row_off"]
    if sorted(conv) != conv or conv[-1] >= len(co) - 1:
        print("subset must be ascending conversation indices of the source", file=sys.stderr)
        return 2
    tok, roles, lef, ids, lp = t["tokens"], t["roles"], t["leftover"], t["topk_ids"], t["topk_lp"]
    n_conv_off, n_tok_off, n_row_off = [0], [], []
    tokens, rl, lo, ti, tl, rows = [], [], [], [], [], [0]
    for c in conv:
        a0, b0 = int(co[c]), int(co[c + 1])
        tokens.append(tok[a0:b0]); rl.append(roles[a0:b0]); lo.append(lef[a0:b0])
        for i in range(a0, b0):
            r0, r1 = int(ro[i]), int(ro[i + 1])
            ti.append(ids[r0:r1]); tl.append(lp[r0:r1]); rows.append(rows[-1] + (r1 - r0))
        n_conv_off.append(n_conv_off[-1] + (b0 - a0))
    # row_off has one entry per token plus one: the source's last conversation boundary shares its entry, so the entries are re-derived per token
    out = {"conv_off": np.array(n_conv_off, "<i8"), "row_off": np.array(rows, "<i8"), "leftover": np.concatenate(lo).astype("<f4"),
           "topk_lp": np.concatenate(tl).astype("<f4"), "tokens": np.concatenate(tokens).astype("<i4"),
           "topk_ids": np.concatenate(ti).astype("<i4"), "roles": np.concatenate(rl).astype("u1")}
    if len(out["row_off"]) != len(out["tokens"]) + 1 or len(out["leftover"]) != len(out["tokens"]):
        print("row_off or leftover length does not fit the tokens", file=sys.stderr)
        return 1
    meta = dict(head["__metadata__"])
    ids_meta = json.loads(meta["ids"])
    meta["ids"] = json.dumps([ids_meta[c] for c in conv])
    try:
        meta["sources"] = json.dumps([json.loads(meta["sources"])[c] for c in conv])
    except Exception:
        pass
    meta["n_convs"] = str(len(conv))
    meta["derived_from"] = f"{src.name} sha256 {want[0]}; conversations {conv}"
    hdr, off = {"__metadata__": meta}, 0
    order = ["conv_off", "row_off", "leftover", "topk_lp", "tokens", "topk_ids", "roles"]
    for k in order:
        arr = out[k]
        dt = {"<i8": "I64", "<i4": "I32", "u1": "U8", "<f4": "F32"}[arr.dtype.str.replace("|", "")] if arr.dtype.str.replace("|", "") in ("<i8", "<i4", "u1", "<f4") else None
        hdr[k] = {"dtype": dt, "shape": [len(arr)], "data_offsets": [off, off + arr.nbytes]}
        off += arr.nbytes
    hb = json.dumps(hdr, separators=(",", ":")).encode()
    hb += b" " * ((8 - len(hb) % 8) % 8)
    od = Path(a.out_dir)
    od.mkdir(parents=True, exist_ok=True)
    dst = od / ("ref_" + src.name.removeprefix("ref_").replace(".safetensors", "_subset.safetensors"))
    with open(dst, "wb") as f:
        f.write(struct.pack("<Q", len(hb))); f.write(hb)
        for k in order:
            f.write(out[k].tobytes())
    (od / "SHA256SUMS").write_text(f"{sha(dst)}  {dst.name}\n")
    print(f"{dst} conversations {len(conv)} tokens {len(out['tokens'])} rows {len(out['topk_ids'])} sha256 {sha(dst)}")
    return 0
if __name__ == "__main__":
    sys.exit(main())
