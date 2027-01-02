"""gpuq and its runner against a fake systemctl, in a temporary queue. No GPU, no real unit."""
import json, os, pathlib, signal, subprocess, time
import pytest
D = pathlib.Path(__file__).resolve().parents[2] / "deploy/foxfire"
def until(f, t=15):
    end = time.time() + t
    while time.time() < end:
        if f(): return True
        time.sleep(0.05)
    return False
class Queue:
    def __init__(self, tmp):
        self.tmp = tmp; self.jobs = tmp / "q/jobs"; self.calls = tmp / "calls"; self.active = tmp / "active"; self.runners = []; b = tmp / "bin"; b.mkdir()
        (b / "systemctl").write_text(f'#!/bin/sh\ncase "$1" in is-active) [ "$3" = foxfire-qwen4 ] && [ -e {self.active} ];;\n start) echo start >> {self.calls}; touch {self.active};;\n stop) echo stop >> {self.calls}; rm -f {self.active};; esac\n')
        (b / "systemctl").chmod(0o755); self.lockout = tmp / "lockout.json"; self.lock = tmp / "gpu.lock"
        self.env = {**os.environ, "PATH": f"{b}:{os.environ['PATH']}", "GPUQ_DIR": str(tmp / "q"), "GPUQ_GPU_LOCK": str(self.lock), "GPUQ_LOCKOUT": str(self.lockout),
                    "GPUQ_PRIMARY_DISABLED": str(tmp / "disabled"), "GPUQ_POLL": "0.1", "GPUQ_SETTLE": "0"}
    def cli(self, *a, timeout=10): return subprocess.run(["bash", str(D / "gpuq"), *a], env=self.env, capture_output=True, text=True, timeout=timeout)
    def submit(self, name, body, *flags):
        f = self.tmp / "script"; f.write_text(body); r = self.cli("submit", name, str(f), *flags); assert r.returncode == 0, r.stderr; return r.stdout.strip()
    def start(self):
        self.runners.append(subprocess.Popen(["bash", str(D / "gpuq-runner.sh")], env=self.env, start_new_session=True)); return self.runners[-1]
    def crash(self): self.runners[-1].kill(); self.runners[-1].wait()
    def state(self, j): return (self.jobs / j / "state").read_text().strip()
    def done(self, j, want): assert until(lambda: self.state(j) == want), (self.state(j), (self.tmp / "q/runner.log").read_text())
    def result(self, j): return json.loads((self.jobs / j / "result.json").read_text())
    def started(self): return self.calls.exists() and "start" in self.calls.read_text()
@pytest.fixture
def q(tmp_path):
    x = Queue(tmp_path); yield x
    for r in x.runners: r.kill(); r.wait()
    for p in x.jobs.glob("*/pid") if x.jobs.exists() else ():
        try: os.killpg(int(p.read_text()), signal.SIGKILL)
        except (OSError, ValueError): pass

def test_outcomes_order_and_resume(q):
    a = q.submit("a", "echo hi; exit 0"); b = q.submit("b", "echo fail > verdict"); c = q.submit("c", "exit 3"); d = q.submit("d", "exit 0", "--after", c)
    q.active.touch(); q.start(); q.done(a, "succeeded"); q.done(b, "unsuccessful"); q.done(c, "failed"); q.done(d, "blocked")
    assert q.result(c)["rc"] == 3 and q.cli("log", a).stdout == "hi\n" and q.cli("wait", a).returncode == 0 and q.cli("wait", d).returncode == 1
    assert until(q.started), "the engine must resume although the last job was blocked, not run"
    assert q.calls.read_text().split() == ["stop", "start"]
def test_exit_75_is_retried(q):
    a = q.submit("a", '[ "$(cat attempt)" = 2 ] || exit 75'); q.start(); q.done(a, "succeeded"); assert q.result(a)["attempt"] == 2
def test_cap_lets_the_job_clean_up(q):
    a = q.submit("a", "trap 'echo cleaned; exit 1' TERM; while :; do sleep 0.1; done", "--cap", "1"); q.start(); q.done(a, "failed")
    assert q.result(a)["rc"] == 124 and q.cli("log", a).stdout .startswith("cleaned\n")
def test_left_behind_server_is_killed(q):
    a = q.submit("a", "setsid sleep 300 & echo $! > orphan; sleep 0.2"); q.start(); q.done(a, "succeeded")
    pid = int((q.jobs / a / "orphan").read_text()); assert until(lambda: not os.path.exists(f"/proc/{pid}") or "Z" in open(f"/proc/{pid}/stat").read().split()[2])
