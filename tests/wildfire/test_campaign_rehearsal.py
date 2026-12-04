"""Rehearsal of the WILDFIRE campaign controller against the real frozen specs, with stub basalt/nsys/nvidia-smi shims (CPU only, no GPU, no production host).
Same pattern as tests/quantize/test_fl02_04_rehearsal.py: freeze, authorize in a TEMPORARY ledger, run through tools/wildfire/campaign.py, which runs
`executor.execute_gpu` per plan in its own process group. Checked: order, argv/cwd/env/interpreter, engine role per plan, output boundary, authorization matching and
single use (consumed only when the plan starts), drift, consumed authorization, deadline, timeout, memory limit, port release, SIGTERM and SIGINT, missing evidence,
failure reporting. Stub output is plumbing only: nothing here marks a model-quality field as passed."""
import hashlib
import json
import os
import pathlib
import shutil
import signal
import socket
import stat
import subprocess
import sys
import time

import pytest
import yaml

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "wildfire"))
sys.path.insert(0, str(REPO / "tests" / "quantize"))
import campaign as cp  # noqa: E402
import gen_campaign_specs as gcs  # noqa: E402
import test_fl02_04_rehearsal as fl  # noqa: E402
from foxfire_quantize import executor as xe  # noqa: E402
from foxfire_quantize import ledger  # noqa: E402

REAL_LEDGER = REPO / "docs" / "QUANTIZATION_EXECUTION_LEDGER.md"
STUB_BASALT = fl.STUB_BASALT.replace(
    'n = int(a[a.index("--max-new") + 1])',
    'import time as _t\n_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))\n'
    'if os.path.exists(_root + "/../SLEEP"): _t.sleep(120)\nif os.path.exists(_root + "/../GENFAIL"): sys.exit(5)\n'
    'n = int(a[a.index("--max-new") + 1])')
STUB_NSYS = """#!{py}
import os, sys
a = sys.argv[1:]
if a == ["--version"]:
    print("NVIDIA Nsight Systems stub"); sys.exit(0)
out = a[a.index("-o") + 1]
for e in (".nsys-rep", ".sqlite"):
    open(out + e, "w").write("stub")
i = a.index("--")
os.execv(a[i + 1], a[i + 1:])
"""
STUB_SMI = "#!/bin/sh\ncase \"$*\" in *query-compute-apps*) ;; *memory.used*) echo 0;; esac\nexit 0\n"
ALL = ["wf-06-cuda133-vs-135", "wf-07-fp4-dispatch-candidate", "wf-02-mtp-speculation", "wf-04-fl03-v2-token-parity"]


@pytest.fixture(autouse=True, scope="module")
def real_ledger_untouched():
    before = hashlib.sha256(REAL_LEDGER.read_bytes()).hexdigest()
    yield
    assert hashlib.sha256(REAL_LEDGER.read_bytes()).hexdigest() == before, "the repository ledger changed during the campaign tests"


