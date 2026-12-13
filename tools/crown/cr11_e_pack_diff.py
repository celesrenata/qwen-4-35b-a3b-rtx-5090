#!/usr/bin/env python3
"""CR11 family E: which tensors of a candidate pack differ from two reference packs, by the bytes of each tensor (per-tensor sha256 from each pack's own gguf offsets).
  cr11_e_pack_diff.py --pack E1.basalt --ref R0-rebuild.basalt --ref R0-dense-q8.basalt --tools basalt/tools [--out F.json]
For every reference the output lists how many tensors are equal, how many differ (grouped by tensor family: gdn, qsa, shared_expert, other) and any tensor present in one
pack only. It reads, never writes. E1 (qsa and shared_expert restored to Q8_0, GDN left at Q6_K) must differ from R0-rebuild in exactly the qsa and shared_expert tensors and from
R0-dense-q8 in exactly the GDN tensors; the report states what was found, whatever it is."""
import argparse
import hashlib
import json
import re
import sys
CHUNK = 64 << 20
GDN = ("attn_qkv.weight", "attn_gate.weight", "ssm_out.weight")
QSA = ("attn_q.weight", "attn_k.weight", "attn_v.weight", "attn_output.weight")
SHX = ("ffn_gate_shexp.weight", "ffn_up_shexp.weight", "ffn_down_shexp.weight")
def family(name: str) -> str:
    tail = re.sub(r"^blk\.\d+\.", "", name)
    return "gdn" if tail in GDN else "qsa" if tail in QSA else "shared_expert" if tail in SHX else "other"
def tensor_hashes(path: str, mf) -> dict:
    m = mf.ModelFile(path)
    meta = json.loads(m.read("meta"))
    goff, _gsize = m.section("gguf")
    out = {}
    with open(path, "rb") as f:
        for name, t in sorted(meta["tensors"].items(), key=lambda kv: kv[1]["offset"]):
            f.seek(goff + t["offset"])
            h, left = hashlib.sha256(), t["bytes"]
            while left:
                b = f.read(min(CHUNK, left))
                if not b:
                    raise SystemExit(f"{path}: short read of {name}")
                h.update(b)
                left -= len(b)
            out[name] = {"sha256": h.hexdigest(), "type": t.get("type"), "bytes": t["bytes"]}
    return out
def compare(cand: dict, ref: dict) -> dict:
    fam_equal, fam_diff = {}, {}
    only_c, only_r = sorted(set(cand) - set(ref)), sorted(set(ref) - set(cand))
    for n in sorted(set(cand) & set(ref)):
        d = fam_equal if cand[n]["sha256"] == ref[n]["sha256"] else fam_diff
        d.setdefault(family(n), []).append(n)
    types = {}
    for n in fam_diff.get("gdn", []) + fam_diff.get("qsa", []) + fam_diff.get("shared_expert", []) + fam_diff.get("other", []):
        k = f"{ref[n]['type']}->{cand[n]['type']}"
        types[k] = types.get(k, 0) + 1
    return {"equal": {k: len(v) for k, v in sorted(fam_equal.items())}, "differ": {k: len(v) for k, v in sorted(fam_diff.items())},
            "differ_type_change": types, "only_in_candidate": only_c[:10], "only_in_reference": only_r[:10],
            "differing_other": fam_diff.get("other", [])[:20]}
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--pack", required=True)
    ap.add_argument("--ref", action="append", required=True)
    ap.add_argument("--tools", required=True)
    ap.add_argument("--out")
    a = ap.parse_args()
    if a.tools not in sys.path:
        sys.path.insert(0, a.tools)
    import model_file as mf
    cand = tensor_hashes(a.pack, mf)
    res = {"pack": a.pack, "n_tensors": len(cand), "against": {}}
    for r in a.ref:
        res["against"][r] = compare(cand, tensor_hashes(r, mf))
    print(json.dumps(res, indent=1))
    if a.out:
        open(a.out, "w").write(json.dumps(res, indent=1) + "\n")
    return 0
if __name__ == "__main__":
    sys.exit(main())
