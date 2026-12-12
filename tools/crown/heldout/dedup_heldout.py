#!/usr/bin/env python3
"""CROWN CR-06 held-out deduplication (protocol section 3 item 3). CPU only; its run log and manifest.json are read before any Tier 3 job uses the set.
Each held-out item (likelihood document, coding task, tool task) is tested against every discovery item:
  exact  SHA-256 of the whitespace-normalised text equals that of a discovery item                      -> dropped
  window the item shares at least one 13-token window with a discovery item                             -> dropped
  share  more than 20% of the item's 13-token windows occur in the discovery text                      -> dropped (implied by `window`, kept as its own reason)
Tokens are those of the tokenizer of the pack under test (R0-dense-q8; the Qwen4 tokenizer is shared by the packs). Discovery sets (identities are the file sha256s):
  tier1       the Tier 1 conversations of tools/crown/tier1_subset.json resolved to corpus.jsonl rows (ids as stored), plus every Gate v2 item (Tier 1 a, b, d, e lists are Gate v2 items)
  tier2       the 185 rendered corpus prompts (ascension-c, commit 00ed812; all message text)
  gate_v2     the Gate v2 corpus: likelihood documents, coding tasks (prompt + files + tests + solution), tool tasks (system, user, tool descriptions, spec strings)
  e3_corpus   corpus.jsonl (417 conversations, sha256 73ceaac2...; its ids are the E3 BF16 reference token streams, checked by qref_tokcheck.py) and, as decoded text, the same
  streams     the repo-text streams of the earlier gates: the qwen repo's docs/*.md, docs/phoenix/*.md and tools/wildfire/*.py
The manifest lists, for every item: id, kind, source, sha256 of the normalised text, sha256 of the item file, token and window counts and the overlap counts per discovery set;
dropped items with their reasons; the discovery sets' identities; and `manifest_sha256`, the SHA-256 of the canonical JSON of everything else (sorted keys, compact separators).
usage: dedup_heldout.py --corpus DIR --out manifest.json --pack PACK --up-tools DIR --gate2-corpus DIR --corpus-jsonl F --tier1-subset F --tier2-prompts F.jsonl.gz --streams-root DIR [--e3-sums F]"""
import argparse, gzip, hashlib, json, pathlib, sys
N_WINDOW, SHARE_LIMIT = 13, 0.20
def norm_text(t): return " ".join(t.split())
def sha(t): return hashlib.sha256(norm_text(t).encode()).hexdigest()
def file_sha(p): return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def windows(parts, n=N_WINDOW):
    """Set of n-token windows (tuples hashed to 64-bit ints, deterministic for ints) over a list of token-id lists; windows never span two parts."""
    return {hash(tuple(ids[i:i + n])) for ids in parts for i in range(len(ids) - n + 1)}
def strings(o):
    if isinstance(o, str): yield o
    elif isinstance(o, dict):
        for v in o.values(): yield from strings(v)
    elif isinstance(o, list):
        for v in o: yield from strings(v)
SPEC_SCAFFOLD = ("expected_behavior", "critical_failure_rules", "readonly_tools", "allow_extra_readonly")   # fixed enum fields of the spec format, not prompt or fixture text
def task_parts(kind, t):
    """The strings of a task that are compared, each tokenised on its own so that a window never spans two files or fields.
    coding: prompt, every fixture, test and solution file. tool: system, user, tool descriptions and the spec's strings except the fixed enum scaffolding of the spec format
    (applied identically to the Gate v2 side)."""
    if kind == "coding": return [t["prompt"]] + list(t["files"].values()) + list(t["hidden_tests"].values()) + list(t["solution"].values())
    spec = {k: v for k, v in t["spec"].items() if k not in SPEC_SCAFFOLD}
    return [t["system"], t["user"]] + [x["description"] for x in t["tools"]] + list(strings(spec))
def task_text(kind, t): return "\n".join(task_parts(kind, t))
class Discovery:
    """name -> {'hashes': set of window hashes, 'texts': {sha: label}, 'items': n}"""
    def __init__(self): self.sets = {}
    def add(self, name, label, parts=None, text=None):
        s = self.sets.setdefault(name, dict(hashes=set(), texts={}, items=0, tokens=0)); s["items"] += 1
        if parts is not None: s["hashes"] |= windows(parts); s["tokens"] += sum(len(p) for p in parts)
        if text is not None: s["texts"].setdefault(sha(text), label)
