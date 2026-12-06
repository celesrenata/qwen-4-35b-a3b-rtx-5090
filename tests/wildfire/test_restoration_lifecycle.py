"""Restoration-verifier ARMING LIFECYCLE (directive section 9): arm before production is stopped, pre-window snapshot, exact launch and termination
observations, independent restoration verification, machine-readable verdict. Fakes only (the fake tree of test_restoration_verify.py); real background
verifier processes run against the fake tree and are always stopped at the end of the test.
Campaign G regression: its verifier started after the window, so it refused; Campaign G is NOT certified retroactively."""
import json
import os
import pathlib
import signal
import subprocess
import sys
import time
import pytest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_restoration_verify import SCRIPT, ROOT, World, after_window, write, PYBIN  # noqa: E402
import window_evidence as we  # noqa: E402
@pytest.fixture
def w(tmp_path):
    return World(tmp_path)
class Lifecycle:
    def __init__(self, w: World):
        self.w = w
        self.t = w.t
        self.live = w.t / "live.log"           # the window script's stdout; does not exist before the window runs
        self.snap = w.t / "pre-window.snap"
        self.rec = w.t / "arm.json"
        self.verdict = w.t / "verdict.json"
        self.armed = w.t / "run/qwen4-window/armed"
        self.env = dict(os.environ, FAKE=str(w.t), PATH=f"{w.t / 'bin'}:{os.environ['PATH']}", SYSTEMCTL="systemctl", LOG_DIR=str(w.t / "logdir"), FOXFIRE_PY=PYBIN,
                        PROCS_PY=str(ROOT / "tools/deploy/foxfire_experimental_procs.py"), PROC_ROOT=str(w.t / "proc"), EVIDENCE_PY=str(ROOT / "tools/wildfire/window_evidence.py"), POLL="1", WAIT_LAUNCH_S="20", WAIT_END_S="20", READY_S="10",
                        PROFILING_FILES=f"{w.t}/proc/sys/kernel/perf_event_paranoid {w.t}/proc/driver/nvidia/params")
        self.pids = []
    def sh(self, *args, **kw):
        return subprocess.run(["bash", str(self.w.script), *map(str, args)], env=self.env, capture_output=True, text=True, timeout=60, **kw)
    def arm(self, window=1):
        r = self.sh("arm", self.w.manifest, window, self.live, self.snap, self.rec, self.verdict)
        try:
            self.pids.append(json.loads(self.rec.read_text())["pid"])
        except (OSError, ValueError, KeyError):
            pass
        return r
    def check(self, window=1, rec=None):
        return self.sh("check-armed", rec or self.rec, self.w.manifest, window)
    def launch(self):
        write(self.armed, "opened=now\n")
        write(self.live, "validate: ok\nLAUNCHED foxfire-fl.service (at most 2000s)\n")
    def terminate(self):
        self.armed.unlink()
    def wait_verdict(self, timeout=25):
        end = time.time() + timeout
        while time.time() < end:
            if self.verdict.exists():
                return json.loads(self.verdict.read_text())
            time.sleep(0.2)
        raise AssertionError("no verdict within the timeout: " + (self.rec.parent / "arm.json.loop.log").read_text() if (self.rec.parent / "arm.json.loop.log").exists() else "")
    def stop(self):
        for p in self.pids:
            try:
                os.kill(p, signal.SIGKILL)
            except OSError:
                pass
@pytest.fixture
def lc(tmp_path):
    x = Lifecycle(World(tmp_path))
    yield x
    x.stop()
def full_window(lc):
    """Arm, then a window that launches (armed file, LAUNCHED line), runs, restores production and ends."""
    r = lc.arm()
    assert r.returncode == 0, r.stdout + r.stderr
    lc.launch()
    time.sleep(2.5)
    after_window(lc.w)
    lc.terminate()
    return lc.wait_verdict()
