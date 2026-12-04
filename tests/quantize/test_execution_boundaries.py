"""FIRST LIGHT gate: atomic single-use consumption, declared bookkeeping paths, one freeze per execution."""
import multiprocessing as mp
import pathlib
import sys

import pytest

from foxfire_quantize import executor as xe
from foxfire_quantize import ledger

PY = sys.executable


def _spec(tmp_path, **kw):
    out = str(tmp_path / "out" / "c1.out")
    s = {"id": "exp-b", "backend": "gpu", "authorization_step": "gpu:exp-b", "write_prefixes": [str(tmp_path / "out")],
         "commands": [{"id": "c1", "argv": [PY, "-c", f"import os; os.makedirs({str(tmp_path / 'out')!r}, exist_ok=True); open({out!r},'w').write('x')"],
                       "cwd": str(tmp_path), "outputs": [out], "timeout_s": 60}],
         "budgets": {"host_memory_gib": 1}, "acceptance": ["x"]}
    s.update(kw)
    return s


def _consume(args):
    step, eid, plan, path = args
    try:
        ledger.consume_scoped_authorization(step, eid, plan, path)
        return "won"
    except ledger.AuthorizationRequiredError:
        return "lost"


def test_concurrent_consumers_of_one_authorization_have_exactly_one_winner(tmp_path):
    lp = tmp_path / "l.md"
    ledger.record_authorization("gpu:x", "owner", ledger_path=lp, experiment_id="x", plan_sha256="p" * 64)
    with mp.get_context("fork").Pool(8) as pool:
        res = pool.map(_consume, [("gpu:x", "x", "p" * 64, str(lp))] * 16)
    assert res.count("won") == 1 and res.count("lost") == 15
    assert sum(e["kind"] == "consumption" for e in ledger.read_entries(lp)) == 1


def test_consumption_is_only_for_the_exact_plan(tmp_path):
    lp = tmp_path / "l.md"
    ledger.record_authorization("gpu:x", "owner", ledger_path=lp, experiment_id="x", plan_sha256="a" * 64)
    with pytest.raises(ledger.AuthorizationRequiredError):
        ledger.consume_scoped_authorization("gpu:x", "x", "b" * 64, lp)
    with pytest.raises(ledger.AuthorizationRequiredError):
        ledger.consume_scoped_authorization("gpu:x", "y", "a" * 64, lp)
    assert not any(e["kind"] == "consumption" for e in ledger.read_entries(lp))


def test_declared_run_dir_and_ledger_are_enforced_and_frozen(tmp_path):
    lp = tmp_path / "l.md"
    s = _spec(tmp_path, run_dir=str(tmp_path / "out" / "executor"), ledger=str(lp))
    plan = xe.freeze(s, root=tmp_path)
    assert plan.body["boundaries"]["run_dir"] == str(tmp_path / "out" / "executor")
    assert plan.body["boundaries"]["ledger"] == str(lp)
    ledger.record_authorization("gpu:exp-b", "owner", ledger_path=lp, experiment_id="exp-b", plan_sha256=plan.plan_sha256)
    with pytest.raises(xe.PlanError):            # a run directory other than the declared one
        xe.execute_gpu(s, run_dir=tmp_path / "elsewhere", ledger_path=lp, root=tmp_path)
    with pytest.raises(xe.PlanError):            # another ledger
        xe.execute_gpu(s, run_dir=tmp_path / "out" / "executor", ledger_path=tmp_path / "other.md", root=tmp_path)
    assert not any(e["kind"] == "consumption" for e in ledger.read_entries(lp))
    rec = xe.execute_gpu(s, run_dir=tmp_path / "out" / "executor", ledger_path=lp, root=tmp_path)
    assert rec["outcome"] == "completed" and (tmp_path / "out" / "executor" / "result.json").exists()


def test_run_dir_outside_write_prefixes_is_refused_in_preflight(tmp_path):
    s = _spec(tmp_path, run_dir=str(tmp_path / "not-declared"))
    with pytest.raises(xe.PlanError):
        xe.preflight(xe.freeze(s, root=tmp_path), root=tmp_path)


def test_execute_gpu_freezes_once(tmp_path, monkeypatch):
    lp = tmp_path / "l.md"
    s = _spec(tmp_path)
    plan = xe.freeze(s, root=tmp_path)
    ledger.record_authorization("gpu:exp-b", "owner", ledger_path=lp, experiment_id="exp-b", plan_sha256=plan.plan_sha256)
    calls = []
    real = xe.freeze
    monkeypatch.setattr(xe, "freeze", lambda *a, **k: calls.append(1) or real(*a, **k))
    xe.execute_gpu(s, run_dir=tmp_path / "run", ledger_path=lp, root=tmp_path)
    assert len(calls) == 1


def test_changed_input_after_authorization_is_drift(tmp_path):
    lp = tmp_path / "l.md"
    f = tmp_path / "input.txt"
    f.write_text("a")
    s = _spec(tmp_path, inputs=[{"kind": "file", "path": "input.txt"}])
    plan = xe.freeze(s, root=tmp_path)
    ledger.record_authorization("gpu:exp-b", "owner", ledger_path=lp, experiment_id="exp-b", plan_sha256=plan.plan_sha256)
    f.write_text("b")
    with pytest.raises(xe.PlanDriftError):
        xe.execute_gpu(s, run_dir=tmp_path / "run", ledger_path=lp, root=tmp_path)
    assert not (tmp_path / "run").exists()
