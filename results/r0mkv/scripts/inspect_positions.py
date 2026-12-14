#!/usr/bin/env python3
"""Decode the listed flips (margin >= 1 nat) and extreme dNLL positions for inspection notes (CPU, esnixi: needs the pack tokenizer).
  inspect_positions.py COMPARE.json PROMPTS.json CONT.json OUT.json"""
import json, sys
sys.path.insert(0, "/nix/store/r0sqhl7xdhhmy74r6wqcd78vqwr7cpay-basalt-qwen4-upstream-ref-0.6.2/tools")
from model_file import ModelFile
from tokenizer import Tokenizer
K = "/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt"
tok = Tokenizer.from_metadata(json.loads(ModelFile(K).read("meta"))["gguf_kv"])
rep, D, cont = json.load(open(sys.argv[1])), json.load(open(sys.argv[2])), json.load(open(sys.argv[3]))
def ids_of(s):
    if s in D["tf"]: return D["tf"][s]
    return D["corpus"][s]["ids"] + cont.get(s, [])
out = {}
for key in ("flips_ge_1nat", "extreme_dnll_top20", "extreme_dnll_ge_3"):
    rows = []
    for r in rep.get(key, []):
        ids = ids_of(r["stream"]); p = r["pos"]
        # score rows: pos is the source position; the forced token is ids[pos+1] or ids[pos]; context = text before the forced token
        j = p + 1 if p + 1 < len(ids) and ids[p + 1] == r["tok"] else p
        rows.append(dict(r, context=tok.decode(ids[max(0, j - 24):j])[-160:], forced=tok.decode([r["tok"]]), ref_top1_text=tok.decode([r["ref_top1"]]),
                         new_top1_text=tok.decode([r["new_top1"]]), in_prompt=(r["stream"] in D["corpus"] and j < len(D["corpus"][r["stream"]]["ids"]))))
    out[key] = rows
json.dump(out, open(sys.argv[4], "w"), indent=1, ensure_ascii=False)
print({k: len(v) for k, v in out.items()})
