"""CPU tests for foxfire_quantize.experiments (task 13.1; requirements 14.5, 15.4)."""
import copy

import pytest
from foxfire_quantize import experiments as ex
from foxfire_quantize import ledger

SPECS = ex.list_specs()


def test_all_candidate_specs_exist():
    assert len(SPECS) == 6


@pytest.mark.parametrize("path", SPECS, ids=lambda p: p.stem)
def test_dry_run_passes_on_valid_specs(path):
    rep = ex.dry_run(path)
    assert rep.ok, rep.errors
    assert any(r.startswith("pin ") for r in rep.resolved)


def test_dry_run_fails_on_unresolved_input():
    spec = ex.load_spec(SPECS[0])
    bad = copy.deepcopy(spec)
    bad["inputs"].append({"kind": "file", "path": "docs/does_not_exist.md"})
    assert any("does not resolve" in e for e in ex.dry_run(bad).errors)
    bad = copy.deepcopy(spec)
    bad["inputs"].append({"kind": "pin", "name": "Qwen/Qwen4-35B-A3B", "sha": "0" * 40})
    assert any("pin mismatch" in e for e in ex.dry_run(bad).errors)


def test_dry_run_rejects_unknown_recipe_step_and_missing_recovery():
    spec = copy.deepcopy(ex.load_spec(SPECS[0]))
    spec["steps"][3]["recipe"] = "nope"
    del spec["recovery"]
    errs = ex.dry_run(spec).errors
    assert any("unknown recipe" in e for e in errs)
    assert any(e.startswith("recovery") for e in errs)


def test_execute_refused_without_authorization(tmp_path):
    with pytest.raises(ledger.AuthorizationRequiredError):
        ex.execute(SPECS[0], ledger_path=tmp_path / "ledger.md")


def test_legacy_step_list_spec_is_refused_even_when_authorized(tmp_path):
    spec = ex.load_spec(SPECS[0])
    ledger.record_authorization(spec["authorization_step"], "test", ledger_path=tmp_path / "ledger.md")
    with pytest.raises(ex.GpuExecutionUnavailableError):
        ex.execute(spec, ledger_path=tmp_path / "ledger.md")
