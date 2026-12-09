#!/usr/bin/env python3
"""Overlap check of the gate V2 corpus against the failed gate's examples and the repo-text streams.
References: (1) the recovered corpus ascension-c-corpus @ 00ed812 (185 rendered prompts, all message text, read with `git show`),
            (2) the six repo-text stream sources: docs/*.md and tools/wildfire/*.py of this worktree (the AFTERBURNER streams'
                sources), plus docs/phoenix/*.md.
Tests per corpus item (likelihood document; coding task = prompt + fixture + hidden tests + solution; tool task = system + user + spec):
  - exact: sha256 of the whitespace/case-normalised item text equals that of any reference item or reference file;
  - copy: any run of 12 consecutive tokens (identifiers, numbers, single symbols; lower-cased; at least 3/4 identifiers or numbers) shared
            with the reference text. Shorter 8-token matches are generic language idioms (for example 'int(x) for x in s.split'); they are
            listed in the output as idiom-level hits and do not count as overlap.
Writes results/revised/overlap-check.json; exit 0 only when there is zero overlap."""
import argparse, collections, gzip, hashlib, json, pathlib, re, subprocess, sys
HERE = pathlib.Path(__file__).resolve().parent
REVISED = HERE.parent
REPO = HERE.parents[2]
N = 8          # reported (idiom-level) n-gram length
N_COPY = 12    # gate criterion: a shared run of this many tokens counts as copied text
MIN_COMMON = 25
TOK = re.compile(r"[A-Za-z_][A-Za-z_0-9]*|\d+|[^\sA-Za-z_0-9]")
def toks(t): return [x.lower() for x in TOK.findall(t)]
def grams(t, n=N):
    """n-grams with at least 3/4 identifier/number tokens (pure punctuation/JSON-syntax runs are not content)."""
    w = toks(t)
    need = n * 3 // 4
    return {" ".join(w[i:i + n]) for i in range(len(w) - n + 1) if sum(x[0].isalnum() or x[0] == "_" for x in w[i:i + n]) >= need}
def norm_hash(t): return hashlib.sha256(" ".join(t.lower().split()).encode()).hexdigest()
def strings(o):
    if isinstance(o, str): yield o
    elif isinstance(o, dict):
        for v in o.values(): yield from strings(v)
    elif isinstance(o, list):
        for v in o: yield from strings(v)
def ref_items():
    raw = subprocess.run(["git", "-C", str(REPO), "show", "00ed812:results/phoenix/ascension-c/corpus/qwen4-corpus-prompts.jsonl.gz"], capture_output=True, check=True).stdout
    for line in gzip.decompress(raw).decode().splitlines():
        if line.strip(): yield "ascension-c:" + json.loads(line)["id"], "\n".join(strings(json.loads(line)))
    for pat in ("docs/*.md", "docs/phoenix/*.md", "tools/wildfire/*.py"):
        for f in sorted(REPO.glob(pat)): yield f"stream:{f.relative_to(REPO)}", f.read_text(errors="ignore")
def corpus_items():
    C = REVISED / "corpus"
    for f in sorted((C / "likelihood").glob("*/*")):
        yield f"likelihood/{f.parent.name}/{f.name}", f.read_text()
    for f in sorted((C / "coding").glob("*.json")):
        t = json.loads(f.read_text()); yield f"coding/{t['id']}", "\n".join([t["prompt"]] + list(t["files"].values()) + list(t["hidden_tests"].values()) + list(t["solution"].values()))
    for f in sorted((C / "toolcall").glob("*.json")):
        t = json.loads(f.read_text()); yield f"toolcall/{t['id']}", "\n".join(strings({k: t[k] for k in ("system", "user", "spec")}))
def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default=str(REVISED / "overlap-check.json")); a = ap.parse_args()
    refs = list(ref_items())
    refgrams, refgrams8, refhash = set(), set(), {}
    for name, text in refs:
        refgrams |= grams(text, N_COPY); refgrams8 |= grams(text, N); refhash[norm_hash(text)] = name
    items = list(corpus_items())
    exact, copied, idiom = [], [], []
    for n, t in items:
        h = norm_hash(t)
        if h in refhash: exact.append((n, refhash[h]))
        c = grams(t, N_COPY) & refgrams
        if c: copied.append({"item": n, "shared_%d_grams" % N_COPY: len(c), "example": sorted(c)[0]})
        i8 = grams(t, N) & refgrams8
        if i8: idiom.append({"item": n, "shared_%d_grams" % N: len(i8), "example": sorted(i8)[0]})
    rep = {"reference_items": len(refs), "reference_sources": {"ascension_c_prompts": sum(1 for n, _ in refs if n.startswith("ascension-c:")), "repo_text_files": sum(1 for n, _ in refs if n.startswith("stream:"))},
           "corpus_items": len(items), "criterion": f"zero exact matches and zero items sharing a {N_COPY}-token content run with any reference",
           "exact_matches": exact, f"items_sharing_{N_COPY}gram": copied, "overlap_count": len(exact) + len(copied),
           f"idiom_level_{N}gram_items": len(idiom), f"idiom_level_{N}gram_detail": idiom}
    pathlib.Path(a.out).write_text(json.dumps(rep, indent=1) + "\n")
    print(f"corpus items {len(items)} vs reference items {len(refs)}: exact {len(exact)}, {N_COPY}-gram overlapping items {len(copied)} (idiom-level {N}-gram items {len(idiom)}, reported only)")
    for h in copied[:10]: print(h)
    return 0 if not (exact or copied) else 1
if __name__ == "__main__":
    sys.exit(main())
