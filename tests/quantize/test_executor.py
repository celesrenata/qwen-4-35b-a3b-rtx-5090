"""Authorization-gated executor: ordering, scoping, single use, drift, boundaries, measurements, failure handling."""
import json
import pathlib
import sys

import pytest

from foxfire_quantize import executor as xe
from foxfire_quantize import experiments as ex
from foxfire_quantize import ledger

PY = sys.executable


def spec(tmp_path, eid="exp-a", backend="gpu", script=None, outputs=None, **kw):
    out = outputs if outputs is not None else [str(tmp_path / f"{eid}.out")]
    code = script or (
        "import os,sys,json;"
        f"open({out[0]!r},'w').write('x');"
        "print('FOXFIRE_MEASURE '+json.dumps({'cuda':os.environ.get('CUDA_VISIBLE_DEVICES'),'v':1}))")
    s = {"id": eid, "backend": backend, "authorization_step": f"gpu:{eid}",
         "commands": [{"id": "c1", "argv": [PY, "-c", code], "cwd": str(tmp_path), "outputs": out, "timeout_s": 60}],
         "budgets": {"host_memory_gib": 1}, "acceptance": ["marker written"]}
    s.update(kw)
    return s


def authorize(s, ledger_path, root=None):
    plan = xe.freeze(s, root=root or pathlib.Path("."))
    return ledger.record_authorization(s["authorization_step"], "tester", ledger_path=ledger_path,
                                       experiment_id=s["id"], plan_sha256=plan.plan_sha256), plan


# ------------------------------------------------------------------ CPU
def test_cpu_run_hides_gpus_records_measurements_and_artifact_identity(tmp_path):
    s = spec(tmp_path, backend="cpu")
    rec = xe.execute_cpu(s, run_dir=tmp_path / "run", ledger_path=tmp_path / "l.md")
    assert rec["outcome"] == "completed"
    assert rec["measurements"] == [{"cuda": "", "v": 1}]
    art = rec["artifacts"][str(tmp_path / "exp-a.out")]
    assert art["kind"] == "file" and art["bytes"] == 1 and len(art["sha256"]) == 64
    assert json.loads((tmp_path / "run" / "plan.json").read_text())["plan_sha256"] == rec["plan_sha256"]
    assert any(e["kind"] == "run" for e in ledger.read_entries(tmp_path / "l.md"))


def test_cpu_entry_refuses_a_gpu_spec_and_a_gpu_exposing_cpu_plan(tmp_path):
    with pytest.raises(xe.PlanError):
        xe.execute_cpu(spec(tmp_path, backend="gpu"), run_dir=tmp_path / "r", ledger_path=tmp_path / "l.md")
    s = spec(tmp_path, backend="cpu")
    s["commands"][0]["env"] = {"CUDA_VISIBLE_DEVICES": "0"}
    with pytest.raises(xe.PlanError, match="CPU plan may not expose a GPU"):
        xe.execute_cpu(s, run_dir=tmp_path / "r", ledger_path=tmp_path / "l.md")


@pytest.mark.parametrize("argv", [["ssh", "esnixi", "true"], [PY, "-c", "print('esnixi')"], ["rsync", "a", "b"], [PY, "-c", "x", "git push"]])
def test_forbidden_targets_and_remote_launchers_fail_preflight(tmp_path, argv):
    s = spec(tmp_path, backend="cpu")
    s["commands"][0]["argv"] = argv
    with pytest.raises(xe.PlanError):
        xe.execute_cpu(s, run_dir=tmp_path / "r", ledger_path=tmp_path / "l.md")
    assert not (tmp_path / "r").exists()


def test_existing_output_is_never_overwritten(tmp_path):
    s = spec(tmp_path, backend="cpu")
    pathlib.Path(s["commands"][0]["outputs"][0]).write_text("keep")
    with pytest.raises(xe.PlanError, match="already exists"):
        xe.execute_cpu(s, run_dir=tmp_path / "r", ledger_path=tmp_path / "l.md")
    assert pathlib.Path(s["commands"][0]["outputs"][0]).read_text() == "keep"


def test_write_prefix_boundary(tmp_path):
    s = spec(tmp_path, backend="cpu", write_prefixes=[str(tmp_path / "allowed")])
    with pytest.raises(xe.PlanError, match="outside the declared write_prefixes"):
        xe.execute_cpu(s, run_dir=tmp_path / "r", ledger_path=tmp_path / "l.md")


def test_failure_stops_later_commands_and_runs_rollback(tmp_path):
    marker = tmp_path / "rolled_back"
    s = spec(tmp_path, backend="cpu", script="import sys; sys.exit(3)")
    s["commands"].append({"id": "c2", "argv": [PY, "-c", f"open({str(tmp_path / 'never')!r},'w')"], "cwd": str(tmp_path)})
    s["rollback_commands"] = [{"id": "rb", "argv": [PY, "-c", f"open({str(marker)!r},'w')"], "cwd": str(tmp_path)}]
    rec = xe.execute_cpu(s, run_dir=tmp_path / "r", ledger_path=tmp_path / "l.md")
    assert rec["outcome"] == "failed" and [c["id"] for c in rec["commands"]] == ["c1"]
    assert marker.exists() and not (tmp_path / "never").exists() and rec["rollback"][0]["returncode"] == 0


def test_timeout_is_a_failure(tmp_path):
    s = spec(tmp_path, backend="cpu", script="import time; time.sleep(30)")
    s["commands"][0]["timeout_s"] = 1
    rec = xe.execute_cpu(s, run_dir=tmp_path / "r", ledger_path=tmp_path / "l.md")
    assert rec["outcome"] == "failed" and rec["commands"][0]["returncode"] == -9


