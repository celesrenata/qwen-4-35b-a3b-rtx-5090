import json, math, pathlib, subprocess, sys
SC = pathlib.Path(__file__).resolve().parents[2] / "results/r0mkv/scripts"
sys.path.insert(0, str(SC))
import compare_r0mkv as C

def write_tsv(path, rows):
    # pos tok nll ignored id:logprob...
    lines = []
    for pos, (tok, nll, top) in enumerate(rows, 1):
        lines.append("\t".join([str(pos), str(tok), str(nll), "0"] + [f"{k}:{math.log(v)}" for k, v in top.items()]))
    pathlib.Path(path).write_text("\n".join(lines) + "\n")

def test_compare_cli_end_to_end(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"; a.mkdir(); b.mkdir()
    ra = [(1, 0.4, {1: 0.7, 2: 0.2, 3: 0.1})] * 40
    rb = [(1, 0.5, {1: 0.6, 2: 0.3, 3: 0.1})] * 39 + [(1, 2.0, {1: 0.1, 2: 0.8, 3: 0.1})]
    for s in ("prose0", "prose1", "code0"):
        write_tsv(a / f"tf_{s}.tsv", ra); write_tsv(b / f"tf_{s}.tsv", rb)
    out = tmp_path / "o.json"
    subprocess.run([sys.executable, str(SC / "compare_r0mkv.py"), "--ref", str(a), "--new", str(b), "--out", str(out), "--boot", "200"], check=True, capture_output=True)
    r = json.loads(out.read_text())
    assert r["n_positions"] == 120 and set(r["categories"]) == {"prose", "python"}
    assert r["categories"]["prose"]["verdict"] != "PASS"   # 80 positions < 1000 per category
    assert r["categories"]["python"]["n_positions"] == 40 and r["kld"]["verdict"] in ("PASS", "PROVISIONAL", "FAIL")
    assert len(r["flips_ge_1nat"]) == 3 and len(r["extreme_dnll_top20"]) == 20 and r["covered_mass"]["mean"] > 0.99
    assert r["full_vocab"].startswith("not run")

def test_small_category_is_provisional():
    ci = C.ci_block({"s": [0.0] * 10}, 0.06, None, 100, 1, 10, min_pos=1000)
    assert ci["verdict"] == "PROVISIONAL"

def test_task_and_retrieval_rates(tmp_path):
    rows = [dict(test="codeedit", control=dict(score=1.0), candidate=dict(score=1.0 if i else 0.0)) for i in range(30)]
    v = tmp_path / "v.json"; v.write_text(json.dumps({"rows": rows}))
    t = C.task_rates([str(v)])["codeedit"]
    assert t["n"] == 30 and t["ref_only"] == 1 and t["newcombe_lo"] < 0
    cells = lambda ps: {"c1": {"passes": ps, "ctx": "64K", "depth": 10}}
    (tmp_path / "r.json").write_text(json.dumps(cells([True, True]))); (tmp_path / "n.json").write_text(json.dumps(cells([False, False])))
    r = C.retrieval_rates(str(tmp_path / "r.json"), str(tmp_path / "n.json"))
    assert r["regressions"] == ["c1"] and r["verdict"] == "FAIL"
    (tmp_path / "n.json").write_text(json.dumps(cells([False, True])))
    assert C.retrieval_rates(str(tmp_path / "r.json"), str(tmp_path / "n.json"))["regressions"] == []

def test_full_vocab_binary_rows(tmp_path):
    import numpy as np
    V = 600
    rng = np.random.default_rng(1)
    def rows(noise):
        out = b""
        for pos in (5, 6):
            lg = np.random.default_rng(pos).normal(size=V) * 3 + noise * np.random.default_rng(pos + 100).normal(size=V)
            lp = (lg - np.logaddexp.reduce(lg)).astype(np.float32)
            out += np.int64(pos).tobytes() + np.int32(3).tobytes() + lp.tobytes()
        return out
    a, b = tmp_path / "a", tmp_path / "b"; a.mkdir(); b.mkdir()
    (a / "fv_prose0@5.tsv").write_bytes(rows(0.0)); (b / "fv_prose0@5.tsv").write_bytes(rows(0.5))
    r = C.full_vocab(a, b, None, 100, 1, vocab=V)
    assert r["prose"]["n"] == 2 and r["prose"]["kld_full"]["mean"] > 0 and not r["prose"]["meets_200_per_category"]
    same = C.full_vocab(a, a, None, 100, 1, vocab=V)
    assert abs(same["prose"]["kld_full"]["mean"]) < 1e-9
