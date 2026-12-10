"""lv02c_verdict.py: validity and decision from synthetic bench lines; the decision cannot be unconditional."""
import json, pathlib, sys
import pytest
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "leviathan"))
import lv02c_verdict as v  # noqa: E402
def line(R, kernel, us, usp=None, ok=True, rel=1e-3, sane=True, finite=1):
    return {"R": R, "kernel": kernel, "us": us, "us_prep": usp or us, "gbs": 1000.0, "rel_ref": rel, "rel_ctl": rel, "num_ok": int(ok), "ctl_sane": int(sane),
            "finite": finite, "mode": "synthetic"}
def run(tmp_path, rows, mix=None, capsys=None):
    b = tmp_path / "b.jsonl"; b.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    argv = ["report", str(b), "--out", str(tmp_path / "o")] + (["--mix", str(mix)] if mix else [])
    sys.argv = ["x"] + argv
    rc = v.main()
    return rc, json.loads((tmp_path / "o" / "decision.json").read_text())
def geoms(speed, ok=True):
    rows = []
    for R in (1, 8):
        rows += [line(R, "control_tile", 100.0), line(R, "control_dp4a", 60.0), line(R, "cand", 100.0 * speed, 100.0 * speed + 2, ok=ok)]
    return rows
def test_faster_candidate_is_integrated(tmp_path):
    rc, d = run(tmp_path, geoms(0.7))
    assert rc == 0 and d["valid"] and d["decision"]["decision"] == "integrate"
    assert d["decision"]["gain_prep"] == pytest.approx(0.28, abs=1e-6)
def test_slower_candidate_is_rejected(tmp_path):
    rc, d = run(tmp_path, geoms(1.3))
    assert rc == 0 and d["decision"]["decision"] == "reject" and d["decision"]["gain_prep"] == 0.0
def test_numerically_worse_candidate_is_not_used_even_if_fast(tmp_path):
    rc, d = run(tmp_path, geoms(0.5, ok=False))
    assert rc == 0 and d["decision"]["decision"] == "reject"
def test_gain_below_threshold_is_rejected(tmp_path):
    rc, d = run(tmp_path, geoms(0.97))
    assert d["decision"]["decision"] == "reject"
def test_missing_geometry_line_is_invalid(tmp_path):
    rows = geoms(0.7) + [line(16, "control_tile", 100.0)]
    rc, d = run(tmp_path, rows)
    assert rc == 1 and not d["valid"] and any("R=16: no line for cand" in w for w in d["why_invalid"])
def test_insane_control_is_invalid(tmp_path):
    rows = [dict(r, ctl_sane=0) for r in geoms(0.7)]
    rc, d = run(tmp_path, rows)
    assert rc == 1 and not d["valid"]
def test_nonpositive_time_is_invalid(tmp_path):
    rows = geoms(0.7); rows[1]["us"] = 0.0
    rc, d = run(tmp_path, rows)
    assert rc == 1 and not d["valid"]
def test_mix_weights_follow_windows(tmp_path):
    m = tmp_path / "s.jsonl"
    m.write_text("\n".join(json.dumps({"erows": 1}) for _ in range(9)) + "\n" + json.dumps({"erows": 8}) + "\n")
    rows = [line(1, "control_tile", 100), line(1, "cand", 50), line(8, "control_tile", 100), line(8, "cand", 200)]
    rc, d = run(tmp_path, rows, mix=m)
    assert d["decision"]["per_geometry"]["1"]["weight"] == pytest.approx(0.9)
    assert d["decision"]["gain_prep"] == pytest.approx(0.45)
def _rec(layer, nt, k=8, ne=2048, bad_id=False):
    import struct
    ids = [i % 256 for i in range(nt * k)]
    if bad_id: ids[0] = 300
    return struct.pack("<Iiiii", 0x4332564C, layer, nt, k, ne) + struct.pack(f"<{nt * k}i", *ids) + b"\0" * (4 * nt * ne)
def test_capstat_counts_and_minimums(tmp_path, capsys):
    (tmp_path / "cap-L02.bin").write_bytes(b"".join(_rec(2, r) for r in (1, 1, 2, 6, 6, 8, 12, 16, 24, 24)) * 4)
    sys.argv = ["x", "capstat", str(tmp_path), "--min-records", "40", "--min-classes", "6"]
    assert v.main() == 0
    out = json.loads(capsys.readouterr().out)
    assert out["records"] == 40 and out["by_rows"]["24"] == 8 and out["problems"] == []
    sys.argv = ["x", "capstat", str(tmp_path), "--min-records", "100"]
    assert v.main() == 1
def test_capstat_rejects_a_bad_expert_id_and_truncation(tmp_path, capsys):
    (tmp_path / "cap-L02.bin").write_bytes(_rec(2, 4, bad_id=True))
    sys.argv = ["x", "capstat", str(tmp_path), "--min-records", "1", "--min-classes", "1"]
    assert v.main() == 1 and "out of range" in capsys.readouterr().out
    (tmp_path / "cap-L02.bin").write_bytes(_rec(2, 4)[:-5])
    assert v.main() == 1

def test_dp4a_reference_is_never_a_candidate(tmp_path):
    rows = geoms(1.3)   # the candidate loses; control_dp4a at 60 us beats the control but is a reference only
    rc, d = run(tmp_path, rows)
    assert rc == 0 and d["decision"]["decision"] == "reject"
    assert all(g["best_ok"] != "control_dp4a" for g in d["decision"]["per_geometry"].values())