@pytest.mark.parametrize("code, want", [(0, "succeeded"), (4, "failed")])
def test_restarted_runner_waits_for_the_running_job(q, code, want):
    a = q.submit("a", f"while [ ! -e go ]; do sleep 0.05; done; exit {code}"); b = q.submit("b", "true"); q.start(); assert until(lambda: (q.jobs / a / "pid").exists())
    q.crash(); q.start(); time.sleep(0.6); assert q.state(a) == "running" and q.state(b) == "queued" and not q.started()
    (q.jobs / a / "go").touch(); q.done(a, want); q.done(b, "succeeded"); assert q.result(a)["rc"] == code and until(q.started)
def test_job_lost_with_the_host_fails_and_frees_the_queue(q):
    a = q.submit("a", "true"); b = q.submit("b", "true", "--after", a); c = q.submit("c", "true"); J = q.jobs / a
    (J / "state").write_text("running\n"); (J / "attempt").write_text("1\n"); (J / "pid").write_text(f"{os.getpid()}\n")   # a reused pid
    q.start(); q.done(a, "failed"); q.done(b, "blocked"); q.done(c, "succeeded"); assert q.result(a)["rc"] is None and until(q.started)
def test_engine_waits_for_the_gpu_lock(q):
    h = subprocess.Popen(["flock", str(q.lock), "sleep", "300"], start_new_session=True)
    try: assert until(q.lock.exists); time.sleep(0.2); q.start(); time.sleep(0.6); assert not q.started()
    finally: os.killpg(h.pid, signal.SIGKILL); h.wait()
    assert until(q.started)
@pytest.mark.parametrize("held", ['{"active": true, "expires_epoch": 99999999999}', "garbled"])
def test_lockout_holds_jobs_and_engine(q, held):
    q.lockout.write_text(held); a = q.submit("a", "true"); q.start(); time.sleep(0.6); assert q.state(a) == "queued" and not q.calls.exists()
    q.lockout.unlink(); q.done(a, "succeeded"); assert until(q.started)
def test_expired_lockout_is_ignored(q):
    q.lockout.write_text('{\n "expires_epoch": 1000\n}'); a = q.submit("a", "true"); q.start(); q.done(a, "succeeded")
def test_disabled_primary_stays_down(q):
    (q.tmp / "disabled").touch(); a = q.submit("a", "true"); q.start(); q.done(a, "succeeded"); time.sleep(0.4); assert not q.started()
def test_an_engine_stopped_by_hand_is_not_restarted(q):
    q.start(); assert until(q.started); q.active.unlink(); time.sleep(0.5); assert q.calls.read_text().split() == ["start"]
def test_same_second_submissions_are_all_kept(q):
    f = q.tmp / "s"; f.write_text("true")
    ps = [subprocess.Popen(["bash", str(D / "gpuq"), "submit", "x", str(f)], env=q.env, stdout=subprocess.PIPE, text=True) for _ in range(12)]
    ids = {p.communicate(timeout=20)[0].strip() for p in ps}; assert len(ids) == 12 and {p.name for p in q.jobs.iterdir()} == ids and all(q.state(i) == "queued" for i in ids)
@pytest.mark.parametrize("name, flags", [("a/b", ()), ("a b", ()), ("", ()), ("-x", ()), ("a.tmp", ()), ("a", ("--after",)), ("a", ("--after", "../x")), ("a", ("--cap",)), ("a", ("--cap", "1h")), ("a", ("--what",))])
def test_bad_submissions_are_refused_and_leave_nothing(q, name, flags):
    f = q.tmp / "s"; f.write_text("true"); r = q.cli("submit", name, str(f), *flags); assert r.returncode == 2 and r.stderr and not list(q.jobs.iterdir())
@pytest.mark.parametrize("cmd", ["wait", "status", "log"])
def test_unknown_job_is_an_error(q, cmd): assert q.cli(cmd, "nope").returncode == 2
def test_half_written_submission_is_not_run(q):
    J = q.jobs / "20270101-000000-a.tmp"; J.mkdir(parents=True); (J / "state").write_text("queued\n"); (J / "cmd").write_text("touch ran"); q.start(); assert until(q.started) and not (J / "ran").exists()
def test_both_copies_match():
    for f in ("gpuq", "gpuq-runner.sh"): assert (D / f).read_bytes() == (D.parents[1] / "tools/gpuq" / f).read_bytes()