def _exe(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    path.chmod(path.stat().st_mode | stat.S_IEXEC)


@pytest.fixture
def rig(tmp_path, monkeypatch):
    root = tmp_path / "repo"
    for d in ("tools", "pins", "results/firstlight"):
        shutil.copytree(REPO / d, root / d, ignore=shutil.ignore_patterns("__pycache__", "sm120", ".pytest_cache"))
    (root / "results/wildfire").mkdir(parents=True)
    shutil.copytree(REPO / "results/wildfire/ids", root / "results/wildfire/ids")
    shutil.copy(REPO / "results/wildfire/prompts_v2.json", root / "results/wildfire/prompts_v2.json")
    (root / "docs").mkdir()
    env, engines = {}, {}
    for role in ("control", "server", "fp4", "135"):
        eng = tmp_path / f"role-{role}" / "engine"
        _exe(eng / "bin" / "basalt", STUB_BASALT.format(py=sys.executable))
        (eng / "serve_stub.py").write_text(fl.STUB_SERVER)
        (tmp_path / f"closure-{role}.txt").write_text(f"closure of {role}\n")
        suffix = "" if role == "control" else "_" + role.upper()
        env[f"FOXFIRE_ENGINE_BIN{suffix}"] = eng / "bin" / "basalt"
        env[f"FOXFIRE_ENGINE_ROOT{suffix}"] = eng
        env[f"FOXFIRE_CLOSURE_MANIFEST{suffix}"] = tmp_path / f"closure-{role}.txt"
        engines[role] = eng
    servepy = tmp_path / "serve-python"
    _exe(servepy / "bin" / "python3", f"#!/bin/sh\nexport STUB_PY_TAG=serve-python\nexec {sys.executable} \"$@\"\n")
    nsys = tmp_path / "nsys-root"
    _exe(nsys / "bin" / "nsys", STUB_NSYS.format(py=sys.executable))
    enc = tmp_path / "checkpoint"
    enc.mkdir()
    (enc / "encoding_qwen4.py").write_text("# stub encoder\n")
    (tmp_path / "pack.basalt").write_bytes(b"pack")
    smi = tmp_path / "bin" / "nvidia-smi"
    _exe(smi, STUB_SMI)
    run_root = tmp_path / "runs" / "w1"
    run_root.mkdir(parents=True)
    env.update(FOXFIRE_PACK=tmp_path / "pack.basalt", FOXFIRE_PY=sys.executable, FOXFIRE_SERVE_PY=servepy, FOXFIRE_REPO_ROOT=root, FOXFIRE_RUN_ROOT=run_root,
               FOXFIRE_NSYS_BIN=nsys / "bin" / "nsys", FOXFIRE_NSYS_ROOT=nsys, FOXFIRE_ENCODER_DIR=enc, FL_NVIDIA_SMI=smi)
    for k, v in env.items():
        monkeypatch.setenv(k, str(v))
    manifest = gcs.build(cap_s=10 ** 6, out_dir=root / "recipes/foxfire/wildfire/campaign")
    manifest["host_frozen"] = True
    for p in manifest["plans"]:
        p["plan_sha256"] = cp.freeze_plan(p, cp.load_spec(root, p), root, os.environ).plan_sha256
        p["window"] = 1
    m_path = tmp_path / "host-frozen-plans.json"
    m_path.write_text(json.dumps(manifest))
    return {"root": root, "tmp": tmp_path, "run_root": run_root, "manifest": manifest, "m_path": m_path, "engines": engines, "env": env,
            "ledger": root / "docs" / "QUANTIZATION_EXECUTION_LEDGER.md", "marks": [tmp_path / f"role-{r}" / "server-starts.jsonl" for r in engines], "servepy": servepy}


def subset(rig, ids, windows=None):
    m = json.loads(json.dumps(rig["manifest"]))
    m["plans"] = [p for p in m["plans"] if p["experiment_id"] in ids]
    for p in m["plans"]:
        p["window"] = (windows or {}).get(p["experiment_id"], 1)
    m["plans"].sort(key=lambda p: ids.index(p["experiment_id"]))
    m["_path"] = str(rig["m_path"])
    rig["m_path"].write_text(json.dumps(m))
    return m


def authorize(rig, m, which=None):
    for p in m["plans"]:
        if which is None or p["experiment_id"] in which:
            ledger.record_authorization(p["authorization_step"], "rehearsal", ledger_path=rig["ledger"], experiment_id=p["experiment_id"], plan_sha256=p["plan_sha256"])


class FakeClock:
    def __init__(self, step=1.0, real=0.2):
        self.t, self.step, self.real = time.time(), step, real

    def clock(self):
        return self.t

    def sleep(self, _s):
        time.sleep(self.real)
        self.t += self.step


def clean_at_start(fn):
    """gpu_pids stub: no GPU app at the controller's start check (production is stopped), then fn() for the release checks."""
    calls = []
    def f(*_a, **_k):
        calls.append(1)
        return [] if len(calls) == 1 else fn()
    return f
def _q(fn):
    """GPU query stubs take the controller's bounded timeout; the tests' lambdas ignore it."""
    return lambda *_a, **_k: fn()


def runtime(**kw):
    base = dict(gpu_pids=lambda: [], gpu_mib=lambda: 100.0, port_free=lambda p: True, poll_s=0.05)
    base.update(kw)
    for k in ("gpu_pids", "gpu_mib"):
        base[k] = _q(base[k])
    if "clock" in kw and "mono" not in kw:                 # a fake clock drives both the absolute deadline and the intervals
        base["mono"] = kw["clock"]
    return cp.Runtime(**base)


def controller(rig, m, deadline=None, rt=None, window=1):
    return cp.Controller(m, window, rig["root"], rig["run_root"], rig["ledger"], deadline or time.time() + 10 ** 6, rt or runtime(),
                         environ=dict(os.environ))


def entries(rig):
    return ledger.read_entries(rig["ledger"])


def consumed(rig):
    return [e["experiment_id"] for e in entries(rig) if e.get("kind") == "consumption"]


def free(port):
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", port)) != 0


# ------------------------------------------------------------------ the happy path with the real frozen specs
def test_window_runs_the_enumerated_plans_in_order_with_exact_argv_env_and_boundary(rig, monkeypatch):
    if not (free(18190) and free(18191)):
        pytest.skip("port in use")
    m = subset(rig, ALL, windows={"wf-02-mtp-speculation": 1})
    other = [p for p in rig["manifest"]["plans"] if p["experiment_id"] not in ALL][0]["experiment_id"]
    authorize(rig, m)
    ledger.record_authorization("gpu:" + other, "rehearsal", ledger_path=rig["ledger"], experiment_id=other,
                                plan_sha256=next(p["plan_sha256"] for p in rig["manifest"]["plans"] if p["experiment_id"] == other))
    n_auth = len([e for e in entries(rig) if e["kind"] == "authorization"])
    assert cp.validate(m, 1, root=rig["root"], ledger_path=rig["ledger"]) == []
    before = {p: p.stat().st_mtime_ns for p in rig["tmp"].rglob("*") if p.is_file()}
    monkeypatch.setattr(ledger, "record_authorization", lambda *a, **k: pytest.fail("the controller called record_authorization"))
    code = controller(rig, m).run()
    result = json.loads((rig["run_root"] / "campaign-result.json").read_text())
    statuses = {r["experiment_id"]: r["status"] for r in result["plans"]}
    assert code == 0, json.dumps(result, indent=1)[:4000]
    assert list(statuses) == [p["experiment_id"] for p in m["plans"]], "plans must run in the manifest order"
    assert set(statuses.values()) == {"evidence_complete"}, statuses
    assert result["acceptance_evaluated"] is False and result["final"] is True
    assert consumed(rig) == [p["experiment_id"] for p in m["plans"]], "each authorization consumed once, in order, and only for the window's plans"
    assert other not in consumed(rig) and other not in statuses
    assert len([e for e in entries(rig) if e["kind"] == "authorization"]) == n_auth, "no authorization was recorded by the run"
    changed = {p for p in rig["tmp"].rglob("*") if p.is_file() and before.get(p) != p.stat().st_mtime_ns}
    outside = sorted(str(p) for p in changed if rig["run_root"] not in p.parents and p not in (rig["ledger"], rig["m_path"]) and p.name != "server-starts.jsonl")
    assert not outside, outside
    for p in m["plans"]:                                   # exact argv, interpreter, cwd, hermetic env, engine per role
        plan = json.loads((rig["run_root"] / f"executor-{p['experiment_id']}" / "plan.json").read_text())
        assert plan["plan_sha256"] == p["plan_sha256"] and plan["variables"]["FOXFIRE_RUN_ROOT"] == str(rig["run_root"])
        role_bin = str(rig["engines"][p["engine_role"]] / "bin" / "basalt")
        assert plan["variables"]["FOXFIRE_ENGINE_BIN"] == role_bin
        for c in plan["commands"]:
            assert c["cwd"] == str(rig["root"]) and c["hermetic"] and c["env"]["PATH"] == "/run/current-system/sw/bin"
            if c["argv"][0] == sys.executable:
                assert c["argv"][1].startswith("tools/") and (rig["root"] / c["argv"][1]).exists()
            if "serve" in c["argv"]:
                assert c["argv"][c["argv"].index("--python") + 1] == f"{rig['servepy']}/bin/python3"
        engine_cmds = [c for c in plan["commands"] if role_bin in c["argv"]]
        assert engine_cmds, p["experiment_id"]
        assert (rig["run_root"] / f"executor-{p['experiment_id']}" / "result.json").exists()
    steps06 = [r for r in json.loads((rig["run_root"] / "executor-wf-06-cuda133-vs-135" / "result.json").read_text())["commands"]]
    assert [c["id"] for c in steps06][:2] == ["version_A", "version_B"]
    plan06 = json.loads((rig["run_root"] / "executor-wf-06-cuda133-vs-135" / "plan.json").read_text())
    b_arm = [c for c in plan06["commands"] if c["id"] == "greedy_B1"][0]
    assert str(rig["engines"]["135"] / "bin" / "basalt") in b_arm["argv"], "the 13.5 arm runs the 13.5 engine"
    starts = [json.loads(x) for mk in rig["marks"] if mk.exists() for x in mk.read_text().splitlines()]
    assert starts and all(s["python"] == "serve-python" for s in starts)
    plan04 = json.loads((rig["run_root"] / "executor-wf-04-fl03-v2-token-parity" / "plan.json").read_text())
    assert plan04["commands"][0]["env"]["BASALT_QWEN4_ENCODER_DIR"] == str(rig["env"]["FOXFIRE_ENCODER_DIR"])
    assert any("serve_probe_v3.py" in a for a in plan04["commands"][0]["argv"])
    # stub output is plumbing: no quality field may read as passed
    meas = {x["step"]: x for x in json.loads((rig["run_root"] / "executor-wf-04-fl03-v2-token-parity" / "result.json").read_text())["measurements"] if "step" in x}
    assert meas["tokenize"]["all_equal"] is False
    assert "pass" not in json.dumps(result).lower().replace("passive", "")
    for eid in statuses:
        assert free(18190) and free(18191), "a server was left running after " + eid


def test_wf05_nsys_wrapper_rehearsal(rig):
    m = subset(rig, ["wf-05-nsys-stage1"])
    authorize(rig, m)
    assert controller(rig, m).run() == 0
    r = json.loads((rig["run_root"] / "campaign-result.json").read_text())["plans"][0]
    assert r["status"] == "evidence_complete", r
    assert (rig["run_root"] / "wf-05-nsys-stage1" / "nsys_decode_spec2.nsys-rep").exists()


# ------------------------------------------------------------------ negative controls
def test_drifted_input_is_refused_before_anything_runs(rig):
    m = subset(rig, ["wf-06-cuda133-vs-135"])
    authorize(rig, m)
    (rig["root"] / "tools/firstlight/fl_step.py").write_text((rig["root"] / "tools/firstlight/fl_step.py").read_text() + "\n# drift\n")
    problems = cp.validate(m, 1, root=rig["root"], ledger_path=rig["ledger"])
    assert any("drift" in x for x in problems), problems
    assert controller(rig, m).run() == 1
    r = json.loads((rig["run_root"] / "campaign-result.json").read_text())["plans"][0]
    assert r["status"] == "refused" and "differs" in r["reason"]
    assert consumed(rig) == [] and not (rig["run_root"] / "executor-wf-06-cuda133-vs-135").exists()


def test_drifted_spec_text_is_refused_by_validate(rig):
    m = subset(rig, ["wf-06-cuda133-vs-135"])
    authorize(rig, m)
    p = rig["root"] / m["plans"][0]["spec_path"]
    p.write_text(p.read_text().replace("timeout_s: 300", "timeout_s: 301", 1))
    assert any("spec differs" in x for x in cp.validate(m, 1, root=rig["root"], ledger_path=rig["ledger"]))


def test_missing_authorization_and_consumed_authorization_are_refused(rig):
    m = subset(rig, ["wf-06-cuda133-vs-135"])
    assert any("no unconsumed authorization" in x for x in cp.validate(m, 1, root=rig["root"], ledger_path=rig["ledger"]))
    authorize(rig, m)
    p = m["plans"][0]
    assert cp.validate(m, 1, root=rig["root"], ledger_path=rig["ledger"]) == []
    assert controller(rig, m).run() == 0 and consumed(rig) == [p["experiment_id"]]
    problems = cp.validate(m, 1, root=rig["root"], ledger_path=rig["ledger"])
    assert any("no unconsumed authorization" in x for x in problems), "a used authorization must not validate again"
    rig["run_root"] = rig["tmp"] / "runs" / "w2"
    rig["run_root"].mkdir()
    os.environ["FOXFIRE_RUN_ROOT"] = str(rig["run_root"])
    assert controller(rig, m).run() == 1
    r = json.loads((rig["run_root"] / "campaign-result.json").read_text())["plans"][0]
    assert r["status"] == "refused" and consumed(rig) == [p["experiment_id"]], "single use: the second run did nothing"


def test_authorization_for_another_plan_hash_does_not_match(rig):
    m = subset(rig, ["wf-06-cuda133-vs-135"])
    p = m["plans"][0]
    ledger.record_authorization(p["authorization_step"], "rehearsal", ledger_path=rig["ledger"], experiment_id=p["experiment_id"], plan_sha256="0" * 64)
    assert controller(rig, m).run() == 1
    assert json.loads((rig["run_root"] / "campaign-result.json").read_text())["plans"][0]["status"] == "refused" and consumed(rig) == []


def test_deadline_exhaustion_stops_launching_and_leaves_the_authorization_unconsumed(rig):
    m = subset(rig, ["wf-06-cuda133-vs-135", "wf-07-fp4-dispatch-candidate"])
    authorize(rig, m)
    probe = controller(rig, m)
    deadline = time.time() + probe.reserve_s + probe.plan_budget(m["plans"][0])["total_s"] + 5
    code = controller(rig, m, deadline=deadline).run()
    res = json.loads((rig["run_root"] / "campaign-result.json").read_text())
    st = {r["experiment_id"]: r for r in res["plans"]}
    assert code == cp.EXIT_NO_TIME
    assert st["wf-06-cuda133-vs-135"]["status"] == "evidence_complete"
    assert st["wf-07-fp4-dispatch-candidate"]["status"] == "not_started" and "insufficient time" in st["wf-07-fp4-dispatch-candidate"]["reason"]
    assert consumed(rig) == ["wf-06-cuda133-vs-135"], "the second plan's authorization must be consumed only when it starts"
    assert not (rig["run_root"] / "executor-wf-07-fp4-dispatch-candidate").exists()


def test_not_enough_time_for_the_first_plan_starts_nothing(rig):
    m = subset(rig, ["wf-06-cuda133-vs-135"])
    authorize(rig, m)
    assert controller(rig, m, deadline=time.time() + 100).run() == cp.EXIT_NO_TIME
    assert consumed(rig) == [] and not list(rig["run_root"].glob("executor-*"))


def test_wall_clock_jump_mid_plan_kills_the_plan_and_ends_the_window(rig):
    """Admission reserves the whole tail, so a mid-plan `deadline` happens only when the wall clock jumps past the absolute deadline."""
    (rig["engines"]["control"].parent / "SLEEP").write_text("x")
    m = subset(rig, ["wf-06-cuda133-vs-135", "wf-07-fp4-dispatch-candidate"])
    authorize(rig, m)
    fc = FakeClock(step=1.0, real=0.05)
    started = lambda: bool(list(rig["run_root"].glob("executor-wf-06*/run-greedy_A1.log")))
    wall = lambda: fc.t + (10 ** 4 if started() else 0)
    c = controller(rig, m, deadline=fc.t + 10 ** 4 - 1, rt=runtime(clock=wall, mono=fc.clock, sleep=fc.sleep))
    t0 = time.time()
    code = c.run()
    assert code == cp.EXIT_FATAL and time.time() - t0 < 60
    st = {r["experiment_id"]: r for r in c.records}
    assert st["wf-06-cuda133-vs-135"]["status"] == "deadline"
    assert st["wf-07-fp4-dispatch-candidate"]["status"] == "not_started" and consumed(rig) == ["wf-06-cuda133-vs-135"]
    with pytest.raises(ProcessLookupError):
        os.killpg(st["wf-06-cuda133-vs-135"]["child_pid"], 0)


def test_per_plan_time_limit(rig):
    (rig["engines"]["control"].parent / "SLEEP").write_text("x")
    m = subset(rig, ["wf-06-cuda133-vs-135"])
    m["plans"][0]["estimate_s"] = 1                      # a 61 s limit on a clock that runs 30 s per poll
    authorize(rig, m)
    fc = FakeClock(step=30.0)
    c = controller(rig, m, rt=runtime(clock=fc.clock, sleep=fc.sleep))
    assert c.run() == cp.EXIT_FATAL
    assert c.records[0]["status"] == "timeout" and c.fatal.startswith("wf-06")


@pytest.mark.parametrize("what", ["host", "gpu"])
def test_memory_limits_stop_the_plan(rig, what):
    (rig["engines"]["control"].parent / "SLEEP").write_text("x")
    m = subset(rig, ["wf-06-cuda133-vs-135", "wf-07-fp4-dispatch-candidate"])
    authorize(rig, m)
    started = lambda: bool(list(rig["run_root"].glob("executor-wf-06*/run-greedy_A1.log")))     # the plan is past its authorization and inside the sleeping step
    rt = runtime(rss_kib=lambda pg: 60 * 1024 * 1024 if started() else 0) if what == "host" else runtime(gpu_mib=lambda: 40000.0 if started() else 100.0)
    c = controller(rig, m, rt=rt)
    t0 = time.time()
    assert c.run() == cp.EXIT_FATAL and time.time() - t0 < 90
    assert c.records[0]["status"] == "memory_limit" and "MiB over" in c.records[0]["memory_detail"]
    assert c.records[1]["status"] == "not_started" and consumed(rig) == ["wf-06-cuda133-vs-135"]


def test_engine_release_failure_is_fatal(rig):
    m = subset(rig, ["wf-06-cuda133-vs-135", "wf-07-fp4-dispatch-candidate"])
    m["plans"][0]["ports"] = [18555]
    authorize(rig, m)
    fc = FakeClock(step=20.0, real=0.01)
    c = controller(rig, m, rt=runtime(clock=fc.clock, sleep=fc.sleep, port_free=lambda p: False))
    assert c.run() == cp.EXIT_FATAL
    assert c.records[0]["status"] == "release_failed" and "18555" in c.records[0]["release"]["detail"]
    assert c.records[1]["status"] == "not_started"
    c2 = controller(rig, subset(rig, ["wf-07-fp4-dispatch-candidate"]), rt=runtime(gpu_pids=clean_at_start(lambda: [4242])))
    fc2 = FakeClock(step=20.0, real=0.01)
    c2.rt.clock, c2.rt.mono, c2.rt.sleep = fc2.clock, fc2.clock, fc2.sleep
    c2.__post_init__()
    authorize(rig, c2.manifest)
    assert c2.run() == cp.EXIT_FATAL and c2.records[0]["status"] == "release_failed" and "4242" in c2.records[0]["release"]["detail"]


def test_gpu_query_failure_does_not_count_as_released(rig):
    m = subset(rig, ["wf-06-cuda133-vs-135"])
    authorize(rig, m)
    fc = FakeClock(step=30.0, real=0.01)
    c = controller(rig, m, rt=runtime(clock=fc.clock, sleep=fc.sleep, gpu_pids=clean_at_start(lambda: None)))
    assert c.run() == cp.EXIT_FATAL and "unknown" in c.records[0]["release"]["detail"]


def test_failed_plan_is_reported_and_the_next_plan_still_runs(rig):
    (rig["engines"]["control"].parent / "GENFAIL").write_text("x")
    m = subset(rig, ["wf-06-cuda133-vs-135", "wf-07-fp4-dispatch-candidate"])
    authorize(rig, m)
    c = controller(rig, m)
    assert c.run() == cp.EXIT_NONFATAL
    assert [r["status"] for r in c.records] == ["failed", "evidence_complete"]
    assert c.records[0]["failed_commands"] == ["greedy_A1"]


def test_missing_evidence_is_not_a_pass(rig):
    m = subset(rig, ["wf-06-cuda133-vs-135"])
    m["plans"][0]["required_evidence"].append({"command": "version_A", "measure": "a_line_nothing_prints"})
    authorize(rig, m)
    c = controller(rig, m)
    assert c.run() == cp.EXIT_NONFATAL
    r = c.records[0]
    assert r["status"] == "missing_evidence" and r["missing"] == [{"command": "version_A", "measure": "a_line_nothing_prints"}]
    assert consumed(rig) == ["wf-06-cuda133-vs-135"]


def test_classify_unit():
    req = [{"command": "a", "measure": "a"}, {"command": "s", "measure": "s_load"}]
    ok = {"outcome": "completed", "commands": [{"id": "a", "returncode": 0, "measurements": [{"step": "a"}]},
                                               {"id": "s", "returncode": 0, "measurements": [{"step": "s_load", "ok": False}]}]}
    assert cp.classify(ok, req)["status"] == "evidence_complete"        # evidence present, even when the measured value says not ok
    ok["commands"][1]["measurements"] = []
    assert cp.classify(ok, req)["status"] == "missing_evidence"
    ok["commands"][1]["returncode"] = 7
    assert cp.classify(ok, req)["status"] == "failed"
    assert cp.classify(None, req)["status"] == "failed"
    assert cp.classify({"outcome": "failed", "commands": []}, [])["status"] == "failed"
    skipped = {"outcome": "completed", "commands": [{"id": "a", "returncode": 0, "measurements": [{"step": "a", "skipped": "precheck"}]}]}
    assert cp.classify(skipped, req[:1])["status"] == "evidence_complete"


# ------------------------------------------------------------------ signals through the real CLI
@pytest.mark.parametrize("sig", [signal.SIGTERM, signal.SIGINT])
def test_signal_stops_the_plan_cleans_up_and_reports(rig, sig):
    (rig["engines"]["control"].parent / "SLEEP").write_text("x")
    m = subset(rig, ["wf-06-cuda133-vs-135", "wf-07-fp4-dispatch-candidate"])
    authorize(rig, m)
    env = {**os.environ, "FOXFIRE_CAMPAIGN_DEADLINE": str(time.time() + 10 ** 6)}
    p = subprocess.Popen([sys.executable, str(REPO / "tools/wildfire/campaign.py"), "run", "--manifest", str(rig["m_path"]), "--window", "1", "--root", str(rig["root"]),
                          "--ledger", str(rig["ledger"]), "--state-dir", str(rig["tmp"] / "nostate")], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    deadline = time.time() + 90
    while time.time() < deadline and not list(rig["run_root"].glob("executor-wf-06*/run-greedy_A1.log")):
        time.sleep(0.2)
    assert list(rig["run_root"].glob("executor-wf-06*/run-greedy_A1.log")), "the plan never reached the sleeping step"
    p.send_signal(sig)
    out, _ = p.communicate(timeout=120)
    assert p.returncode == cp.EXIT_FATAL, out
    res = json.loads((rig["run_root"] / "campaign-result.json").read_text())
    assert res["final"] and res["plans"][0]["status"] == "interrupted" and res["plans"][1]["status"] == "not_started"
    with pytest.raises(ProcessLookupError):
        os.killpg(res["plans"][0]["child_pid"], 0)
    assert consumed(rig) == ["wf-06-cuda133-vs-135"]


# ------------------------------------------------------------------ the generator, manifest and the ledger
def test_controller_and_generator_never_record_an_authorization():
    import ast
    for f in ("campaign.py", "gen_campaign_specs.py", "partition.py", "gen_owner_request.py"):
        src = (REPO / "tools" / "wildfire" / f).read_text()
        for node in ast.walk(ast.parse(src)):
            name = node.attr if isinstance(node, ast.Attribute) else node.id if isinstance(node, ast.Name) else None
            assert name not in ("record_authorization", "consume_authorization"), f"{f} refers to {name}"
    assert "record_authorization" not in (REPO / "tools/deploy/qwen4-campaign.sh").read_text().replace("never records an authorization", "")


def test_host_manifest_must_be_frozen_on_the_host():
    m = json.loads((REPO / "results/wildfire/campaign/frozen-plans.json").read_text())
    assert m["host_frozen"] is False and all(p["plan_sha256"] is None for p in m["plans"])
    assert any("no host plan_sha256" in x for x in cp.validate(m, 1, root=REPO, ledger_path=REAL_LEDGER))


# ------------------------------------------------------------------ COMBUSTION: admission accounting and GPU monitoring failures
def _sleep_rig(rig, ids):
    (rig["engines"]["control"].parent / "SLEEP").write_text("x")
    m = subset(rig, ids)
    authorize(rig, m)
    return m


def test_plan_budget_is_estimate_allowance_kill_release_and_monitoring(rig):
    m = subset(rig, ["wf-06-cuda133-vs-135"])
    c = controller(rig, m, rt=runtime(poll_s=1.0))
    b, p = c.plan_budget(m["plans"][0]), m["plans"][0]
    assert b["exec_limit_s"] == p["estimate_s"] + 60
    assert b["kill_grace_s"] == c.budgets.kill_grace_s == 30 and b["release_s"] == c.budgets.gpu_free_s == 60
    assert b["monitor_s"] == 2 * 1.0 + cp.GPU_QUERY_TIMEOUT_S + cp.SPAWN_SLACK_S + cp.PORT_TIMEOUT_S * len(p.get("ports", []))
    assert b["total_s"] == b["exec_limit_s"] + 30 + 60 + b["monitor_s"]
    assert c.reserve_s == c.budgets.restore_s + c.budgets.kill_grace_s == 210


def _deadline_for(c, plan, extra):
    return c.rt.clock() + c.reserve_s + c.plan_budget(plan)["total_s"] + extra


def test_exactly_sufficient_time_is_admitted_with_the_full_limit(rig):
    m = subset(rig, ["wf-06-cuda133-vs-135"])
    authorize(rig, m)
    fc = FakeClock(step=0.1, real=0.05)
    c = controller(rig, m, rt=runtime(clock=fc.clock, sleep=fc.sleep))
    c.deadline = _deadline_for(c, m["plans"][0], 0)
    c.__post_init__()
    r = c.run_plan(m["plans"][0])
    assert r["status"] == "evidence_complete", r
    assert r["time_limit_s"] == m["plans"][0]["estimate_s"] + 60, "the execution limit is never reduced to fit"
    assert consumed(rig) == ["wf-06-cuda133-vs-135"]


def test_one_second_short_is_not_started_and_keeps_the_authorization(rig):
    m = subset(rig, ["wf-06-cuda133-vs-135"])
    authorize(rig, m)
    fc = FakeClock(step=1.0, real=0.0)
    c = controller(rig, m, rt=runtime(clock=fc.clock, sleep=fc.sleep))
    c.deadline = _deadline_for(c, m["plans"][0], -1)
    c.__post_init__()
    assert c.run() == cp.EXIT_NO_TIME
    r = c.records[0]
    assert r["status"] == "not_started" and "insufficient time" in r["reason"]
    assert consumed(rig) == [] and not list(rig["run_root"].glob("executor-*"))
    assert cp.validate(m, 1, root=rig["root"], ledger_path=rig["ledger"]) == [], "the deferred plan's authorization is still unconsumed"


def test_authorization_lookup_consuming_budget_is_rechecked_before_spawn(rig, monkeypatch):
    m = subset(rig, ["wf-06-cuda133-vs-135"])
    authorize(rig, m)
    fc = FakeClock(step=1.0, real=0.0)
    c = controller(rig, m, rt=runtime(clock=fc.clock, sleep=fc.sleep))
    c.deadline = _deadline_for(c, m["plans"][0], 2)
    c.__post_init__()
    real = ledger.require_scoped_authorization
    def slow(*a, **k):
        fc.t += 3                                           # the lookup takes 3 s of a 2 s margin
        return real(*a, **k)
    monkeypatch.setattr(ledger, "require_scoped_authorization", slow)
    assert c.run() == cp.EXIT_NO_TIME
    assert "at spawn" in c.records[0]["reason"] and consumed(rig) == []
    assert not list(rig["run_root"].glob("executor-*")), "nothing was spawned"


def test_full_allowance_kill_grace_and_release_stay_inside_the_reserve(rig):
    """Admitted with exactly enough time: the plan uses its full 60 s allowance, ignores SIGINT for the full kill grace (the stub sleeps), the GPU
    stays busy for the entire release allowance, and everything still ends before the restoration reserve begins."""
    m = _sleep_rig(rig, ["wf-06-cuda133-vs-135"])
    m["plans"][0]["estimate_s"] = 30
    fc = FakeClock(step=1.0, real=0.0)
    released = {"n": 0}
    def pids():
        released["n"] += 1
        return [] if released["n"] == 1 else [4242]         # start check clean, then the GPU never frees
    ignore = []
    rt = runtime(clock=fc.clock, sleep=fc.sleep, gpu_pids=pids)
    c = controller(rig, m, rt=rt)
    c.deadline = _deadline_for(c, m["plans"][0], 0)
    c.__post_init__()
    real_killpg = os.killpg
    def killpg(pg, sig):                                    # SIGINT is ignored by the plan (worst case); SIGKILL goes through
        ignore.append(sig)
        if sig != signal.SIGINT:
            real_killpg(pg, sig)
    cp.os.killpg = killpg
    try:
        code = c.run()
    finally:
        cp.os.killpg = real_killpg
    r = c.records[0]
    b = c.plan_budget(m["plans"][0])
    assert code == cp.EXIT_FATAL and r["status"] == "timeout", r
    assert signal.SIGINT in ignore and signal.SIGKILL in ignore
    assert r["release"]["ok"] is False and "4242" in r["release"]["detail"]
    assert r["duration_s"] >= b["exec_limit_s"] + b["kill_grace_s"], "full allowance and full kill grace were used"
    assert c.remaining() >= c.reserve_s, f"restoration reserve intact: {c.remaining()} s left, reserve {c.reserve_s} s"
    assert c.deadline - fc.t >= c.reserve_s


def test_release_consuming_its_entire_allowance_never_overruns_it(rig):
    m = subset(rig, ["wf-06-cuda133-vs-135"])
    fc = FakeClock(step=7.0, real=0.0)
    seen = []
    def pids(timeout=None):
        seen.append(timeout)
        fc.t += timeout                                     # each query blocks for its whole timeout
        return None
    c = controller(rig, m, rt=cp.Runtime(clock=fc.clock, mono=fc.clock, sleep=fc.sleep, gpu_pids=pids, port_free=lambda p: True, poll_s=1.0))
    t0 = fc.t
    ok, why = c.release(m["plans"][0], None)
    assert not ok and "unknown" in why
    assert fc.t - t0 <= c.budgets.gpu_free_s + 1e-6, f"release took {fc.t - t0} s of a {c.budgets.gpu_free_s} s allowance"
    assert seen and all(0 < t <= cp.GPU_QUERY_TIMEOUT_S for t in seen)


def _fake_smi(tmp_path, monkeypatch, body):
    smi = tmp_path / "fake-smi"
    smi.write_text("#!/bin/sh\n" + body + "\n")
    smi.chmod(0o755)
    monkeypatch.setenv("FL_NVIDIA_SMI", str(smi))


def test_failed_nvidia_smi_subprocess_is_not_zero_processes(tmp_path, monkeypatch):
    _fake_smi(tmp_path, monkeypatch, "exit 9")
    assert cp.gpu_compute_pids() is None and cp.gpu_used_mib() is None
    monkeypatch.setenv("FL_NVIDIA_SMI", str(tmp_path / "does-not-exist"))
    assert cp.gpu_compute_pids() is None and cp.gpu_used_mib() is None


def test_empty_output_from_a_failed_query_is_not_zero_processes(tmp_path, monkeypatch):
    _fake_smi(tmp_path, monkeypatch, "echo 'Failed to initialize NVML: Unknown Error' >&2; exit 255")
    assert cp.gpu_compute_pids() is None
    _fake_smi(tmp_path, monkeypatch, "echo 'No devices were found'; exit 0")
    assert cp.gpu_compute_pids() is None and cp.gpu_used_mib() is None, "malformed output is a failed query"
    _fake_smi(tmp_path, monkeypatch, "exit 0")
    assert cp.gpu_compute_pids() == [], "empty output of a successful query is zero processes"
    assert cp.gpu_used_mib() is None
    _fake_smi(tmp_path, monkeypatch, "case \"$*\" in *compute-apps*) printf '123\\n456\\n';; *) echo 19372;; esac")
    assert cp.gpu_compute_pids() == [123, 456] and cp.gpu_used_mib() == 19372.0
    _fake_smi(tmp_path, monkeypatch, "sleep 5")
    t = time.time()
    assert cp.gpu_compute_pids(timeout=0.5) is None and time.time() - t < 3, "a hung query is bounded by its timeout"


def test_failed_gpu_query_at_start_runs_nothing(rig):
    m = subset(rig, ["wf-06-cuda133-vs-135"])
    authorize(rig, m)
    c = controller(rig, m, rt=runtime(gpu_pids=lambda: None))
    assert c.run() == cp.EXIT_FATAL and c.fatal.startswith("gpu_not_exclusive") and consumed(rig) == []


def test_missing_gpu_memory_measurement_stops_the_plan(rig):
    m = _sleep_rig(rig, ["wf-06-cuda133-vs-135", "wf-07-fp4-dispatch-candidate"])
    started = lambda: bool(list(rig["run_root"].glob("executor-wf-06*/run-greedy_A1.log")))
    c = controller(rig, m, rt=runtime(gpu_mib=lambda: None if started() else 100.0))
    t0 = time.time()
    assert c.run() == cp.EXIT_FATAL and time.time() - t0 < 90
    assert c.records[0]["status"] == "monitor_failed" and "not monitored" in c.records[0]["memory_detail"]
    assert c.records[1]["status"] == "not_started" and consumed(rig) == ["wf-06-cuda133-vs-135"]
    with pytest.raises(ProcessLookupError):
        os.killpg(c.records[0]["child_pid"], 0)


def test_deferred_plans_keep_their_authorizations(rig):
    m = subset(rig, ["wf-06-cuda133-vs-135", "wf-07-fp4-dispatch-candidate", "wf-02-mtp-speculation"])
    authorize(rig, m)
    probe = controller(rig, m)
    deadline = time.time() + probe.reserve_s + probe.plan_budget(m["plans"][0])["total_s"] + 5
    c = controller(rig, m, deadline=deadline)
    assert c.run() == cp.EXIT_NO_TIME
    assert consumed(rig) == ["wf-06-cuda133-vs-135"]
    later = {**m, "plans": m["plans"][1:]}
    for p in later["plans"]:
        ledger.require_scoped_authorization(p["authorization_step"], p["experiment_id"], p["plan_sha256"], rig["ledger"])
    assert [r["status"] for r in c.records[1:]] == ["not_started", "not_started"]
