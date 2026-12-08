"""Parallel GRIDLOCK analyzer parity (synthetic fixtures and the real Campaign G traces) and the critical-path interval classes. No GPU, no Nsight binary.
The real-trace tests are skipped with an explicit reason when the sqlite is not present, never passed silently."""
import json
import pathlib
import sqlite3
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
sys.path.insert(0, str(ROOT / "tools" / "wildfire" / "nsight"))
import gridlock_critical_path as cp  # noqa: E402
import gridlock_trace as gt  # noqa: E402
import parse_nsys as pn  # noqa: E402
import profiling_plan as pp  # noqa: E402
FX = ROOT / "tests" / "wildfire" / "fixtures" / "gridlock"
CASES = ("batched", "per-session", "prefill-blocking", "graph-lost")
G = ROOT / "results" / "campaign-g-cg-w1-r1"
REAL = {"s0": (G / "raw/cg-w1-r1/gl-trace-s0-up/gl-trace-s0-up.sqlite", G / "analysis/trace-s0.json"),
        "mtp2": (G / "raw/cg-w1-r1/gl-trace-mtp2-up/gl-trace-mtp2-up.sqlite", G / "analysis/trace-mtp2.json")}
def dumps(d):
    return json.dumps(d, sort_keys=True)
def build(tmp_path, case):
    spec = json.loads((FX / f"{case}.json").read_text())
    db, ev = tmp_path / f"{case}.sqlite", tmp_path / f"{case}.jsonl"
    gt.synth(spec, db, ev)
    return spec, db, gt.load_events(ev)
# ---------------------------------------------------------------- parity of the parallel analyzer with the serial one
@pytest.mark.parametrize("case", CASES)
@pytest.mark.parametrize("use_events", (True, False))
def test_parallel_equals_serial_for_one_shard_and_many(tmp_path, case, use_events):
    spec, db, ev = build(tmp_path, case)
    ev = ev if use_events else None
    ser = dumps(gt.analyze(pn.load(str(db)), ev, active=6, layers=spec["layers"]))
    for workers, shard in ((1, 1000), (2, 1), (3, 2)):
        assert dumps(gt.analyze_parallel(db, ev, 6, spec["layers"], 200.0, workers, shard, tmp_path / "idx")) == ser
def test_long_spans_beyond_the_index_bound_are_still_found(tmp_path):
    spec, db, ev = build(tmp_path, "batched")
    ser = dumps(gt.analyze(pn.load(str(db)), ev, layers=spec["layers"]))
    assert dumps(gt.analyze_parallel(db, ev, None, spec["layers"], 200.0, 1, 1, tmp_path / "idx", long_span_ns=1)) == ser
def test_busy_periods_match_segment_on_edge_cases():
    import numpy as np
    for rows in ([(0, 10), (10, 20), (220, 230)], [(0, 100), (5, 6), (50, 60), (100_000, 100_001)], [(5, 5), (7, 9)], [(0, 1), (200_001, 200_002)]):
        tr = pn.Trace(kernels=[pn.Kernel("k", s, e, 1) for s, e in rows])
        want = gt.segment(tr, 200_000)
        s, e, busy, ksum = gt.busy_periods(np.array([r[0] for r in rows]), np.array([r[1] for r in rows]), 200_000)
        assert [(int(a), int(b)) for a, b in zip(s, e)] == [(a, b) for a, b, _ in want]
        assert busy == pn.union_ns((k.start, k.end) for k in tr.kernels) and ksum == sum(k.dur for k in tr.kernels)
def test_index_copy_is_under_tmp_only_and_leaves_the_source_untouched(tmp_path):
    _, db, _ = build(tmp_path, "batched")
    before = (db.stat().st_size, db.stat().st_mtime_ns, db.read_bytes())
    out = gt.index_copy(db, tmp_path / "idx")
    assert out != db and (db.stat().st_size, db.stat().st_mtime_ns, db.read_bytes()) == before
    assert gt.index_copy(db, tmp_path / "idx") == out
    assert any("idx_" in r[0] for r in sqlite3.connect(out).execute("select name from sqlite_master where type='index'"))
    with pytest.raises(ValueError):
        gt.index_copy(db, pathlib.Path("/usr/not-allowed"))  # outside every tmp root; ROOT/results is allowed when the checkout itself lives under /tmp
    assert not any("idx_" in r[0] for r in sqlite3.connect(db).execute("select name from sqlite_master where type='index'"))
@pytest.fixture(scope="module")
def idx_dir():
    import tempfile
    return pathlib.Path(tempfile.gettempdir()) / "gridlock-index"
