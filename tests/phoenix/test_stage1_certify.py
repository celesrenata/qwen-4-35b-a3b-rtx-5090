"""PHOENIX Stage 1 v6 end-to-end CPU certification: W3, the P cells as UNQUALIFIED measurements (window slot 3) through the real controller with the stub engine
(tests/phoenix/stage1_certify_v5.py): every step runs, the census of the launching cells, admission at the window start, and the failure-tolerance negatives
(missing prior verdict, failed cell, hanging cell). Several minutes of wall time. The v4 full-stage certification (results/phoenix/reforge/certification.json) covers the
unchanged controller, memory, authorization, over-budget and restoration negatives."""
import json
import pathlib
import sys
import pytest
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import stage1_certify as c  # noqa: E402
import stage1_certify_v6 as c5  # noqa: E402
@pytest.fixture(scope="module")
def doc(tmp_path_factory):
    out = tmp_path_factory.mktemp("ph-cert6") / "cert.json"
    rc = c5.main(["--out", str(out)])
    return rc, json.loads(out.read_text())
def test_pass_plan_completes_with_complete_evidence(doc):
    rc, d = doc
    p = d["positive"]
    assert rc == 0 and d["all_ok"] and d["positive_ok"]
    assert p["status"] == "evidence_complete" and p["outcome"] == "completed" and p["release_ok"] is True and p["all_rc0"] and p["steps_run"] == p["steps_planned"]
    assert p["production_calls"] == [] and p["summary"]["verdict"] == "pass"
def test_census_counts_every_cell(doc):
    _, d = doc
    p = d["positive"]
    frozen = c.load_frozen()
    assert sorted(p["measured"]) == sorted(p["launching"]) and sorted(p["launching"]) == sorted(c.sc.UNQUALIFIED_RUN)
    plan_cells = {x["id"] for x in c.sc.load_plan()["cells"] if not x["id"].startswith("M-") and x["id"] != "P-07"}
    accounted = set(p["launching"]) | set(c.sc.PRIOR_DONE) | set(frozen["phoenix"]["dependency_failed"]) | set(frozen["phoenix"]["blocked"])
    assert accounted == plan_cells
    assert all(q == "UNQUALIFIED" for q in p["qualification"].values()) and not any(p["verdicts"].get(k) == "pass" for k in c.sc.UNQUALIFIED_RUN)
def test_admission_and_negatives(doc):
    _, d = doc
    assert d["admission_ok"] and all(a["restoration_reserve_s"] == 210 and a["slack_s"] >= 30 for a in d["admission_at_start"])
    assert d["negatives_all_caught"] and len(d["negatives"]) == 3
def test_static_contracts_of_the_frozen_manifest():
    assert c.contracts(c.load_frozen()) == []