# ---- 1 and 2: start before production is stopped; the pre-window snapshot is recorded first, and the record is written last
def test_arm_snapshots_then_starts_the_loop_then_writes_the_record(lc):
    r = lc.arm()
    assert r.returncode == 0, r.stdout + r.stderr
    rec = json.loads(lc.rec.read_text())
    assert rec["state"] == "armed" and rec["window"] == 1 and rec["pid"] > 1 and rec["pid_starttime"] and rec["launch_log"] == str(lc.live)
    assert rec["verdict_out"] == str(lc.verdict) and rec["snapshot"] == str(lc.snap)
    assert rec["manifest_sha256"] == we.sha256_file(lc.w.manifest) and rec["snapshot_sha256"] == we.sha256_file(lc.snap)
    snap = dict(l.split("=", 1) for l in lc.snap.read_text().splitlines())
    assert snap["exec_identity"] == "d1d79869788401f4" and snap["main_pid"] == "222"          # production, before anything was stopped
    assert float(snap["taken_epoch"]) <= rec["since"] <= rec["armed_epoch"]                      # snapshot, then since, then the record
    assert lc.snap.stat().st_mtime <= lc.rec.stat().st_mtime
    ready = lc.rec.with_name("arm.json.ready")
    assert ready.exists() and ready.stat().st_mtime <= lc.rec.stat().st_mtime                  # the loop was watching before the record existed
    obs = we.observations(lc.rec.with_name("arm.json.observations.jsonl"))
    assert [o["event"] for o in obs] == ["verifier_armed"] and obs[0]["epoch"] <= rec["armed_epoch"]
    assert lc.check().returncode == 0
def test_the_loop_is_not_a_child_of_the_arming_shell_and_has_its_own_process_group(lc):
    assert lc.arm().returncode == 0
    pid = json.loads(lc.rec.read_text())["pid"]
    ps = subprocess.run(["ps", "-o", "pid=,ppid=,pgid=", "-p", str(pid)], capture_output=True, text=True).stdout.split()
    assert ps and int(ps[0]) == pid and int(ps[2]) == pid          # process-group leader: survives a signal to the group of whoever armed it
def test_a_failed_snapshot_means_not_armed(lc):
    write(lc.w.sys / "execstart", "{ argv[]=/other ; }")
    r = lc.arm()
    assert r.returncode == 2 and not lc.rec.exists() and not lc.snap.exists()
    write(lc.w.sys / "execstart", "{ path=/x ; argv[]=/good/bin/serve ; }")
    write(lc.w.sys / "inkling2-rtx.service.active", "failed")
    assert lc.arm().returncode == 2 and not lc.rec.exists()
def test_arm_never_overwrites_a_snapshot_record_or_verdict(lc):
    for f in (lc.snap, lc.rec, lc.verdict):
        write(f, "x")
        r = lc.arm()
        assert r.returncode == 2 and "refusing to overwrite" in r.stdout
        f.unlink()
    assert not lc.pids
# ---- check-armed (the refuse-if-not-armed primitive)
def test_check_armed_fails_without_a_record_or_with_garbage(lc):
    r = lc.check()
    assert r.returncode == 2 and "NOT ARMED" in r.stdout
    write(lc.rec, "not json")
    assert lc.check().returncode == 2
def test_a_dead_verifier_process_fails_check_armed(lc):
    assert lc.arm().returncode == 0
    os.kill(json.loads(lc.rec.read_text())["pid"], signal.SIGKILL)
    time.sleep(0.5)
    r = lc.check()
    assert r.returncode == 2 and "not running" in r.stdout
