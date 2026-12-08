#!/usr/bin/env python3
"""Build the FEAT-002 evaluation inputs on esnixi (CPU only). Extends AFTERBURNER prep.py (not edited).
  prep_r0mkv.py --manifest M --archive A --ab-prompts AFTERBURNER prompts.json --out DIR [--retrieval]
Writes DIR/r0mkv-prompts.json: tf (six repo-text streams, unchanged from AFTERBURNER), corpus (185 rendered prompts with
categories and context group), retrieval (64K/128K/256K x depth 10/50/90 x 3 needles), tf_meta (categories).
Token counts of corpus prompts must equal the manifest's Qwen4 n_prompt_tokens (else exit 3)."""
import argparse, glob, gzip, hashlib, importlib.util, json, pathlib, random, sys
UP = "/nix/store/r0sqhl7xdhhmy74r6wqcd78vqwr7cpay-basalt-qwen4-upstream-ref-0.6.2"
sys.path.insert(0, UP + "/tools")
KPACK = "/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt"
CTXS = {"64K": 65536, "128K": 131072, "256K": 262144}
DEPTHS = (10, 50, 90)
NEEDLES = 3
SEED = 20261208

def load_encoder():
    from model_file import ModelFile
    from tokenizer import Tokenizer
    tok = Tokenizer.from_metadata(json.loads(ModelFile(KPACK).read("meta"))["gguf_kv"])
    spec = importlib.util.spec_from_file_location("encoding_qwen4", "/var/lib/foxfire/checkpoint/qwen4/encoding_qwen4.py")
    m = importlib.util.module_from_spec(spec); sys.modules["encoding_qwen4"] = m; spec.loader.exec_module(m)
    class Seg:
        def tokenize_segment(self, text, allow_special=False): return tok.encode(text, parse_special=allow_special)
    return tok, m.Qwen4ChatEncoder(Seg())

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True); ap.add_argument("--archive", required=True)
    ap.add_argument("--ab-prompts", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--repo", default="/var/lib/foxfire/repo"); ap.add_argument("--no-retrieval", action="store_true")
    a = ap.parse_args()
    tok, enc = load_encoder()
    man = json.load(open(a.manifest))
    assert hashlib.sha256(open(a.archive, "rb").read()).hexdigest() == man["prompt_archive"]["sha256"], "archive hash"
    recs = {}
    for line in gzip.open(a.archive, "rt", encoding="utf-8"):
        r = json.loads(line); recs[r["id"]] = r
    out = {"seed": SEED, "tf": {}, "tf_meta": {}, "corpus": {}, "retrieval": {}}
    ab = json.load(open(a.ab_prompts))
    for n, ids in ab["tf"].items():
        out["tf"][n] = ids; out["tf_meta"][n] = {"category": "prose" if n.startswith("prose") else "python"}
    bad = []
    for e in man["entries"]:
        tid = e["original_task_id"]; r = recs[tid]
        ids = enc.render_tokens(r["messages"], r.get("tools") or None, add_generation_prompt=True, reasoning_effort=e["seed"]["reasoning_effort"])
        if len(ids) != e["qwen4"]["n_prompt_tokens"]: bad.append((tid, len(ids), e["qwen4"]["n_prompt_tokens"]))
        out["corpus"][tid] = {"ids": ids, "category": e["test"], "group": e["context_label"], "max_new_tokens": e["max_new_tokens"]}
        out["tf_meta"][tid] = {"category": e["test"], "group": e["context_label"]}
    if bad:
        print("token count mismatch", bad[:5], file=sys.stderr); sys.exit(3)
    if not a.no_retrieval:
        files = sorted(glob.glob(a.repo + "/docs/*.md")) + sorted(glob.glob(a.repo + "/tools/**/*.py", recursive=True))
        rng = random.Random(SEED)
        hay_ids, i = [], 0
        while len(hay_ids) < 270000 and i < 20 * len(files):
            f = files[i % len(files)]
            hay_ids += tok.encode(f"\n\n### file {i}: {f}\n" + pathlib.Path(f).read_text(errors="ignore"), parse_special=False); i += 1
        names = ["alpha", "bravo", "charlie", "delta", "echo", "foxtrot", "golf", "hotel", "india"]
        for label, ctx in CTXS.items():
            for dpt in DEPTHS:
                for k in range(NEEDLES):
                    ntok = ctx - 3000
                    off = rng.randrange(0, max(1, len(hay_ids) - ntok))
                    h = tok.decode(hay_ids[off:off + ntok]); val = str(rng.randint(100000, 999999)); nm = f"{names[(dpt // 10 + k) % 9]}{k}"
                    p = h.rfind("\n", 0, int(len(h) * dpt / 100)) + 1
                    h = h[:p] + f"NOTE: the access code for vault {nm} is {val}.\n" + h[p:]
                    q = f"Below is a long document.\n\n{h}\n\nWhat is the access code for vault {nm}? Answer in the form {nm}=N."
                    ids = enc.render_tokens([{"role": "user", "content": q}], None, add_generation_prompt=True, reasoning_effort="low")
                    if len(ids) > ctx - 64: ids = None
                    out["retrieval"][f"{label}-d{dpt}-n{k}"] = {"ids": ids, "ctx": label, "depth": dpt, "needle": nm, "value": val}
        short = [c for c, v in out["retrieval"].items() if v["ids"] is None]
        if short: print("retrieval prompts over budget:", short, file=sys.stderr); sys.exit(4)
    pathlib.Path(a.out).mkdir(parents=True, exist_ok=True)
    json.dump(out, open(pathlib.Path(a.out) / "r0mkv-prompts.json", "w"))
    print({"tf": len(out["tf"]), "corpus": {c: sum(1 for v in out["corpus"].values() if v["category"] == c) for c in ("toolcall", "codeedit", "needle")},
           "retrieval": {k: len(v["ids"]) for k, v in out["retrieval"].items()}})

if __name__ == "__main__":
    main()
