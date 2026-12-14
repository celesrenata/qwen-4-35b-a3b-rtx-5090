#!/usr/bin/env python3
"""Builds results/revised/corpus-manifest.json: every corpus file with sha256 and size, counts per kind/category/family, and the sha256 of the
frozen scoring/authoring scripts and pre-freeze evidence (power.json, corpus-verify.json, overlap-check.json). Deterministic (sorted, no timestamps)."""
import collections, hashlib, json, pathlib
REV = pathlib.Path(__file__).resolve().parents[1]
REPO = REV.parents[1]
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    files = {str(f.relative_to(REV)): dict(sha256=sha(f), bytes=f.stat().st_size) for f in sorted((REV / "corpus").rglob("*")) if f.is_file() and "__pycache__" not in f.parts}
    coding = [json.loads(f.read_text()) for f in sorted((REV / "corpus/coding").glob("*.json"))]
    tool = [json.loads(f.read_text()) for f in sorted((REV / "corpus/toolcall").glob("*.json"))]
    idx = json.loads((REV / "corpus/likelihood-index.json").read_text())
    power = json.loads((REV / "power.json").read_text())
    pins = [REV / "scripts" / n for n in ("score_v2.py", "r0mkv_stats.py", "power.py", "verify_tasks.py", "overlap_check.py", "likelihood_index.py", "author_coding.py", "author_toolcall.py", "author_text.py", "build_manifest.py")]
    pins += [REV / "power.json", REV / "corpus-verify.json", REV / "overlap-check.json", REPO / "tests/revised/test_score_v2.py"]
    m = dict(schema=1, corpus_files=len(files), files=files,
             counts=dict(likelihood_documents=sum(1 for k in files if k.startswith("corpus/likelihood/") and not k.endswith(("provenance.json", "likelihood-index.json"))),
                         coding_tasks=len(coding), coding_by_category=dict(sorted(collections.Counter(t["category"] for t in coding).items())), coding_families=len({t["family"] for t in coding}),
                         toolcall_tasks=len(tool), toolcall_by_expected_behavior=dict(sorted(collections.Counter(t["spec"]["expected_behavior"] for t in tool).items())),
                         toolcall_by_family=dict(sorted(collections.Counter(t["family"] for t in tool).items())),
                         likelihood_index_items=len(idx["items"]), likelihood_index_categories=idx["categories"]),
             required=dict(n_coding=power["n_coding"], n_toolcall=power["n_toolcall"], coding_floor=power["design"]["floor_coding"]),
             pinned=dict(sorted((str(p.relative_to(REPO)), sha(p)) for p in pins)))
    out = REV / "corpus-manifest.json"
    out.write_text(json.dumps(m, indent=1, sort_keys=True) + "\n")
    print(m["corpus_files"], "files;", m["counts"]["coding_tasks"], "coding;", m["counts"]["toolcall_tasks"], "toolcall;", m["counts"]["likelihood_documents"], "documents")
if __name__ == "__main__":
    main()