def classify(item_parts, item_text, disc):
    """-> dict(per_set {name: {shared_windows, windows, exact}}, reasons [..]). Pure function of the inputs, unit-tested."""
    w = windows(item_parts); total = len(w); per, reasons = {}, []
    h = sha(item_text)
    for name, s in sorted(disc.sets.items()):
        shared = len(w & s["hashes"]); ex = s["texts"].get(h)
        per[name] = dict(shared_windows=shared, windows=total, share=(shared / total if total else 0.0), exact=ex)
        if ex: reasons.append(f"exact:{name}:{ex}")
        if shared: reasons.append(f"window:{name}:{shared}")
        if total and shared / total > SHARE_LIMIT: reasons.append(f"share>20%:{name}:{shared / total:.3f}")
    return dict(per_set=per, reasons=reasons)
def load_tokenizer(pack, up_tools):
    sys.path.insert(0, up_tools)
    from model_file import ModelFile
    from tokenizer import Tokenizer
    tok = Tokenizer.from_metadata(json.loads(ModelFile(pack).read("meta"))["gguf_kv"])
    return tok
def read_heldout(corpus):
    corpus = pathlib.Path(corpus); items = []
    for f in sorted((corpus / "likelihood").glob("*/*.txt")):
        items.append(dict(id=f"doc:{f.parent.name}/{f.name}", kind="likelihood", group=f.parent.name, path=f, text=f.read_text(), parts=[f.read_text()]))
    for kind, sub in (("coding", "coding"), ("toolcall", "toolcall")):
        for f in sorted((corpus / sub).glob("*.json")):
            t = json.loads(f.read_text()); items.append(dict(id=t["id"], kind=kind, group=t["family"], path=f, text=task_text(kind, t), parts=task_parts(kind, t)))
    return items
def build_discovery(a, tok, ident):
    d = Discovery()
    rows = [json.loads(l) for l in open(a.corpus_jsonl)]
    ident["corpus_jsonl"] = dict(path=a.corpus_jsonl, sha256=file_sha(a.corpus_jsonl), rows=len(rows))
    sub = json.loads(pathlib.Path(a.tier1_subset).read_text()); ident["tier1_subset"] = dict(path=a.tier1_subset, sha256=file_sha(a.tier1_subset), conversations=len(sub["conversations"]))
    for i in sub["conversations"]: d.add("tier1", f"conv:{rows[i]['id']}", parts=[rows[i]["ids"]], text=tok.decode(rows[i]["ids"]))
    for r in rows: d.add("e3_corpus", r["id"], parts=[r["ids"]], text=tok.decode(r["ids"]))
    g2 = pathlib.Path(a.gate2_corpus)
    gm = g2.parent / "corpus-manifest.json"
    ident["gate_v2"] = dict(path=str(g2), manifest_sha256=file_sha(gm) if gm.exists() else None, files=sum(1 for _ in g2.rglob("*") if _.is_file()))
    for f in sorted(x for x in (g2 / "likelihood").glob("*/*") if x.is_file()):
        t = f.read_text(); ids = tok.encode(t, parse_special=False)
        for nm in ("gate_v2", "tier1"): d.add(nm, f"likelihood/{f.parent.name}/{f.name}", parts=[ids], text=t)
    for kind in ("coding", "toolcall"):
        for f in sorted((g2 / kind).glob("*.json")):
            t = json.loads(f.read_text()); text = task_text(kind, t); parts = [tok.encode(x, parse_special=False) for x in task_parts(kind, t)]
            for nm in ("gate_v2", "tier1"): d.add(nm, t["id"], parts=parts, text=text)
    raw = gzip.decompress(pathlib.Path(a.tier2_prompts).read_bytes()).decode()
    ident["tier2_prompts"] = dict(path=a.tier2_prompts, sha256=file_sha(a.tier2_prompts))
    for line in raw.splitlines():
        if line.strip():
            o = json.loads(line); text = "\n".join(strings(o)); d.add("tier2", "prompt:" + str(o.get("id")), parts=[tok.encode(x, parse_special=False) for x in strings(o)], text=text)
    root = pathlib.Path(a.streams_root); files = sorted(root.glob("docs/*.md")) + sorted(root.glob("docs/phoenix/*.md")) + sorted(root.glob("tools/wildfire/*.py"))
    ident["streams"] = dict(root=str(root), files=len(files), sha256_of_listing=hashlib.sha256("\n".join(f"{f.relative_to(root)} {file_sha(f)}" for f in files).encode()).hexdigest())
    for f in files:
        t = f.read_text(errors="ignore"); d.add("streams", str(f.relative_to(root)), parts=[tok.encode(t, parse_special=False)], text=t)
    if a.e3_sums and pathlib.Path(a.e3_sums).exists():
        ident["e3_reference_sums"] = {l.split()[-1]: l.split()[0] for l in pathlib.Path(a.e3_sums).read_text().splitlines() if l.strip()}
    return d
