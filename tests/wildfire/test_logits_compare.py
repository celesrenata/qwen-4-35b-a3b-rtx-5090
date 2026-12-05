"""FIREBREAK logits_compare.py on small synthetic --diag-logits files (CPU; n_vocab 64 in place of 248320) and the F-07 task subset."""
import json
import pathlib
import sqlite3
import sys
import numpy as np
import pytest
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import logits_compare as lc  # noqa: E402
import task_eval as te  # noqa: E402
V = 64
def make(rows=12, seed=3):
    rng = np.random.default_rng(seed)
    a = rng.normal(0, 1, (rows, V)).astype(np.float32)
    for i in range(rows):
        a[i, (i * 5) % V] += 8.0                          # a clear argmax per row
    return a
def write(path, arr):
    pathlib.Path(path).write_bytes(arr.astype(np.float32).tobytes())
    return path
def test_identical_files_have_zero_deltas(tmp_path):
    a = make()
    r = lc.compare_files(write(tmp_path / "a", a), write(tmp_path / "b", a), V)
    assert r["rows_compared"] == 12 and r["rows_identical"] == 12 and r["divergence"] is None
    assert r["max_abs_dnll"] == 0.0 and r["kl_max"] == pytest.approx(0.0, abs=1e-12) and r["max_abs_dlogit"] == 0.0
    assert r["verdict"] == "OK (numeric noise)"
def test_a_single_row_perturbation_is_localized(tmp_path):
    a = make()
    b = a.copy()
    b[7, 3] += 0.02                                       # a small change in one row, argmax untouched
    r = lc.compare_files(write(tmp_path / "a", a), write(tmp_path / "b", b), V)
    assert r["rows_compared"] == 12 and r["rows_identical"] == 11
    assert r["max_at_row"] == 7 or r["max_abs_dnll"] < 1e-3
    changed = [x["row"] for x in r["per_row"] if x["max_abs_dlogit"] > 0]
    assert changed == [7] and r["max_abs_dlogit"] == pytest.approx(0.02, abs=1e-6)
    assert r["verdict"] == "OK (numeric noise)"
def test_divergence_at_row_k_stops_the_comparison_at_k(tmp_path):
    a = make()
    b = a.copy()
    b[5] = a[5].copy()
    top = int(np.argmax(a[5]))
    b[5, top] -= 20.0                                     # the chosen token changes at row 5
    b[9, 1] += 5.0                                        # later rows are never reached
    r = lc.compare_files(write(tmp_path / "a", a), write(tmp_path / "b", b), V)
    assert r["rows_compared"] == 5 and r["divergence"]["row"] == 5
    assert r["divergence"]["token_a"] == top and r["divergence"]["token_b"] != top
    assert r["divergence"]["near_tie"] is False           # a 20-nat change is not a near tie
    assert all(x["row"] < 5 for x in r["per_row"])
def test_a_near_tie_divergence_is_marked_as_one(tmp_path):
    a = make()
    top = int(np.argmax(a[4]))
    a[4, 2] = a[4, top] - 0.001                          # the top two within a thousandth of a nat
    b = a.copy()
    b[4, 2] = a[4, top] + 0.001
    r = lc.compare_files(write(tmp_path / "a", a), write(tmp_path / "b", b), V)
    assert r["divergence"]["row"] == 4 and r["divergence"]["near_tie"] is True
def test_a_large_distribution_change_is_corruption(tmp_path):
    a = make()
    b = a.copy()
    a[3] = 0.0
    a[3, 9] = 3.0
    b[3] = 2.0                                            # every other token rises by 2 nats, the argmax stays 9: the token's probability collapses
    b[3, 9] = 3.0
    r = lc.compare_files(write(tmp_path / "a", a), write(tmp_path / "b", b), V)
    assert r["divergence"] is None and r["max_abs_dnll"] >= 1.0 and r["verdict"] == "CORRUPTION" and r["max_at_row"] == 3
    assert lc.main(["compare", str(tmp_path / "a"), str(tmp_path / "b"), "--n-vocab", str(V)]) == 3
def test_files_of_different_length_compare_the_common_rows(tmp_path):
    a = make(12)
    r = lc.compare_files(write(tmp_path / "a", a), write(tmp_path / "b", a[:8]), V)
    assert (r["rows_a"], r["rows_b"], r["rows_compared"]) == (12, 8, 8)
def test_a_file_that_is_not_whole_rows_is_refused(tmp_path):
    (tmp_path / "x").write_bytes(b"\0" * 10)
    assert lc.main(["compare", str(tmp_path / "x"), str(tmp_path / "x")]) == 1
    (tmp_path / "e").write_bytes(b"")
    assert lc.main(["compare", str(tmp_path / "e"), str(tmp_path / "e"), "--n-vocab", "4"]) == 1
def test_dispatch_counts_a_kernel_in_an_nsys_export(tmp_path):
    db = tmp_path / "t.sqlite"
    con = sqlite3.connect(db)
    con.execute("create table StringIds (id integer, value text)")
    con.execute("create table CUPTI_ACTIVITY_KIND_KERNEL (shortName integer, demangledName integer)")
    con.executemany("insert into StringIds values (?, ?)", [(1, "k_mid"), (2, "mkmid_a3b::k_mid<2,14,14,14,false>(MidChainArgs)"), (3, "hc_fused_kernel"), (4, "hc_fused_kernel<2,false>")])
    con.executemany("insert into CUPTI_ACTIVITY_KIND_KERNEL values (?, ?)", [(1, 2)] * 3 + [(3, 4)] * 5)
    con.commit()
    con.close()
    assert lc.kernel_launches(db, "mkmid_a3b::k_mid") == {"name": "mkmid_a3b::k_mid", "launches": 3, "kernels_total": 8, "distinct_names": ["mkmid_a3b::k_mid<2,14,14,14,false>(MidChainArgs)"]}
    assert lc.kernel_launches(db, "no_such_kernel")["launches"] == 0
def test_the_f07_task_subset_names_existing_tasks():
    doc = json.loads((ROOT / "results" / "wildfire" / "firebreak" / "f07-task-subset.json").read_text())
    tasks = {t["id"]: t["kind"] for t in te.all_tasks()}
    assert doc["task_ids"] and set(doc["task_ids"]) <= set(tasks) and len(set(doc["task_ids"])) == len(doc["task_ids"])
    assert {tasks[i] for i in doc["task_ids"]} == {"structured", "tool_call", "coding", "retrieval"}
    assert doc["by_kind"] == {k: sum(1 for i in doc["task_ids"] if tasks[i] == k) for k in doc["by_kind"]}
    assert doc["arms"] == ["s0", "mtp2"] and "24" in doc["deviation_from_plan"]
