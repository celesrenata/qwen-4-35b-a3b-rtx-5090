"""sched_events.py: the engine's scheduler event format (golden lines copied from tests/models/qwen4exp/sched_events_test.cpp), the round folding, the
gridlock event log, the off/on control verdict and the TENSORFIRE quantities."""
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import sched_events as se  # noqa: E402

MASK_ALL = 127   # iter..kpath (expert is bit 7, off here)
GOLDEN = ('{"ev":"iter","iter":7,"window":1,"path":"batch","t_ns":1000,"t_end_ns":2500,"active":[0,1,2],"active_count":3,"scheduled":[0,1,2],'
          '"serviced":[0,2],"rows":{"0":3,"2":1},"packed_rows":4,"target_calls":1,"graph":true,"graph_key":17179869184,"graph_mode":"replay",'
          '"state_snapshot":0,"state_commit":1,"state_restore":0,"prefill_tokens":256,'
          '"sync":[{"reason":"window_result","site":"batch_execution.cpp:run_slot_segs","ns":900}]}')


def win(it, w, t0, t1, active, sched, rows, key=4 << 32, mode="replay", path="batch", commit=1, prefill=0, sync=None):
    return {"ev": "iter", "iter": it, "window": w, "path": path, "t_ns": t0, "t_end_ns": t1, "active": active, "active_count": len(active), "scheduled": sched,
            "serviced": list(rows), "rows": {str(k): v for k, v in rows.items()}, "packed_rows": sum(rows.values()), "target_calls": 1, "graph": True,
            "graph_key": key, "graph_mode": mode, "state_snapshot": 0, "state_commit": commit, "state_restore": 0, "prefill_tokens": prefill,
            "sync": sync if sync is not None else [{"reason": "window_result", "site": "x", "ns": 400}]}


def log(*ws, dropped=0):
    return [{"ev": "begin", "mask": MASK_ALL, "ring": 16384, "clock": "CLOCK_MONOTONIC"}, *ws, {"ev": "end", "dropped": dropped, "mask": MASK_ALL}]


def test_golden_line_parses_and_has_every_documented_field():
    r = json.loads(GOLDEN)
    for cat, fs in se.FIELDS.items():
        for f in fs:
            assert f in r, (cat, f)
    assert r["sync"][0]["reason"] in se.SYNC_REASONS


def test_check_accepts_a_clean_log_and_names_each_problem():
    ok = log(win(1, 0, 0, 100, [0, 1], [0, 1], {0: 3, 1: 1}))
    assert se.check(ok) == []
    assert any("end record" in e for e in se.check(ok[:-1]))
    assert any("dropped" in e for e in se.check(log(win(1, 0, 0, 100, [0], [0], {0: 1}), dropped=3)))
    bad = win(1, 0, 0, 100, [0, 1], [0, 1], {0: 3, 1: 1})
    bad["packed_rows"] = 9
    assert any("packed_rows" in e for e in se.check(log(bad)))
    gone = win(1, 0, 0, 100, [0], [0], {0: 1})
    del gone["graph_key"]
    assert any("graph_key" in e for e in se.check(log(gone)))


def test_rounds_fold_their_windows():
    recs = log(win(1, 0, 0, 100, [0, 1, 2], [0, 1, 2], {0: 3, 1: 1}), win(1, 1, 110, 180, [0, 1, 2], [0, 1, 2], {2: 2}, key=2 << 32, path="solo"))
    it = se.iterations(recs)
    assert len(it) == 1 and it[0]["windows"] == 2
    assert it[0]["packed_rows"] == 6 and it[0]["rows"] == {"0": 3, "1": 1, "2": 2} and it[0]["serviced"] == [0, 1, 2]
    assert it[0]["t_end_ns"] == 180 and it[0]["target_calls"] == 2 and it[0]["path"] == ["batch", "solo"]


def test_summary_separates_active_scheduled_and_serviced():
    recs = log(win(1, 0, 0, 100, [0, 1, 2], [1], {1: 4}, path="solo", key=4),
               win(2, 0, 200, 300, [0, 1, 2], [0, 1, 2], {0: 1, 1: 1, 2: 1}, key=3 << 32),
               win(3, 0, 400, 500, [0, 1, 2], [0, 1, 2], {0: 1, 1: 1, 2: 1}, key=3 << 32, mode="capture", prefill=64))
    s = se.summarize(recs)
    assert s["problems"] == []
    assert s["iterations"] == 3 and s["scheduled_lt_active"] == 1 and s["serviced_lt_scheduled"] == 0
    assert s["serviced_count"]["min"] == 1 and s["serviced_count"]["max"] == 3
    assert s["capture_windows"] == 1 and s["prefill_tokens"] == 64 and s["graph_fraction"] == 1.0
    assert s["sync_by_reason"]["window_result"]["count"] == 3
    assert s["path_by_rows"]["solo:rows=4:segs=1"]["windows"] == 1 and s["path_by_rows"]["batch:rows=3:segs=3"]["graph_keys"] == [3 << 32]