def test_check_armed_rejects_a_reused_pid_a_foreign_process_and_other_windows(lc):
    assert lc.arm().returncode == 0
    good = json.loads(lc.rec.read_text())
    def variant(**kw):
        p = lc.t / "variant.json"
        write(p, json.dumps(dict(good, **kw)))
        return lc.check(rec=p)
    assert variant(pid_starttime="Thu Jan  1 00:00:00 1970").returncode == 2                      # same pid, different process start: pid reuse
    sleeper = subprocess.Popen(["sleep", "30"])
    try:
        lc.pids.append(sleeper.pid)
        ps = subprocess.run(["ps", "-o", "lstart=", "-p", str(sleeper.pid)], capture_output=True, text=True).stdout
        r = variant(pid=sleeper.pid, pid_starttime=" ".join(ps.split()))
        assert r.returncode == 2 and "not this script's arm loop" in r.stdout                     # a live process that is not the arm loop
    finally:
        sleeper.kill()
    assert variant(state="disarmed").returncode == 2
    assert variant(window=2).returncode == 2 and lc.check(window=2).returncode == 2
    assert variant(since=time.time() + 1000).returncode == 2
    assert variant(snapshot_sha256="0" * 64).returncode == 2
    assert variant(schema="other").returncode == 2
    lc.w.manifest.write_text(lc.w.manifest.read_text() + " ")
    r = lc.check()
    assert r.returncode == 2 and "manifest hash differs" in r.stdout
def test_check_armed_fails_if_the_snapshot_changed_or_vanished(lc):
    assert lc.arm().returncode == 0
    lc.snap.write_text(lc.snap.read_text() + "x=1\n")
    assert "differs from the recorded hash" in lc.check().stdout
    lc.snap.unlink()
    assert "snapshot is missing" in lc.check().stdout
def test_check_armed_fails_once_the_window_launched_or_is_armed(lc):
    assert lc.arm().returncode == 0
    write(lc.armed, "x")
    assert lc.check().returncode == 2 and "already armed" in lc.check().stdout
    lc.armed.unlink()
    write(lc.live, "LAUNCHED x\n")
    r = lc.check()
    assert r.returncode == 2 and "already launched" in r.stdout
def test_check_armed_is_read_only(lc):
    assert lc.arm().returncode == 0
    before = sorted((p.name, p.stat().st_mtime_ns, p.read_bytes()) for p in lc.t.iterdir() if p.is_file())
    lc.check()
    assert before == sorted((p.name, p.stat().st_mtime_ns, p.read_bytes()) for p in lc.t.iterdir() if p.is_file())
# ---- late start refusal
@pytest.mark.parametrize("late", ["launched", "armed"])
def test_a_late_start_is_refused_with_a_verdict_and_no_snapshot_or_record(lc, late):
    if late == "launched":
        write(lc.live, "validate: ok\nLAUNCHED foxfire-fl.service\n")
    else:
        write(lc.armed, "opened=now\n")
    r = lc.arm()
    assert r.returncode == 3 and "late start" in r.stdout
    assert not lc.snap.exists() and not lc.rec.exists()                  # a snapshot taken now would be a fake pre-window snapshot
    v = json.loads(lc.verdict.read_text())
    assert v["verdict"] == "REFUSED_NO_EVIDENCE" and v["exit_code"] == 3 and v["window"] == 1
    assert v["launch_observed_epoch"] is None and v["termination_observed_epoch"] is None and we.validate_verdict(v) == []
    assert not (lc.w.sys / "chat_called").exists()
def test_the_old_verify_form_still_refuses_a_late_start(w):
    after_window(w)
    os.utime(w.log, (w.past, w.past))
    r = w.run()
    assert r.returncode == 3 and "stale marker" in r.stdout
# ---- 3, 4, 5, 6: the exact launch, the exact termination, the independent verification, the verdict
def test_a_full_armed_window_is_verified_with_both_observation_timestamps(lc):
    v = full_window(lc)
    assert v["verdict"] == "VERIFIED" and v["exit_code"] == 0 and we.validate_verdict(v) == []
    assert v["armed_observed_epoch"] <= v["launch_observed_epoch"] <= v["termination_observed_epoch"]
    assert v["termination_observed_epoch"] - v["launch_observed_epoch"] >= 1                 # observed, not assumed: the window ran a few seconds
    assert [o["event"] for o in v["observations"]] == ["verifier_armed", "armed_seen", "launched", "armed_removed"]
    assert v["outage_record"].startswith("outage-") and v["snapshot"]["sha256"] == we.sha256_file(lc.snap)
    assert {c["name"] for c in v["checks"]} == set(we.RESTORATION_CHECKS) and all(c["result"] == "pass" for c in v["checks"])
    assert (lc.w.sys / "chat_called").exists()
    # the verifier process exited by itself and left the arm record unchanged
    time.sleep(1.5)
    assert lc.check().returncode == 2
