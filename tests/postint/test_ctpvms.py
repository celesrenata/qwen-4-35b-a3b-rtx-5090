import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "postint"))
import ctpvms  # noqa: E402


def test_metrics():
    ev = [{"ev": "begin"}, {"ev": "iter", "t_ns": 0, "t_end_ns": 2_000_000, "packed_rows": 8, "graph_mode": "capture"},
          {"ev": "iter", "t_ns": 5_000_000, "t_end_ns": 7_000_000, "packed_rows": 4, "graph_mode": "replay"}, {"ev": "end"}]
    pr = [{"T": 5, "accepted": 3, "committed": [1, 2, 3, 4]}, {"T": 1, "accepted": 0, "committed": [9]}, {"T": 3, "accepted": 0, "committed": [7]}]
    r = ctpvms.compute(ev, pr)
    assert r["verify_ms"] == 4.0 and r["committed_tokens"] == 6 and r["committed_per_verify_ms"] == 1.5
    assert r["drafted"] == 6 and r["accepted"] == 3 and r["acceptance"] == 0.5 and r["capture_windows"] == 1 and r["mean_rows"] == 6.0


def test_empty():
    assert ctpvms.compute([], [])["committed_per_verify_ms"] is None