def test_gridlock_log_matches_the_trace_analyzers_schema():
    recs = log(win(1, 0, 0, 100, [0, 1], [0, 1], {0: 3, 1: 1}))
    g = se.to_gridlock(recs)[0]
    assert set(g) == {"iter", "t_ns", "t_end_ns", "active", "serviced", "rows", "prefill_tokens", "target_calls", "graph"}
    assert g["rows"] == {"0": 3, "1": 1} and g["graph"] is True
    import gridlock_trace as gt
    assert gt.segment.__doc__  # the analyzer's segment() reads exactly these keys: t_ns, t_end_ns
    no_rows = [{"ev": "begin", "mask": 1}, {"ev": "end", "dropped": 0}]
    with pytest.raises(ValueError):
        se.to_gridlock(no_rows)


def _run(d, tokens, hist_w, rate, props=None):
    d.mkdir()
    (d / "outputs.json").write_text(json.dumps(tokens))
    (d / "x.draft.log").write_text("".join(f"W {t} 0 0 0.0 1.0 1.0\n" for t in hist_w))
    (d / "server.stdout").write_text(f"[server] s1 done  pp=84/0c 1.0s  tg=100 {rate}t/s  ttft=1.0s  end=stop\n")
    if props is not None:
        (d / "proposals.jsonl").write_text("".join(json.dumps(p) + "\n" for p in props))


PROP = {"window": 0, "session": 0, "pos": 5, "T": 3, "source": "dflash2", "proposals": [1, 2], "target_rows": [1, 2, 9], "accepted": 2, "committed": [1, 2, 9]}


def test_control_passes_for_equal_tokens_and_throughput(tmp_path):
    _run(tmp_path / "off", {"a": "x"}, [1, 3, 3], 300.0, [PROP])
    _run(tmp_path / "on", {"a": "x"}, [1, 3, 3], 298.0, [{**PROP, "window": 77}])   # the process-local window counter differs
    v = se.control_verdict(tmp_path / "off", tmp_path / "on")
    assert v["pass"] and v["ratio"] == pytest.approx(298 / 300)


def test_control_fails_on_a_token_a_width_or_a_slowdown(tmp_path):
    _run(tmp_path / "off", {"a": "x"}, [1, 3, 3], 300.0, [PROP])
    _run(tmp_path / "tok", {"a": "y"}, [1, 3, 3], 300.0, [PROP])
    _run(tmp_path / "wid", {"a": "x"}, [1, 3, 4], 300.0, [PROP])
    _run(tmp_path / "slow", {"a": "x"}, [1, 3, 3], 250.0, [PROP])
    assert se.control_verdict(tmp_path / "off", tmp_path / "tok")["checks"]["tokens_equal"] is False
    assert se.control_verdict(tmp_path / "off", tmp_path / "wid")["checks"]["window_width_hist_equal"] is False
    v = se.control_verdict(tmp_path / "off", tmp_path / "slow")
    assert v["checks"]["throughput_within_limit"] is False and not v["pass"]


def test_perturbing_arm_is_compared_on_token_ids_only(tmp_path):
    _run(tmp_path / "off", {"a": "x"}, [1, 3], 300.0, [PROP])
    _run(tmp_path / "on", {"a": "x"}, [1, 3, 3, 3], 150.0)   # slower, other windows: allowed to differ, tokens must not
    v = se.control_verdict(tmp_path / "off", tmp_path / "on", perturbing=True)
    assert v["pass"] and set(v["checks"]) == {"tokens_equal", "same_requests"} and "no throughput claim" in v["label"]


EXPERT = {"ev": "expert", "iter": 4, "path": "batch", "rows": 3, "k": 2, "layers": 2, "segs": 2, "seg_rows": [2, 1], "entries": 6, "unique_per_layer": [4, 4],
          "unique_total": 8, "unique_mean": 4.0, "tokens_per_expert": [4, 4, 0, 0, 0], "tokens_per_expert_max": 2, "occupancy_mean": 1.5, "seg_selected_mean": [3.0, 2.0],
          "overlap_mean": 0.5, "shared_mean": 1.0, "dm": True, "cap": 128, "pad_entries": 122, "blob": 1000, "weight_bytes_unique": 8000,
          "weight_bytes_per_entry": 12000, "repeat_bytes_avoided": 4000}   # the numbers tests/models/qwen4exp/expert_stats_test.cpp works out


def test_expert_quantities_and_bandwidth():
    q = se.expert_quantities([EXPERT, EXPERT], kernel_ns=2000)
    d = q["by_shape"]["batch:rows=3:segs=2"]
    assert d["windows"] == 2 and d["unique_mean"] == 4.0 and d["overlap_mean"] == 0.5 and d["pad_entries"] == 122
    assert d["tokens_per_expert"] == [8, 8, 0, 0, 0] and d["repeat_bytes_avoided_per_window"] == 4000
    assert d["effective_gbps_if_each_unique_expert_read_once"] == 4.0
    assert "residency" in q["effective_bandwidth_note"] and "reuse" in q["effective_bandwidth_note"]
    assert se.expert_quantities([])["windows"] == 0


def test_expert_fields_join_the_gridlock_log():
    recs = log(win(4, 0, 0, 100, [0, 1], [0, 1], {0: 2, 1: 1}))
    recs.insert(2, EXPERT)
    g = se.to_gridlock(recs)[0]
    assert g["expert_union"] == 4.0 and g["routing_occupancy"] == 1.5