def test_a_window_that_never_launches_gets_a_refusal_without_a_launch_observation(lc):
    lc.env["WAIT_LAUNCH_S"] = "2"
    assert lc.arm().returncode == 0
    v = lc.wait_verdict()
    assert v["verdict"] == "REFUSED_NO_EVIDENCE" and v["launch_observed_epoch"] is None and v["termination_observed_epoch"] is None
    assert "launch not observed" in v["reason"] and we.validate_verdict(v) == [] and not (lc.w.sys / "chat_called").exists()
def test_a_window_whose_termination_is_not_observed_gets_a_refusal(lc):
    lc.env["WAIT_END_S"] = "2"
    assert lc.arm().returncode == 0
    lc.launch()
    v = lc.wait_verdict()
    assert v["verdict"] == "REFUSED_NO_EVIDENCE" and v["launch_observed_epoch"] is not None and v["termination_observed_epoch"] is None
    assert "termination not observed" in v["reason"] and not (lc.w.sys / "chat_called").exists()
def test_a_termination_never_seen_while_watching_is_not_certified(lc):
    """LAUNCHED appears but the armed file was never seen present: 'gone' proves nothing about the window's end."""
    assert lc.arm().returncode == 0
    write(lc.live, "LAUNCHED foxfire-fl.service\n")
    after_window(lc.w)
    v = lc.wait_verdict()
    assert v["verdict"] == "REFUSED_NO_EVIDENCE" and "never seen" in v["reason"] and v["termination_observed_epoch"] is None
    assert not (lc.w.sys / "chat_called").exists()
def test_a_restoration_failure_is_a_machine_readable_failure(lc):
    lc.arm()
    lc.launch()
    time.sleep(2.5)
    after_window(lc.w)
    write(lc.w.sys / "models_fail")
    lc.terminate()
    v = lc.wait_verdict()
    assert v["verdict"] == "RESTORE_FAILED" and v["exit_code"] == 1 and we.validate_verdict(v) == []
    assert [c["name"] for c in v["checks"] if c["result"] == "fail"] == ["models"]
    assert v["launch_observed_epoch"] and v["termination_observed_epoch"]
def test_window_evidence_failure_during_an_armed_window_is_refused(lc):
    lc.arm()
    lc.launch()
    time.sleep(2.5)
    lc.terminate()                                    # production was never restarted: MainPID still the pre-window one
    v = lc.wait_verdict()
    assert v["verdict"] == "REFUSED_NO_EVIDENCE" and any(c["name"] == "window_evidence" and c["result"] == "fail" for c in v["checks"])
    assert not (lc.w.sys / "chat_called").exists()
def test_stopping_the_verifier_before_the_window_ends_writes_a_disarmed_verdict(lc):
    assert lc.arm().returncode == 0
    os.kill(json.loads(lc.rec.read_text())["pid"], signal.SIGTERM)
    v = lc.wait_verdict()
    assert v["verdict"] == "DISARMED" and v["exit_code"] == 3 and we.validate_verdict(v) == []
    assert lc.check().returncode == 2
# ---- verdict schema
def good_verdict():
    return {"schema": we.VERDICT_SCHEMA, "window": 1, "verdict": "VERIFIED", "exit_code": 0, "reason": "", "launch_observed_epoch": 10.0, "termination_observed_epoch": 20.0,
            "snapshot": {"path": "/s", "sha256": "a" * 64}, "observations": [], "checks": [{"name": "service_active", "result": "pass", "detail": ""}]}
