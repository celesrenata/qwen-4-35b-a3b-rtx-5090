"""Unit tests of the held-out dedup on synthetic items: exact duplicate, 13-token overlap, >20% overlap, clean item, and manifest hashing."""
import hashlib, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import dedup_heldout as D
def enc(t): return [hash(w) % 100003 for w in t.split()]          # word-level stand-in tokenizer
def words(prefix, n): return " ".join(f"{prefix}{i}" for i in range(n))
def disc_with(*texts):
    d = D.Discovery()
    for k, t in enumerate(texts): d.add("tier2", f"t{k}", parts=[enc(t)], text=t)
    return d
BASE = words("alpha", 80)
def item(t): return D.classify([enc(t)], t, disc_with(BASE))
def test_exact_duplicate_even_with_other_whitespace():
    r = item("  " + BASE.replace(" ", "\n", 3) + "\n")
    assert any(x.startswith("exact:tier2:t0") for x in r["reasons"])
def test_one_shared_13_token_window_is_dropped():
    shared = " ".join(f"alpha{i}" for i in range(10, 23))                 # exactly 13 tokens
    r = item(words("beta", 60) + " " + shared + " " + words("gamma", 60))
    assert any(x.startswith("window:tier2:") for x in r["reasons"]) and not any(x.startswith("share>20%") for x in r["reasons"])
    assert r["per_set"]["tier2"]["shared_windows"] == 1
def test_twelve_shared_tokens_is_not_a_window():
    shared = " ".join(f"alpha{i}" for i in range(10, 22))                 # 12 tokens
    assert item(words("beta", 60) + " " + shared + " " + words("gamma", 60))["reasons"] == []
def test_more_than_20_percent_is_dropped_with_share_reason():
    r = item(" ".join(f"alpha{i}" for i in range(0, 30)) + " " + words("delta", 40))
    assert any(x.startswith("share>20%") for x in r["reasons"]) and any(x.startswith("window:") for x in r["reasons"])
def test_clean_item_is_kept_and_counts_are_zero():
    r = item(words("omega", 90))
    assert r["reasons"] == [] and r["per_set"]["tier2"]["shared_windows"] == 0 and r["per_set"]["tier2"]["windows"] == 78
def test_run_splits_kept_and_dropped_and_manifest_hash_is_canonical(tmp_path):
    f1, f2 = tmp_path / "a.txt", tmp_path / "b.txt"; f1.write_text(BASE); f2.write_text(words("omega", 90))
    items = [dict(id="x1", kind="likelihood", group="g", path=f1, text=BASE), dict(id="x2", kind="likelihood", group="g", path=f2, text=words("omega", 90))]
    rows, kept, dropped = D.run(items, enc, disc_with(BASE))
    assert [r["id"] for r in kept] == ["x2"] and [r["id"] for r in dropped] == ["x1"] and dropped[0]["reasons"]
    m = dict(version=1, items=rows); m["manifest_sha256"] = hashlib.sha256(D.canonical(m).encode()).hexdigest()
    m2 = json.loads(json.dumps(m)); assert hashlib.sha256(D.canonical(m2).encode()).hexdigest() == m["manifest_sha256"]
    m2["items"][0]["tokens"] += 1; assert hashlib.sha256(D.canonical(m2).encode()).hexdigest() != m["manifest_sha256"]
def test_shorter_than_a_window_has_no_windows_and_is_clean():
    assert D.classify([enc("one two three")], "one two three", disc_with(BASE))["reasons"] == []

def test_windows_never_span_two_parts():
    a, b = words("alpha", 80), words("omega", 80)
    d = D.Discovery(); d.add("tier2", "t", parts=[enc(a), enc(b)], text=a + "\n" + b)
    spanning = " ".join(a.split()[-6:] + b.split()[:7])                   # 13 tokens that exist only across the boundary of the two parts
    assert D.classify([enc(spanning)], spanning, d)["reasons"] == []