def test_spec_without_commands_cannot_be_frozen(tmp_path):
    with pytest.raises(xe.NoFrozenCommandsError):
        xe.freeze({"id": "x", "backend": "cpu"})


# ------------------------------------------------------------------ GPU gate
def test_gpu_refused_without_authorization_before_any_effect(tmp_path):
    s = spec(tmp_path)
    with pytest.raises(ledger.AuthorizationRequiredError):
        xe.execute_gpu(s, run_dir=tmp_path / "run", ledger_path=tmp_path / "l.md")
    assert not (tmp_path / "run").exists() and not pathlib.Path(s["commands"][0]["outputs"][0]).exists()


def test_step_wide_authorization_does_not_open_the_gpu_path(tmp_path):
    s = spec(tmp_path)
    ledger.record_authorization(s["authorization_step"], "tester", ledger_path=tmp_path / "l.md")
    with pytest.raises(ledger.AuthorizationRequiredError):
        xe.execute_gpu(s, run_dir=tmp_path / "run", ledger_path=tmp_path / "l.md")
    assert not (tmp_path / "run").exists()


def test_scoped_authorization_runs_once_and_is_consumed(tmp_path):
    s = spec(tmp_path)
    authorize(s, tmp_path / "l.md")
    rec = xe.execute_gpu(s, run_dir=tmp_path / "run", ledger_path=tmp_path / "l.md")
    assert rec["outcome"] == "completed" and rec["backend"] == "gpu"
    assert any(e["kind"] == "consumption" for e in ledger.read_entries(tmp_path / "l.md"))
    s2 = spec(tmp_path, outputs=[str(tmp_path / "second.out")])           # same id and same plan shape, new output path
    with pytest.raises(ledger.AuthorizationRequiredError):
        xe.execute_gpu(s2, run_dir=tmp_path / "run2", ledger_path=tmp_path / "l.md")


def test_authorizing_one_experiment_does_not_authorize_another(tmp_path):
    a, b = spec(tmp_path, "exp-a"), spec(tmp_path, "exp-b")
    authorize(a, tmp_path / "l.md")
    with pytest.raises(ledger.AuthorizationRequiredError):
        xe.execute_gpu(b, run_dir=tmp_path / "rb", ledger_path=tmp_path / "l.md")
    b["authorization_step"] = a["authorization_step"]                     # same step name, different experiment id
    with pytest.raises(ledger.AuthorizationRequiredError):
        xe.execute_gpu(b, run_dir=tmp_path / "rb", ledger_path=tmp_path / "l.md")
    assert not (tmp_path / "rb").exists()


def test_changed_command_after_approval_is_refused(tmp_path):
    s = spec(tmp_path)
    authorize(s, tmp_path / "l.md")
    s["commands"][0]["argv"][-1] += ";pass"
    with pytest.raises(ledger.AuthorizationRequiredError, match="differs from the one authorized"):
        xe.execute_gpu(s, run_dir=tmp_path / "run", ledger_path=tmp_path / "l.md")
    assert not (tmp_path / "run").exists()


def test_changed_input_file_after_approval_is_refused(tmp_path):
    f = tmp_path / "input.bin"
    f.write_bytes(b"one")
    s = spec(tmp_path, inputs=[{"kind": "file", "path": str(f)}])
    plan = xe.freeze(s, root=tmp_path)
    ledger.record_authorization(s["authorization_step"], "tester", ledger_path=tmp_path / "l.md", experiment_id=s["id"], plan_sha256=plan.plan_sha256)
    f.write_bytes(b"two")
    with pytest.raises(ledger.AuthorizationRequiredError):
        xe.execute_gpu(s, run_dir=tmp_path / "run", ledger_path=tmp_path / "l.md", root=tmp_path)


def test_gpu_failure_consumes_authorization_and_rolls_back(tmp_path):
    s = spec(tmp_path, script="import sys; sys.exit(5)")
    s["rollback_commands"] = [{"id": "rb", "argv": [PY, "-c", f"open({str(tmp_path / 'rb.done')!r},'w')"], "cwd": str(tmp_path)}]
    authorize(s, tmp_path / "l.md")
    rec = xe.execute_gpu(s, run_dir=tmp_path / "run", ledger_path=tmp_path / "l.md")
    assert rec["outcome"] == "failed" and (tmp_path / "rb.done").exists()
    with pytest.raises(ledger.AuthorizationRequiredError):
        xe.execute_gpu(s, run_dir=tmp_path / "run2", ledger_path=tmp_path / "l.md")


def test_experiments_execute_dispatches_by_backend_and_keeps_legacy_gate(tmp_path):
    s = spec(tmp_path, backend="cpu")
    assert ex.execute(s, ledger_path=tmp_path / "l.md", run_dir=tmp_path / "r")["outcome"] == "completed"
    legacy = ex.load_spec(ex.list_specs()[0])
    with pytest.raises(ledger.AuthorizationRequiredError):
        ex.execute(legacy, ledger_path=tmp_path / "l2.md")


def test_executor_never_imports_gpu_libraries():
    import subprocess
    code = "import sys; sys.path.insert(0,'tools'); import foxfire_env; from foxfire_quantize import executor; " \
           "bad=[m for m in sys.modules if m.split('.')[0] in ('torch','cuda','cupy','pycuda','tensorrt')]; print(bad)"
    out = subprocess.run([PY, "-c", code], capture_output=True, text=True, cwd=ledger.REPO_ROOT)
    assert out.stdout.strip() == "[]", out.stderr
