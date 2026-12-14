import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "postint"))
import mech_verdict as mv  # noqa: E402


def w(t0, t1, rows=6, segs=6, mode="replay", sync=()):
    return {"ev": "iter", "t_ns": t0, "t_end_ns": t1, "packed_rows": rows, "serviced": list(range(segs)), "graph_mode": mode, "sync": list(sync)}


def test_quiet_cell():
    ev = [w(i * 10_000_000, i * 10_000_000 + 9_800_000, rows=20) for i in range(100)]
    r = mv.verdict(ev, "no eviction here", {"classes": {"extension_upper": {"share": 0.01}, "blocked": {"share": 0.0}}})
    assert r["M1_exact_row_capture"]["verdict"] == "NOT_MATERIAL" and r["M2_graph_eviction"]["verdict"] == "NOT_MATERIAL"
    assert r["M3_host_sync"]["verdict"] == "NOT_MATERIAL" and r["M4_handoff"]["verdict"] == "NOT_MATERIAL"


def test_material_cell():
    ev = [w(i * 10_000_000, i * 10_000_000 + 6_000_000, rows=10 + i % 5, mode="capture" if i < 5 else "replay") for i in range(100)]
    r = mv.verdict(ev, "the device is full: the 9-row batch window's graphs are given up for the 12-row one's", {"classes": {"extension_upper": {"share": 0.09}}})
    assert r["M1_exact_row_capture"]["verdict"] == "MATERIAL" and r["M2_graph_eviction"]["eviction_lines"] == 1
    assert r["M3_host_sync"]["verdict"] == "CANDIDATE" and r["M4_handoff"]["verdict"] == "MATERIAL_LIKELY"


def test_no_speculation():
    ev = [w(i * 10_000_000, i * 10_000_000 + 5_000_000, rows=6, segs=6) for i in range(10)]
    assert mv.verdict(ev)["M4_handoff"]["verdict"] == "NO_SPECULATION_IN_CELL"