@pytest.mark.parametrize("arm", ("s0", "mtp2"))
def test_real_campaign_g_trace_matches_the_recorded_analysis(arm, idx_dir):
    db, rec = REAL[arm]
    if not db.is_file() or not rec.is_file():
        pytest.skip(f"Campaign G trace not present: {db}")
    want = json.loads(rec.read_text())
    got = gt.analyze_parallel(db, None, 6, 40, 200.0, 16, 8, idx_dir)
    assert dumps(got) == dumps(want)             # the whole document, every iteration, bit for bit
    n = {"s0": 5123, "mtp2": 1707}[arm]
    assert got["n_iterations"] == n and got["candidates"]["lost_cuda_graph_eligibility"]["evidence"] == 1.0
    assert round(got["candidates"]["host_sync"]["evidence"], 3) == {"s0": 0.295, "mtp2": 0.720}[arm]
    assert round(got["candidates"]["other"]["evidence"], 3) == {"s0": 0.017, "mtp2": 0.012}[arm]
def test_real_mtp2_headline_figures_and_shard_independence(idx_dir):
    db, _ = REAL["mtp2"]
    if not db.is_file():
        pytest.skip(f"Campaign G trace not present: {db}")
    one = gt.analyze_parallel(db, None, 6, 40, 200.0, 4, 200, idx_dir)
    many = gt.analyze_parallel(db, None, 6, 40, 200.0, 16, 3, idx_dir)
    assert dumps(one) == dumps(many)
    assert (one["n_iterations"], one["gpu_busy_union_ms"], one["kernel_sum_ms"], one["median_iteration_ms"]) == (1707, 4070.333859, 5826.364783, 3.503678)
# ---------------------------------------------------------------- critical-path interval classes
NAMES = ["cudaLaunchKernel", "cudaStreamSynchronize", "cudaMemcpy", "cudaMemcpyAsync"]
def trace_db(tmp_path, kernels, syncs=(), launches=(), d2h=(), name="t"):
    """kernels: (start, end, stream, launch_start); syncs: (start, end, nameId); launches: runtime launch starts; d2h: copy starts."""
    db = tmp_path / f"{name}.sqlite"
    con = sqlite3.connect(db)
    con.executescript("""create table StringIds(id integer primary key, value text);
    create table CUPTI_ACTIVITY_KIND_RUNTIME(start int, end int, nameId int, correlationId int);
    create table CUPTI_ACTIVITY_KIND_KERNEL(start int, end int, deviceId int, streamId int, demangledName int, shortName int, correlationId int, graphId int);
    create table CUPTI_ACTIVITY_KIND_MEMCPY(start int, end int, bytes int, copyKind int, streamId int, srcKind int);
    create table SYNCHRONIZATION(start int, end int, syncType int);""")
    con.executemany("insert into StringIds values (?,?)", list(enumerate(NAMES + ["k"])))
    for i, (s, e, strm, ls) in enumerate(kernels, 1):
        con.execute("insert into CUPTI_ACTIVITY_KIND_KERNEL values (?,?,0,?,4,4,?,0)", (s, e, strm, i))
        if ls is not None:
            con.execute("insert into CUPTI_ACTIVITY_KIND_RUNTIME values (?,?,0,?)", (ls, ls + 5, i))
    for s, e, nm in syncs:
        con.execute("insert into CUPTI_ACTIVITY_KIND_RUNTIME values (?,?,?,0)", (s, e, nm))
    for s in launches:
        con.execute("insert into CUPTI_ACTIVITY_KIND_RUNTIME values (?,?,0,0)", (s, s + 5))
    for s in d2h:
        con.execute("insert into CUPTI_ACTIVITY_KIND_MEMCPY values (?,?,64,2,7,0)", (s, s + 5))
    con.commit()
    con.close()
    return db
def run(db, t1, lag_us=0.05):
    ev = [{"iter": 0, "t_ns": 0, "t_end_ns": t1}]
    return cp.analyze(pn.load(str(db)), ev, lag_us=lag_us)
def ns(doc, k):
    return doc["classes"][k]["ns"]
def test_sync_fully_overlapped_by_a_kernel_has_overlap_one_and_no_extension(tmp_path):
    d = run(trace_db(tmp_path, [(0, 1000, 1, 0)], syncs=[(100, 900, 1)]), 1000)
    assert ns(d, "overlap") == 800 and ns(d, "exposed") == 0 and ns(d, "extension_upper") == 0 and ns(d, "extension_lower") == 0
    assert d["sync_overlap_fraction"] == 1.0 and d["verdict"] == "no_removal_recommended"
def test_sync_on_an_idle_gpu_extends_by_the_idle_length(tmp_path):
    db = trace_db(tmp_path, [(0, 100, 1, 0), (400, 500, 1, 400)], syncs=[(100, 400, 1)])
    d = run(db, 500)
    assert ns(d, "exposed") == 300 and ns(d, "overlap") == 0 and ns(d, "extension_upper") == 300
    assert ns(d, "blocked") == 300 and ns(d, "dependency") == 0 and ns(d, "extension_lower") == 300
def test_two_overlapping_sync_spans_are_not_summed(tmp_path):
    d = run(trace_db(tmp_path, [(0, 1000, 1, 0)], syncs=[(100, 500, 1), (300, 700, 1)]), 1000)
    assert d["sync_union_ns"] == 600 and ns(d, "overlap") == 600 and d["sync_spans"] == 2
    assert d["by_call"]["cudaStreamSynchronize"]["union_ns"] == 600
