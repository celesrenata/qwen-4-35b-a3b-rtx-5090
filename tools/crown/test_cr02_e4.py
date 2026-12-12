"""cr02_e4.py on synthetic result.json trees: pairing before and after --ref-override, mismatch detection, the criterion unchanged."""
import json
import pathlib
import sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import cr02_e4 as E
def names_a(s):
    return [f"a{s}", f"b{s}", f"c{s}"]
def names_b(s):
    return [f"x{s}", f"y{s}", f"z{s}"]
def tree(root, arm, seeds, names, tokens):
    d = pathlib.Path(root) / "32768" / arm
    d.mkdir(parents=True)
    items = [{"seed": s, "prompt_tokens": tokens(s), "slots": [{"name": n, "ok": True, "kind": "exact"} for n in names(s)]} for s in seeds]
    (d / "result.json").write_text(json.dumps({"items": items, "banner": ["kv=int8"], "cmd": [], "env": {}}))
    return root
def test_override_replaces_whole_seed_regardless_of_names(tmp_path):
    ref, _ = E.load([tree(tmp_path / "ref", "fp32", [0, 1, 2], names_a, lambda s: 1000 + s)], "fp32")
    ov, _ = E.load([tree(tmp_path / "ov", "fp32", [1], names_b, lambda s: 2000)], "fp32")
    new, seeds = E.override(ref, ov)
    assert seeds == [("32768", 1)]
    assert len(new) == 9 and ("32768", 1, "x1") in new and ("32768", 1, "a1") not in new and ("32768", 2, "a2") in new
def test_unpaired_seed_pairs_after_override(tmp_path):
    ref, _ = E.load([tree(tmp_path / "ref", "fp32", [0, 1, 2], names_a, lambda s: 1000 + s)], "fp32")
    cand, _ = E.load([tree(tmp_path / "cand", "cand", [0, 1, 2], lambda s: names_a(s) if s != 1 else names_b(s), lambda s: 2000 if s == 1 else 1000 + s)], "cand")
    before = E.compare(ref, cand)
    assert before["slots"] == 6 and before["prompt_token_mismatch"] == 0
    ov, _ = E.load([tree(tmp_path / "ov", "fp32", [1], names_b, lambda s: 2000)], "fp32")
    after = E.compare(E.override(ref, ov)[0], cand)
    assert after["slots"] == 9 and after["prompt_token_mismatch"] == 0
def test_mismatch_counted_when_names_coincide(tmp_path):
    ref, _ = E.load([tree(tmp_path / "ref", "fp32", [0, 1, 2], names_a, lambda s: 1000 + s)], "fp32")
    cand, _ = E.load([tree(tmp_path / "cand", "cand", [0, 1, 2], names_a, lambda s: 5000 + s)], "cand")
    assert E.compare(ref, cand)["prompt_token_mismatch"] == 9
def test_criterion_unchanged():
    ref = {("c", i, "n"): {"ok": True, "prompt_tokens": 1, "kind": "exact"} for i in range(720)}
    def cand(first_ok):
        return {k: {**v, "ok": k[1] >= first_ok} for k, v in ref.items()}
    r = E.compare(ref, cand(15))
    assert r["candidate_ok"] == 705 and r["fp32_level"] is False        # 705 but 15 against 0: p < 0.05
    ref2 = {k: {**v, "ok": k[1] % 2 == 0 or k[1] >= 30} for k, v in ref.items()}   # the reference misses 15 of its own
    r = E.compare(ref2, cand(15))
    assert r["candidate_ok"] == 705 and r["fp32_level"] is True
    assert E.compare(ref2, cand(16))["fp32_level"] is False             # 704 of 720
def test_one_sided():
    assert E.one_sided(0, 0) == 1.0 and E.one_sided(1, 0) == 0.5
