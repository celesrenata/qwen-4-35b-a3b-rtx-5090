"""lv02_stats.py: the engine's verification-window records (golden line copied from tests/core/lv02_stats_test.cpp in the Basalt tree), the tables,
the model union, the consistency checks a job verdict uses, and the greedy-equality and overhead comparisons. Synthetic records only."""
import json
import math
import pathlib
import sys
import pytest
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "leviathan"))
import lv02_stats as ls  # noqa: E402

GOLDEN = ('{"seq":0,"t_ms":15.952,"concurrency":2,"group":0,"groups":1,"T":3,"rows_planned":4,"trimmed":1,"window_ms":12.5000,"round_ms":14.0000,'
          '"draft_ms":1.2500,"gap_ms":0.0000,"dropped":0,"slots":2,"slot":[0,3],"slot_rows":[2,1],"accepted":[1,0],"committed":[2,1],"pos":[100,7],'
          '"reading":[0,0],"graph_ms":1.5000,"layers":2,"k":2,"erows":3,"unique_sum":9,"entries_sum":12,"max":3,"idle_block_rows":3,"blob":1000,'
          '"bytes_unique":9000,"bytes_entries":12000,"hist":[7,1,1,0,0],"unique":[3,6]}')


def rec(seq, conc=2, T=4, layers=40, k=10, uniq_per_layer=30, committed=(2, 2), window_ms=10.0, gap_ms=1.0, hist=None, blob=1000, engine=True, trimmed=0):
    ent = T * k
    uniq = uniq_per_layer * layers
    hist = hist or [uniq // 2, uniq // 4, uniq // 8, uniq // 8, uniq - uniq // 2 - uniq // 4 - 2 * (uniq // 8)]
    r = {"seq": seq, "t_ms": seq * 11.0, "concurrency": conc, "group": 0, "groups": 1, "T": T, "rows_planned": T + trimmed, "trimmed": trimmed,
         "window_ms": window_ms, "round_ms": window_ms + 2, "draft_ms": 1.0, "gap_ms": gap_ms, "dropped": 0, "slots": len(committed),
         "slot": list(range(len(committed))), "slot_rows": [T // len(committed)] * len(committed), "accepted": [c - 1 for c in committed],
         "committed": list(committed), "pos": [100] * len(committed), "reading": [0] * len(committed)}
    if engine:
        r.update({"graph_ms": 8.0, "layers": layers, "k": k, "erows": T, "unique_sum": uniq, "entries_sum": ent * layers, "max": 5,
                  "idle_block_rows": layers * ent - uniq, "blob": blob, "bytes_unique": uniq * blob, "bytes_entries": ent * layers * blob,
                  "hist": hist, "unique": [uniq_per_layer] * layers})
    else:
        r["layers"] = 0
    return r


def write(tmp_path, recs, name="s.jsonl"):
    p = tmp_path / name
    p.write_text("\n".join(json.dumps(r) for r in recs) + "\n")
    return p


def test_golden_line_parses_and_passes_the_invariants():
    r = json.loads(GOLDEN)
    assert r["erows"] == 3 and r["slot_rows"] == [2, 1] and sum(r["hist"]) == r["unique_sum"]
    assert all(ok for ok, _ in ls.check([r], 1, 1.0, [2]))


def test_model_union_matches_the_closed_form():
    assert ls.model_union(1, 10, 256) == pytest.approx(10.0)
    assert ls.model_union(8, 10, 256) == pytest.approx(256 * (1 - (1 - 10 / 256) ** 8))
    assert ls.model_union(0, 10, 256) == 0.0


def test_aggregate_numbers():
    recs = [rec(i, conc=2, T=4, uniq_per_layer=20, committed=(2, 3), window_ms=10.0, gap_ms=2.0) for i in range(5)]
    a = ls.aggregate(recs, 256)
    assert a["windows"] == 5 and a["engine_windows"] == 5
    assert a["rows_per_expert"] == pytest.approx(40 / 20)           # 4 rows x 10 picks over 20 unique experts
    assert a["union_per_layer"] == pytest.approx(20.0)
    assert a["model_union_per_layer"] == pytest.approx(ls.model_union(4, 10, 256), abs=0.01)
    assert a["union_vs_model"] == pytest.approx(20 / ls.model_union(4, 10, 256), abs=0.001)
    assert a["idle_block_share"] == pytest.approx(1 - 20 / 40)
    assert a["bytes_unique_over_entries"] == pytest.approx(0.5)
    assert a["committed_per_window"] == 5.0
    assert a["gap_share"] == pytest.approx(2 / 12, abs=1e-4)
    assert a["committed_per_window_ms"] == pytest.approx(0.5)
    assert a["unique_mb_per_committed_token"] == pytest.approx(20 * 40 * 1000 / 1e6 / 5, abs=1e-3)
    assert sum(a["hist_share"].values()) == pytest.approx(1.0, abs=0.01)


def test_windows_without_engine_counts_are_counted_but_not_in_the_expert_columns():
    recs = [rec(0), rec(1, engine=False), rec(2, engine=False, trimmed=2)]
    a = ls.aggregate(recs, 256)
    assert a["windows"] == 3 and a["engine_windows"] == 1
    assert a["trimmed_share"] == pytest.approx(2 / (4 + 4 + 6), abs=1e-4)
    assert a["union_per_layer"] == pytest.approx(30.0)


def test_summarize_groups_by_concurrency_and_rows():
    recs = [rec(0, conc=1, T=9, committed=(4,)), rec(1, conc=1, T=9, committed=(2,)), rec(2, conc=6, T=30, committed=(2,) * 6)]
    s = ls.summarize(recs, 256)
    assert set(s["by_concurrency"]) == {"1", "6"}
    assert set(s["by_concurrency_rows"]) == {"1x9", "6x30"}
    assert s["by_concurrency"]["1"]["committed_per_window"] == 3.0
    assert "by concurrency x rows" in ls.render(s)


def test_check_passes_on_consistent_records(tmp_path):
    recs = [rec(i, conc=1 + i % 2) for i in range(20)]
    lines = ls.check(ls.load([write(tmp_path, recs)]), 10, 0.9, [1, 2])
    assert all(ok for ok, _ in lines), lines


@pytest.mark.parametrize("mutate,needle", [
    (lambda r: r.update(entries_sum=r["entries_sum"] - 1), "entries per layer"),
    (lambda r: r.update(hist=[0, 0, 0, 0, 0]), "histogram"),
    (lambda r: r.update(erows=r["erows"] + 1), "engine rows"),
    (lambda r: r.update(unique_sum=0), "unique <= entries"),
    (lambda r: r.update(committed=[0, 2]), "commits >= 1"),
])
def test_check_fails_when_a_counter_is_inconsistent(mutate, needle):
    recs = [rec(i) for i in range(5)]
    mutate(recs[2])
    bad = [m for ok, m in ls.check(recs, 1, 0.5, []) if not ok]
    assert bad and any(needle in m for m in bad), bad


def test_check_fails_on_too_few_windows_missing_engine_counts_and_missing_concurrency():
    recs = [rec(i, engine=False) for i in range(5)]
    bad = [m for ok, m in ls.check(recs, 10, 0.9, [6]) if not ok]
    assert len(bad) >= 3
    assert any("need 10" in m for m in bad) and any("engine counts" in m for m in bad) and any("concurrency 6" in m for m in bad)


def test_a_torn_last_line_is_an_error(tmp_path):
    p = tmp_path / "t.jsonl"
    p.write_text(json.dumps(rec(0)) + "\n" + json.dumps(rec(1))[:40])
    with pytest.raises(ValueError):
        ls.load([p])


def probe(tmp_path, name, shas, toks, loaded=True):
    cells = [{"kind": k, "conc": c, "aggregate_tok_s": v} for (k, c), v in toks.items()]
    d = {"modes": {"dflash8": {"loaded": loaded, "equivalence": {k: ({"sha": s} if s else {"error": "x"}) for k, s in shas.items()}, "cells": cells}}}
    p = tmp_path / name
    p.write_text(json.dumps(d))
    return str(p)


def test_equal_requires_the_same_hash_in_every_kind(tmp_path):
    a = probe(tmp_path, "a.json", {"text": "aa" * 32, "code": "bb" * 32}, {})
    b = probe(tmp_path, "b.json", {"text": "aa" * 32, "code": "bb" * 32}, {})
    c = probe(tmp_path, "c.json", {"text": "aa" * 32, "code": "cc" * 32}, {})
    d = probe(tmp_path, "d.json", {"text": "aa" * 32, "code": None}, {})
    assert all(ok for ok, _ in ls.equal([a, b], "dflash8"))
    assert not all(ok for ok, _ in ls.equal([a, c], "dflash8"))
    assert not all(ok for ok, _ in ls.equal([a, d], "dflash8"))   # an errored request is not equal to anything
    assert not all(ok for ok, _ in ls.equal([probe(tmp_path, "e.json", {"text": "aa" * 32}, {}, loaded=False), a], "dflash8"))


def test_overhead_is_the_median_cell_delta(tmp_path):
    off = probe(tmp_path, "off.json", {}, {("text", 1): 300.0, ("text", 6): 900.0, ("code", 1): 310.0})
    on = probe(tmp_path, "on.json", {}, {("text", 1): 297.0, ("text", 6): 891.0, ("code", 1): 310.0})
    r = ls.overhead(off, on, "dflash8")
    assert r["n"] == 3 and r["median_delta_pct"] == pytest.approx(-1.0, abs=0.01)
    assert r["cells"]["code_c1"]["delta_pct"] == 0.0


def test_cli_summarize_and_check(tmp_path, capsys):
    p = write(tmp_path, [rec(i) for i in range(12)])
    out = tmp_path / "s.json"
    assert ls.main(["summarize", str(p), "--json", str(out)]) == 0
    assert json.loads(out.read_text())["windows"] == 12
    assert ls.main(["check", str(p), "--min-windows", "12"]) == 0
    assert ls.main(["check", str(p), "--min-windows", "13"]) == 1
