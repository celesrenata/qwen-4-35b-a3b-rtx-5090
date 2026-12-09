import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "postint"))
import rpe_analyze as rpe  # noqa: E402


def rec(rows, hist, mx, k=8, layers=40):
    return {"ev": "expert", "path": "batch", "rows": rows, "k": k, "layers": layers, "segs": 6, "tokens_per_expert": hist, "tokens_per_expert_max": mx}


def test_no_records_is_insufficient():
    assert rpe.analyze([{"ev": "begin"}])["verdict"] == "INSUFFICIENT"


def test_not_reached_when_max_is_8():
    r = rpe.analyze([rec(24, [100, 20, 5, 1, 0], 6)] * 3, min_windows=3)
    assert r["verdict"] == "NOT_REACHED" and r["windows_over8"] == 0


def test_rare_and_reached_use_entry_share_floor():
    rows, k, layers = 48, 8, 40
    entries = rows * k * layers                       # 15360 per window
    rare = rpe.analyze([rec(rows, [100, 10, 5, 2, 2], 9)] * 2, min_windows=2)
    assert rare["verdict"] == "RARE" and rare["lower_bound_entry_share_over8"] == round(9 * 4 / (2 * entries), 4)
    big = rpe.analyze([rec(rows, [100, 10, 5, 2, 200], 20)] * 2, min_windows=2)
    assert big["verdict"] == "REACHED" and big["by_rows"]["48"]["windows_over8"] == 2


def test_too_few_windows(tmp_path):
    p = tmp_path / "e.jsonl"
    p.write_text("\n".join(json.dumps(x) for x in [rec(8, [1, 0, 0, 0, 0], 1)]) + "\n")
    assert rpe.analyze(rpe.load(p), min_windows=200)["verdict"] == "INSUFFICIENT"
