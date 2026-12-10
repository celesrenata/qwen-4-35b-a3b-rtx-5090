#!/usr/bin/env python3
"""Numerical reference (upstream #2139): tokenizer compatibility of our pack with the BF16 reference
jesdga/basalt-quality-v2 qwen4-35b-a3b/ref_qwen4_35b_assistant.safetensors (sha256 6ad492ae...).
Against a running serve of our pack: (1) the reference's token stream equals corpus.jsonl's ids, conversation by conversation;
(2) every non-assistant segment (template, user text, tool responses: tokenized canonically by the reference's tokenizer) decodes
and re-encodes to the same ids through our pack's tokenizer; (3) the full stream's decode/re-encode, reported only (generated
text may use a non-canonical split, so a mismatch there is not by itself a tokenizer difference); (4) the special ids.
Writes OUT/tokcheck.json."""
import argparse, array, json, pathlib, struct, sys, urllib.request
ap = argparse.ArgumentParser()
ap.add_argument("--ref", required=True); ap.add_argument("--corpus", required=True); ap.add_argument("--url", required=True); ap.add_argument("--out", required=True)
a = ap.parse_args()
def load(path):
    f = open(path, "rb"); n = struct.unpack("<Q", f.read(8))[0]; h = json.loads(f.read(n)); base = 8 + n; meta = h.pop("__metadata__", {})
    dt = {"I32": "i", "I64": "q", "U8": "B", "F32": "f"}
    out = {}
    for k, v in h.items():
        if k in ("tokens", "roles", "conv_off"):
            s, e = v["data_offsets"]; f.seek(base + s); x = array.array(dt[v["dtype"]]); x.frombytes(f.read(e - s)); out[k] = x
    return out, meta
def post(path, body):
    return json.load(urllib.request.urlopen(urllib.request.Request(a.url + path, json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=600))
T, meta = load(a.ref)
corpus = [json.loads(l) for l in open(a.corpus)]
ids_meta = json.loads(meta["ids"])
res = {"n_convs": len(corpus), "stream_equal": 0, "stream_diff": [], "segments": 0, "segments_equal": 0, "segment_diffs": [], "full_roundtrip_equal": 0}
for i, c in enumerate(corpus):
    o0, o1 = int(T["conv_off"][i]), int(T["conv_off"][i + 1]); tok = T["tokens"][o0:o1].tolist(); roles = T["roles"][o0:o1].tolist()
    if c["id"] != ids_meta[i] or tok != c["ids"]: res["stream_diff"].append(c["id"]); continue
    res["stream_equal"] += 1
    j = 0
    while j < len(tok):   # maximal runs of role 2 (non-assistant), skipping BOS
        if roles[j] != 2: j += 1; continue
        k = j
        while k < len(tok) and roles[k] == 2: k += 1
        seg = tok[j:k]; res["segments"] += 1
        back = post("/tokenize", {"content": post("/detokenize", {"tokens": seg})["content"], "parse_special": True})["tokens"]
        if back == seg: res["segments_equal"] += 1
        elif len(res["segment_diffs"]) < 20: res["segment_diffs"].append({"conv": c["id"], "at": j, "ref": seg[:40], "ours": back[:40]})
        j = k
    full = post("/tokenize", {"content": post("/detokenize", {"tokens": tok})["content"], "parse_special": True})["tokens"]
    res["full_roundtrip_equal"] += full == tok
specials = {"<|im_start|>": 248045, "<|im_end|>": 248046, "<|endoftext|>": 248044, "<think>": 248068, "</think>": 248069}
res["specials"] = {s: post("/tokenize", {"content": s, "parse_special": True})["tokens"] for s in specials}
res["specials_ok"] = all(res["specials"][s] == [v] for s, v in specials.items())
res["compatible"] = res["stream_equal"] == res["n_convs"] and res["segments_equal"] == res["segments"] and res["specials_ok"]
pathlib.Path(a.out).write_text(json.dumps(res, indent=1))
print(json.dumps({k: res[k] for k in ("n_convs", "stream_equal", "segments", "segments_equal", "full_roundtrip_equal", "specials_ok", "compatible")}))
