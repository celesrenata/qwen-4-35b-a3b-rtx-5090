"""hc_reconcile on a synthetic nsys sqlite: a verify graph launched twice (243 nodes each), a draft graph (9 nodes), an eager kernel."""
import pathlib
import sqlite3
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import hc_reconcile as hr  # noqa: E402

NAMES = list(hr.OPS) + ["hc8_dequant_bf16_kernel", "other_kernel"]


def make_db(path, verify_reads=81, draft_launches=3, broken=False):
    con = sqlite3.connect(path)
    con.executescript("create table StringIds(id integer primary key, value text);"
                      "create table CUPTI_ACTIVITY_KIND_KERNEL(start int, end int, shortName int, correlationId int, graphId int, graphNodeId int);")
    con.executemany("insert into StringIds values (?,?)", list(enumerate(NAMES)))
    rows, corr, t = [], 100, 0
    for _ in range(2):                                     # two launches of the verify graph (graphId 7)
        corr += 1
        for read in range(verify_reads):
            for op in range(3):
                rows.append((t, t + 10 * (op + 1), op, corr, 7, read * 3 + op))
                t += 50
    for _ in range(draft_launches):                        # draft graph (graphId 9): 3 reads
        corr += 1
        for read in range(3):
            for op in range(3):
                rows.append((t, t + 5, op, corr, 9, read * 3 + op))
                t += 50
    rows.append((t, t + 1, 3, 500, None, None))            # eager dequant, not counted
    rows.append((t, t + 1, 4, 501, 7, 999))                # unrelated kernel in the graph
    if broken:
        rows.append((t, t + 10, 1, 700, 11, 0))            # a graph with one lone hc8_down
    con.executemany("insert into CUPTI_ACTIVITY_KIND_KERNEL values (?,?,?,?,?,?)", rows)
    con.commit()
    con.close()


def test_243_is_three_times_two_layers_plus_one(tmp_path):
    db = tmp_path / "t.sqlite"
    make_db(db)
    r = hr.reconcile(str(db), layers=40)
    assert r["expected_verify_kernels"] == 243 and r["formula"] == "3 x (40 x 2 + 1) = 243"
    g = r["graphs"]["7"]
    assert g["kind"] == "verify" and g["launches"] == 2 and g["kernels_per_launch"] == 243 and g["distinct_nodes"] == 243
    assert g["reads_per_launch"] == {op: 81 for op in hr.OPS}
    d = r["graphs"]["9"]
    assert d["kind"] == "draft" and d["launches"] == 3 and d["kernels_per_launch"] == 9
    assert r["total_graph_hc8_kernels"] == 2 * 243 + 3 * 9
    assert r["eager_hc8_kernels"] == {}                    # the eager dequant kernel is not an hc8 read
    assert r["problems"] == []
    assert hr.main([str(db)]) == 0


def test_mean_time_per_verify_launch(tmp_path):
    db = tmp_path / "t.sqlite"
    make_db(db)
    r = hr.reconcile(str(db))
    assert abs(r["mean_hc8_ms_per_verify_launch"] - 81 * (10 + 20 + 30) / 1e6) < 1e-12      # kernel time only


def test_layer_count_mismatch_and_broken_graph_fail(tmp_path):
    db = tmp_path / "t.sqlite"
    make_db(db)
    assert hr.main([str(db), "--layers", "30"]) == 1          # 243 nodes are no longer a verify graph of 30 layers
    make_db(tmp_path / "b.sqlite", broken=True)
    assert hr.main([str(tmp_path / "b.sqlite")]) == 1
