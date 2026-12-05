"""Every known harness failure of Campaigns R, O, Q and F (tests/wildfire/fixtures/preflight, mapped in docs/FOXFIRE_REGRESSION_COVERAGE.md) is rejected by the
pre-freeze gate with its expected reason. Fixtures that need the authoritative encoder are skipped only when the checkpoint and pack are absent from work/."""
import json
import pathlib
import sys
import pytest
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import preflight as pf  # noqa: E402
FX = ROOT / "tests" / "wildfire" / "fixtures" / "preflight"
FIXTURES = sorted(FX.glob("*.json"))
DOC = ROOT / "docs" / "FOXFIRE_REGRESSION_COVERAGE.md"
def needs_encoder(d):
    return d["kind"] in ("workloads", "tasks") or (d["kind"] == "cells" and any(pf.cell_requests(c) for c in d["cells"]))
def errors_of(d):
    if d["kind"] == "cells":
        return pf.check_cells(d["cells"])
    if d["kind"] == "invocation":
        return pf.invocation_errors(d["invocation"])
    if d["kind"] == "restoration-helper":
        return pf.check_restoration_helper(d["text"])
    if d["kind"] == "workloads":
        return pf.check_workloads(ROOT / d["dir"])
    if d["kind"] == "tasks":
        return pf.check_tasks(d["task_ids"], d["max_context"])
    raise AssertionError(f"unknown fixture kind {d['kind']}")
@pytest.mark.parametrize("path", FIXTURES, ids=[p.stem for p in FIXTURES])
def test_the_gate_rejects_every_known_failure_with_its_reason(path):
    d = json.loads(path.read_text())
    if needs_encoder(d) and not pf.encoder_available():
        pytest.skip("authoritative encoder (work/packs, work/models) absent")
    errs = errors_of(d)
    assert errs, f"{path.stem}: the gate accepted a known failure"
    for want in d["expect"]:
        assert any(want in e for e in errs), f"{path.stem}: no error contains {want!r}: {errs}"
def test_every_fixture_is_mapped_in_the_coverage_document_and_names_its_campaign_and_source():
    text = DOC.read_text()
    for p in FIXTURES:
        d = json.loads(p.read_text())
        assert d["campaign"] in ("R", "O", "Q", "F") and d["source"] and d["failure"] and d["expect"]
        assert f"`{p.stem}`" in text, f"{p.stem} is not in {DOC.name}"
    assert {json.loads(p.read_text())["campaign"] for p in FIXTURES} >= {"O", "Q", "F"}
    assert "Campaign R" in text
@pytest.mark.skipif(not pf.encoder_available(), reason="authoritative encoder absent")
def test_the_corrected_inputs_certify():
    assert pf.main([]) == 0
