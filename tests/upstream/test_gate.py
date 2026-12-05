"""Correctness gate: the defect table is consistent, and every fix-located-api-differs defect (fixing commit located, API differs on old pin, defect not reproduced) is distinguished (old pin vs fixed revision)
by a CPU test that fails on the old pin and passes on the fixed one. Needs the local upstream clone and a C++ compiler."""
import json
import pathlib
import shutil
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import upstream_gate as ug  # noqa: E402

CLONE = ug.main_clone()
needs_clone = pytest.mark.skipif(not (CLONE / ".git").exists() or not shutil.which("c++"),
                                 reason="upstream clone work/upstream/basalt or c++ compiler absent")


def test_every_defect_has_status_and_evidence():
    for d in ug.DEFECTS:
        assert d["status"] in ("fix-located-api-differs", "not-reproducible-cpu", "gpu-cell"), d["id"]
        if d["status"] == "fix-located-api-differs":
            assert d["commits"] and d["cpu_test"] in ug.CPU_TESTS, d["id"]
        else:
            assert d["cpu_test"] is None and d.get("cells"), d["id"]
    assert len({d["id"] for d in ug.DEFECTS}) == len(ug.DEFECTS)


def test_cells_cover_the_required_scenarios():
    ids = {c["id"] for c in ug.CELLS}
    assert {"seq-long-then-short", "seq-short-then-long", "six-sessions", "verify-rows-gt8", "spec-rejection", "cache-reuse",
            "cancel-slot-reuse", "long-retrieval", "eos"} <= ids
    plan = ug.cells_json()
    assert set(plan["order"]) == ids and plan["order"].index("verify-rows-gt8") > plan["order"].index("spec-rejection")
    for d in ug.DEFECTS:
        assert set(d.get("cells", [])) <= ids


def test_committed_gate_cells_equal_generated():
    p = ROOT / "results" / "wildfire" / "upstream" / "gate-cells.json"
    assert json.loads(p.read_text()) == ug.cells_json()


@needs_clone
def test_old_pin_fails_and_fixed_passes_for_every_verified_fixed_defect():
    m = ug.matrix(CLONE)
    for d in ug.DEFECTS:
        if d["status"] == "fix-located-api-differs":
            r = m[d["cpu_test"]]
            assert r["old"] in ("compile-fail", "fail"), (d["id"], r)
            assert r["fixed"] == "pass", (d["id"], r)
