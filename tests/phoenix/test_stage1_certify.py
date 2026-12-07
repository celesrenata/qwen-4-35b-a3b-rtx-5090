"""PHOENIX Stage 1 REFORGE end-to-end CPU certification: the three regenerated plans through the real controller and launcher path with the stub engine (tests/phoenix/stage1_certify.py),
the execution census of every launching cell, admission at the window start, and the negative cases of plan.md section 4. Several minutes of wall time."""
import json
import pathlib
import sys

import pytest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import stage1_certify as c  # noqa: E402


@pytest.fixture(scope="module")
def pos(tmp_path_factory):
    t = tmp_path_factory.mktemp("ph-pos")
    pkg, rows = c.positive(t)
    yield pkg, rows
    pkg.sb.cleanup()


def test_every_window_completes_with_complete_evidence(pos):
    pkg, rows = pos
    for r in rows:
        assert r["controller_code"] == 0 and r["status"] == "evidence_complete" and r["outcome"] == "completed" and r["release_ok"] is True, r
        assert r["all_steps_rc0"] and r["steps_run"] == r["steps_planned"] and r["gate_steps_rc0"] == r["gate_steps"], r
        assert r["production_calls"] == []


def test_census_counts_every_cell_as_executed_or_blocked(pos):
    pkg, rows = pos
    ok, counts = c.certified(rows, pkg.frozen)
    assert ok, counts
    executed = set(counts["executed_ids"])
    blocked = set(counts["blocked"])
    plan_cells = {x["id"] for x in c.sc.load_plan()["cells"] if not x["id"].startswith("M-") and x["id"] != "P-07"}
    assert executed | blocked == plan_cells and not executed & blocked
    assert len(executed) == 30 and blocked == {"S1-15", "S1-20"}
    assert len(executed | {"S1-15"}) == 31                                  # the 31 executable cells: 30 executed, S1-15 explicitly blocked (S1-20 was blocked before)
    assert [len(r["measured"]) for r in rows] == [13, 9, 8]


def test_admission_at_window_start_keeps_reserve_and_margin(pos):
    pkg, _ = pos
    adm = c.admission_table(pkg)
    assert len(adm) == 6
    for a in adm:
        assert a["admitted"] and a["slack_s"] >= 30 and a["restoration_reserve_s"] == 210 and a["total_s"] == pkg.recs[a["window"]]["admission_total_s"], a
    assert [w["cap_s"] for w in pkg.frozen["windows"]] == [6100, 4900, 5700] and sum(w["cap_s"] for w in pkg.frozen["windows"]) <= 17100


def test_dflash2_serve_cells_execute_and_s1_16_is_not_claimed_qualified(pos):
    pkg, _ = pos
    g = c.window_run_root(pkg.sb, 1) / "gates"
    s102 = json.loads((g / "S1-02.verdict.json").read_text())
    s116 = json.loads((g / "S1-16.verdict.json").read_text())
    assert s102["verdict"] == "pass" and s102["measured"]["repr"]["repr_verdict"] == "pass" and s102["measured"]["repr"]["proposals"]
    assert s116["verdict"] == "recorded" and s116["qualification"]["status"] == "blocked" and s116["measured"]["repr"]["repr_verdict"] == "pass"
    p03 = json.loads((c.window_run_root(pkg.sb, 3) / "gates" / "P-03.verdict.json").read_text())
    assert set(p03["unqualified_dependencies"]) >= {"S1-15", "S1-16"}
    assert pkg.frozen["phoenix"]["cell_notes"]["S1-16"]["equivalence"] == "not_established" and pkg.frozen["phoenix"]["cell_notes"]["S1-02"]["equivalence"] == "established"


def test_static_contracts_of_the_frozen_manifest():
    assert c.contracts(c.load_frozen()) == []


@pytest.mark.parametrize("name", sorted(c.NEGATIVES))
def test_negative_case_is_caught(name, pos, tmp_path):
    pkg, _ = pos
    fn = c.NEGATIVES[name]
    out = fn(tmp_path, pkg) if name in c.NEEDS_POSITIVE else fn(tmp_path)
    assert out and all(x["ok"] for x in out), [x for x in out if not x["ok"]]