def test_a_d2h_copy_after_the_sync_makes_it_a_dependency_wait_not_blocked_work(tmp_path):
    db = trace_db(tmp_path, [(0, 100, 1, 0), (400, 500, 1, 400)], syncs=[(100, 400, 1)], d2h=[410])
    d = run(db, 500, lag_us=0.05)
    assert ns(d, "dependency") == 300 and ns(d, "blocked") == 0 and ns(d, "exposed") == 300
def test_a_same_stream_consumer_launch_is_a_dependency(tmp_path):
    db = trace_db(tmp_path, [(0, 150, 1, 0), (400, 500, 1, 420)], syncs=[(100, 400, 1)])
    d = run(db, 500)
    assert ns(d, "dependency") == 300 and ns(d, "blocked") == 0
def test_host_scheduling_gap_needs_a_launch_after_the_gpu_went_idle(tmp_path):
    late = run(trace_db(tmp_path, [(0, 100, 1, 0), (300, 400, 1, 250)], name="late"), 400)
    early = run(trace_db(tmp_path, [(0, 100, 1, 0), (300, 400, 1, 50)], name="early"), 400)
    assert ns(late, "host_scheduling") == 200 and ns(late, "extension_upper") == 200 and ns(late, "extension_lower") == 200
    assert ns(early, "host_scheduling") == 0
def test_synchronous_memcpy_counts_as_sync_and_async_does_not(tmp_path):
    d = run(trace_db(tmp_path, [(0, 1000, 1, 0)], syncs=[(100, 200, 2), (300, 400, 3)]), 1000)
    assert d["sync_union_ns"] == 100 and set(d["by_call"]) == {"cudaMemcpy"}
@pytest.mark.parametrize("case", ("batched", "per-session"))
def test_critical_path_parallel_equals_serial_and_classes_are_bounded(tmp_path, case):
    spec = json.loads((FX / f"{case}.json").read_text())
    spec["iterations"] = [dict(i, sync_ns=20_000, idle_ns=40_000) for i in spec["iterations"]]
    db, evp = tmp_path / "t.sqlite", tmp_path / "e.jsonl"
    gt.synth(spec, db, evp)
    ser = dumps(cp.analyze(pn.load(str(db)), None))
    for workers, shard in ((1, 1000), (2, 1), (2, 4)):
        assert dumps(cp.analyze_parallel(db, None, workers=workers, shard_iterations=shard, index_dir=tmp_path / "idx")) == ser
    d = json.loads(ser)
    c = d["classes"]
    assert c["overlap"]["share"] + c["exposed"]["share"] + c["host_scheduling"]["share"] <= 1.0 + 1e-12
    assert c["blocked"]["ns"] <= c["exposed"]["ns"] and c["overlap"]["ns"] + c["exposed"]["ns"] == d["sync_union_ns"]
    assert d["label"] == "diagnostic_only" and d["verdict"] == "no_removal_recommended"
def test_cli_refuses_a_quantitative_label_without_clean_shutdown_evidence(tmp_path):
    db = trace_db(tmp_path, [(0, 100, 1, 0)])
    assert cp.main(["--sqlite", str(db), "--label", "quantitative", "--index-dir", str(tmp_path / "i"), "--workers", "1"]) == 2
    cell = tmp_path / "cell"
    cell.mkdir()
    (cell / "server.stdout").write_text("[server] stopped\n")
    (cell / "report.json").write_text(json.dumps({"server_stop": {"returncode": -9, "killed_after_grace": True}}))
    assert cp.main(["--sqlite", str(db), "--cell", str(cell), "--label", "quantitative", "--unprofiled-tok-s", "10", "--profiled-tok-s", "9", "--index-dir", str(tmp_path / "i")]) == 2
    (cell / "report.json").write_text(json.dumps({"server_stop": {"returncode": 0, "killed_after_grace": False}}))
    out = tmp_path / "o.json"
    assert cp.main(["--sqlite", str(db), "--cell", str(cell), "--label", "quantitative", "--unprofiled-tok-s", "10", "--profiled-tok-s", "9", "--index-dir", str(tmp_path / "i"),
                    "--workers", "1", "--json", str(out), "--markdown", str(tmp_path / "o.md")]) == 0
    assert json.loads(out.read_text())["label"] == "quantitative" and pp.QUANTITATIVE in (tmp_path / "o.md").read_text()
@pytest.mark.parametrize("arm", ("s0", "mtp2"))
def test_real_traces_critical_path_classes_are_bounded(arm, idx_dir):
    db, _ = REAL[arm]
    if not db.is_file():
        pytest.skip(f"Campaign G trace not present: {db}")
    d = cp.analyze_parallel(db, None, workers=16, shard_iterations=8, index_dir=idx_dir, label=pp.evidence_label(db.parent, None, None))
    c = d["classes"]
    assert c["overlap"]["share"] + c["exposed"]["share"] + c["host_scheduling"]["share"] <= 1.0
    assert d["label"] == "diagnostic_only" and d["verdict"] == "no_removal_recommended" and d["n_iterations"] == {"s0": 5123, "mtp2": 1707}[arm]