def run(items, encode, disc):
    kept, dropped, rows = [], [], []
    for it in items:
        parts = [encode(x) for x in it.get("parts") or [it["text"]]]; c = classify(parts, it["text"], disc)
        row = dict(id=it["id"], kind=it["kind"], group=it["group"], source=it.get("source", ""), sha256=sha(it["text"]), file=str(it["path"].name) if it.get("path") else "",
                   file_sha256=file_sha(it["path"]) if it.get("path") else "", tokens=sum(len(p) for p in parts), windows=sum(max(0, len(p) - N_WINDOW + 1) for p in parts),
                   overlap={k: dict(shared_windows=v["shared_windows"], share=round(v["share"], 6), exact=v["exact"]) for k, v in c["per_set"].items()})
        rows.append(row)
        (dropped if c["reasons"] else kept).append(dict(row, reasons=c["reasons"]) if c["reasons"] else row)
    return rows, kept, dropped
def canonical(manifest):
    m = {k: v for k, v in manifest.items() if k != "manifest_sha256"}
    return json.dumps(m, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
def main(argv=None):
    ap = argparse.ArgumentParser()
    for k in ("corpus", "out", "pack", "up-tools", "gate2-corpus", "corpus-jsonl", "tier1-subset", "tier2-prompts", "streams-root"): ap.add_argument("--" + k, required=True)
    ap.add_argument("--e3-sums"); ap.add_argument("--sources", help="build_sources.json of the builder: item source labels")
    a = ap.parse_args(argv)
    tok = load_tokenizer(a.pack, a.up_tools); encode = lambda t: tok.encode(t, parse_special=False)
    ident = {}; disc = build_discovery(a, tok, ident)
    items = read_heldout(a.corpus)
    if a.sources:
        src = {s["file"]: s["source"] for s in json.loads(pathlib.Path(a.sources).read_text())["likelihood_sources"]}
        for it in items:
            it["source"] = src.get(it["id"][4:], "") if it["kind"] == "likelihood" else "authored: tools/crown/heldout/build_heldout.py (families %s)" % it["group"]
    rows, kept, dropped = run(items, encode, disc)
    sets = {n: dict(items=s["items"], tokens=s["tokens"], windows=len(s["hashes"]), normalised_texts=len(s["texts"])) for n, s in sorted(disc.sets.items())}
    man = dict(version=1, window_tokens=N_WINDOW, share_limit=SHARE_LIMIT, tokenizer=dict(pack=a.pack, pack_sha256=file_sha(a.pack), tokenizer_source=a.up_tools),
               discovery_identities=ident, discovery_sets=sets, items=rows, kept=[r["id"] for r in kept], dropped=dropped,
               counts=dict(items=len(rows), kept=len(kept), dropped=len(dropped), kept_by_kind={k: sum(r["kind"] == k for r in kept) for k in ("likelihood", "coding", "toolcall")},
                           dropped_by_kind={k: sum(r["kind"] == k for r in dropped) for k in ("likelihood", "coding", "toolcall")}))
    man["manifest_sha256"] = hashlib.sha256(canonical(man).encode()).hexdigest()
    pathlib.Path(a.out).write_text(json.dumps(man, indent=1, sort_keys=True, ensure_ascii=False) + "\n")
    print(json.dumps(dict(counts=man["counts"], discovery_sets=sets, manifest_sha256=man["manifest_sha256"])))
    for d in dropped[:25]: print("dropped", d["id"], d["reasons"][:3])
    return 0
if __name__ == "__main__":
    sys.exit(main())