def test_verdict_schema_accepts_the_good_document_and_rejects_each_defect():
    assert we.validate_verdict(good_verdict()) == []
    def bad(**kw):
        d = dict(good_verdict(), **kw)
        return we.validate_verdict(d)
    assert bad(schema="x") and bad(window="1") and bad(window=True) and bad(verdict="MAYBE") and bad(exit_code=1)
    assert bad(launch_observed_epoch=None) and bad(termination_observed_epoch=None)       # VERIFIED needs both observations
    assert bad(termination_observed_epoch=5.0)                                            # termination before launch
    assert bad(checks=[]) and bad(checks=[{"name": "x", "result": "fail", "detail": ""}]) and bad(checks=[{"name": "x", "result": "ok"}])
    assert bad(snapshot={"path": "/s", "sha256": None}) and bad(snapshot=None) and bad(observations=None)
    assert bad(verdict="RESTORE_FAILED", exit_code=1)                                     # no failing check
    assert not bad(verdict="REFUSED_NO_EVIDENCE", exit_code=3, launch_observed_epoch=None, termination_observed_epoch=None, checks=[])
def test_write_verdict_is_atomic_schema_checked_and_refuses_inconsistent_input(tmp_path):
    out = tmp_path / "v.json"
    d = we.write_verdict(out, window=2, verdict="REFUSED_NO_EVIDENCE", exit_code=3, reason="r")
    assert json.loads(out.read_text()) == json.loads(json.dumps(d)) and not list(tmp_path.glob("*.tmp*"))
    with pytest.raises(ValueError):
        we.write_verdict(out, window=2, verdict="VERIFIED", exit_code=0)
    with pytest.raises(ValueError):
        we.write_verdict(out, window=2, verdict="NOPE", exit_code=0)
def test_observations_skip_garbage_and_report_the_first_event(tmp_path):
    p = tmp_path / "o.jsonl"
    p.write_text('{"event":"launched","epoch":5}\nnot json\n{"event":"launched","epoch":9}\n{"epoch":1}\n')
    o = we.observations(p)
    assert len(o) == 2 and we.first_observation(o, "launched") == 5 and we.first_observation(o, "armed_removed") is None and we.observations(tmp_path / "none") == []
# ---- independence and the Campaign G record
def test_the_verifier_stays_independent_of_the_restoration_mechanisms():
    text = SCRIPT.read_text()
    code = "\n".join(l for l in text.splitlines() if not l.lstrip().startswith("#"))
    for forbidden in ("systemctl start", "systemctl stop", "systemctl restart", "systemctl enable", "systemctl disable", "systemd-run", "qwen4-window.sh", "qwen4-campaign.sh",
                      "restore-prod", "close --reason", "kill -9", "pkill"):
        assert forbidden not in code, forbidden
    assert code.count("kill") == code.count("kill -0") + code.count('kill "$LPID"')       # only its own loop is ever signalled
    # the deadman, watcher and watcher service are only OBSERVED (is-active), never driven
    assert all("is-active" in l for l in code.splitlines() if "qwen4-window-deadman" in l or "foxfire-fl-watch" in l or "foxfire-fl.service" in l)
def test_campaign_g_is_not_certified_retroactively():
    run = ROOT / "results" / "campaign-g-cg-w1-r1"
    assert run.is_dir()
    files = [p for p in run.rglob("*") if p.is_file()]
    bad = [p for p in files if p.name.endswith(("arm.json", ".observations.jsonl", ".ready")) or "verdict" in p.name.lower() or "pre-window" in p.name.lower()
           or p.name.endswith(".snap") or p.name == "restoration-snapshot.txt"]
    assert bad == []
    meta = (ROOT / "docs" / "CAMPAIGN_G_RESULTS.md").read_text()
    assert "verifier exited 3" in meta and "not certified" in meta
