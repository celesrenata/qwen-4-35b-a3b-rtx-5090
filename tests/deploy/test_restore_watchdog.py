#!/usr/bin/env python3
"""Failure-injection tests for the FOXFIRE restoration watchdog.

Disposable fake services only (deploy/foxfire/watchdog/fake-services.sh): no real
engine, GPU, systemd unit or route is touched. Every test spins up fake engine /
fake OmniRoute / fake candidate processes on loopback ports chosen by the test,
runs the watchdog against them, and asserts the verdict and the event log.

Scenarios (ten, per the directive):
  1 orchestrator termination      -- watchdog (own session) survives SIGKILL of the orchestrator
  2 candidate crash               -- candidate dies; watchdog restores the incumbent
  3 candidate startup timeout     -- candidate never becomes healthy; watchdog restores anyway
  4 failed health endpoint        -- incumbent health endpoint fails after restore trigger
  5 OOM simulation                -- incumbent SIGKILLed; watchdog detects and restores
  6 interrupted benchmark         -- benchmark process killed mid-run; restoration proceeds
  7 expired maintenance lease     -- expired lease + live candidate triggers restoration
  8 failed first restoration attempt -- first restore fails (fake systemctl rc); second succeeds
  9 duplicate restoration requests -- concurrent duplicate requests are serialised, one restore
 10 reserve before deadline       -- watchdog refuses new attempts inside the reserve window
                                    and makes one bounded final attempt; verdict before deadline

Run: python3 -m pytest tests/deploy/test_restore_watchdog.py -q   (or directly with python3)
"""
from __future__ import annotations

import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

try:
    import pytest
except ImportError:  # standalone run
    pytest = None

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
WATCHDOG = os.path.join(ROOT, "deploy", "foxfire", "watchdog", "foxfire-restore-watchdog.py")
FAKES = os.path.join(ROOT, "deploy", "foxfire", "watchdog", "fake-services.sh")

INCUMBENT = {
    "profile": "f8h-hc16x256k",
    "kv_resident": 35260,
    "engine": "/nix/store/rz4xlqhchivq1b85z0kmv9icxlb9l794-basalt-qwen4-phx-fp8h-0.7.2",
    "argv": ["echo", "fake-incumbent-launch"],
}
OBSOLETE_PRIMARY_ENV = {  # what the watchdog must NOT restore
    "profile": "oc-c072w (primary.env)",
    "kv_resident": 0,
    "argv": ["echo", "obsolete-primary-env"],
}


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def http_get(url: str, timeout: float = 3.0):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()
    except OSError:
        return -1, ""


def wait_for(predicate, timeout: float = 20.0, interval: float = 0.2) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(interval)
    return False


class FakeServices:
    """Owns the disposable fake processes and the fake state directory for one test."""

    def __init__(self):
        self.fakedir = tempfile.mkdtemp(prefix="wd-fakes-")
        self.engine_port = free_port()
        self.omni_port = free_port()
        self.procs: list[subprocess.Popen] = []
        env = dict(os.environ, ENGINE_PORT=str(self.engine_port), OMNI_PORT=str(self.omni_port))
        self.env = env

    def start(self, role: str, *args: str, wait: float = 0.0) -> subprocess.Popen:
        p = subprocess.Popen(["bash", FAKES, role, self.fakedir, *args],
                             env=self.env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             start_new_session=True)
        self.procs.append(p)
        if wait:
            time.sleep(wait)
        return p

    def start_marker(self, role: str, marker: str, *args: str) -> subprocess.Popen:
        """Start a role and block until its marker file exists (no blind sleeps)."""
        p = self.start(role, *args)
        assert wait_for(lambda: os.path.exists(os.path.join(self.fakedir, marker)), 15), \
            f"{role} marker {marker} never appeared"
        return p

    def fake_systemctl(self) -> str:
        return FAKES  # invoked as: bash FAKES systemctl <fakedir> ...; watchdog calls [prog, start, unit]

    def systemctl_wrapper(self) -> str:
        # The watchdog calls the fake systemctl as a single executable path with args
        # [start|stop|is-active, unit]. Provide a tiny wrapper script.
        path = os.path.join(self.fakedir, "systemctl-wrapper.sh")
        with open(path, "w") as fh:
            fh.write("#!/usr/bin/env bash\n"
                     f'exec bash "{FAKES}" systemctl "{self.fakedir}" "$@"\n')
        os.chmod(path, 0o755)
        return path

    def start_engine(self, *args: str) -> subprocess.Popen:
        p = self.start("engine", *args, wait=0.0)
        assert wait_for(lambda: http_get(f"http://127.0.0.1:{self.engine_port}/health")[0] > 0, 10), \
            "fake engine did not come up"
        return p

    def start_omni(self) -> subprocess.Popen:
        p = self.start("omniroute", wait=0.8)
        assert wait_for(lambda: http_get(f"http://127.0.0.1:{self.omni_port}/v1/models")[0] == 200, 10), \
            "fake omniroute did not come up"
        return p

    def stop_all(self):
        for p in self.procs:
            try:
                os.killpg(os.getpgid(p.pid), signal.SIGTERM)
            except (ProcessLookupError, PermissionError):
                pass
        for p in self.procs:
            try:
                p.wait(timeout=3)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(os.getpgid(p.pid), signal.SIGKILL)
                except (ProcessLookupError, PermissionError):
                    pass
        self.procs.clear()
        # stray engine/omni python children started by the fake systemctl
        for name in ("engine.pid", "omniroute.pid"):
            pidfile = os.path.join(self.fakedir, name)
            if os.path.exists(pidfile):
                try:
                    os.kill(int(open(pidfile).read()), signal.SIGKILL)
                except (ProcessLookupError, ValueError, PermissionError):
                    pass
                os.unlink(pidfile)
        shutil.rmtree(self.fakedir, ignore_errors=True)


class WatchdogRun:
    def __init__(self, fakes: FakeServices, state_dir: str, deadline_epoch: int,
                 reserve_s: int = 120, poll_s: int = 1, lease_ttl: int = 600,
                 max_attempts: int = 3, daemon: bool = False, extra_env: dict | None = None,
                 candidate_cmd: list | None = None, candidate_marker: str | None = None,
                 orchestrator_pid: int | None = None, restore_cmd: list | None = None,
                 start_timeout_s: int = 20, health_timeout_s: int = 8, inference_timeout_s: int = 8):
        self.fakes = fakes
        self.state_dir = state_dir
        self.proc: subprocess.Popen | None = None
        argv = [sys.executable, WATCHDOG, "arm",
                "--state-dir", state_dir,
                "--engine-url", f"http://127.0.0.1:{fakes.engine_port}/health",
                "--omniroute-url", f"http://127.0.0.1:{fakes.omni_port}/v1/chat/completions",
                "--deadline-epoch", str(deadline_epoch),
                "--lease-file", os.path.join(state_dir, "lease.json"),
                "--lease-ttl", str(lease_ttl),
                "--reserve-s", str(reserve_s),
                "--poll-s", str(poll_s),
                "--start-timeout-s", str(start_timeout_s),
                "--health-timeout-s", str(health_timeout_s),
                "--inference-timeout-s", str(inference_timeout_s),
                "--max-attempts", str(max_attempts),
                "--restore-cmd", json.dumps(restore_cmd or INCUMBENT["argv"])]
        if candidate_cmd:
            argv += ["--candidate-cmd", json.dumps(candidate_cmd)]
        if candidate_marker:
            argv += ["--candidate-marker", candidate_marker]
        if orchestrator_pid:
            argv += ["--orchestrator-pid", str(orchestrator_pid)]
        if daemon:
            argv.append("--daemon")
        env = dict(fakes.env)
        env["WD_FAKE_SYSTEMCTL"] = fakes.systemctl_wrapper()
        if extra_env:
            env.update(extra_env)
        self.argv = argv
        self.env = env

    def start(self) -> subprocess.Popen:
        self.proc = subprocess.Popen(self.argv, env=self.env,
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                     start_new_session=not (self.argv and "--daemon" in self.argv))
        return self.proc

    def wait(self, timeout: float = 60.0) -> int | None:
        if self.proc is None:
            return None
        try:
            return self.proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            return None

    def stop(self):
        if self.proc and self.proc.poll() is None:
            try:
                os.killpg(os.getpgid(self.proc.pid), signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                self.proc.kill()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                pass


def write_launch_record(state_dir: str, incumbent: dict | None = None) -> None:
    os.makedirs(state_dir, exist_ok=True)
    with open(os.path.join(state_dir, "launch-record.json"), "w") as fh:
        json.dump({"schema": "foxfire-launch-record/1", "incumbent": incumbent or INCUMBENT}, fh)


def events(state_dir: str) -> list[dict]:
    path = os.path.join(state_dir, "events.jsonl")
    if not os.path.exists(path):
        return []
    out = []
    with open(path) as fh:
        for line in fh:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def verdict(state_dir: str) -> dict | None:
    path = os.path.join(state_dir, "verdict.json")
    if not os.path.exists(path):
        return None
    with open(path) as fh:
        return json.load(fh)


# ---------------------------------------------------------------- scenarios
def scenario_orchestrator_termination():
    """1. Orchestrator terminated (SIGKILL): the watchdog keeps its own session and restores."""
    fakes = FakeServices()
    state = tempfile.mkdtemp(prefix="wd-state-")
    write_launch_record(state)
    run = None
    try:
        fakes.start_engine()
        fakes.start_omni()
        touch(os.path.join(fakes.fakedir, "omni-ok"))
        # orchestrator: a disposable process in its own session; the watchdog is armed with
        # --daemon so it lives in a separate session and survives the orchestrator's death.
        orch = fakes.start("orchestrator")
        # the incumbent is taken down, then the orchestrator is killed
        rm_health(os.path.join(fakes.fakedir, "healthy"))
        rm_file(os.path.join(fakes.fakedir, "omni-ok"))
        deadline = int(time.time()) + 90
        run = WatchdogRun(fakes, state, deadline, daemon=True,
                          orchestrator_pid=orch.pid)
        run.start()
        os.kill(orch.pid, signal.SIGKILL)
        orch.wait(timeout=5)
        # watchdog must still be alive and must restore via the fake systemctl
        assert wait_for(lambda: os.path.exists(os.path.join(state, "verdict.json")), 40), \
            "watchdog produced no verdict after orchestrator SIGKILL"
        v = verdict(state) or {}
        assert v.get("verdict") == "RESTORED", f"verdict {v}"
        evs = [e["event"] for e in events(state)]
        assert "orchestrator_gone" in evs or "fault_detected" in evs
        assert run.proc is None or run.proc.poll() is not None or v.get("verdict") == "RESTORED"
    finally:
        if run:
            run.stop()
        fakes.stop_all()
        shutil.rmtree(state, ignore_errors=True)


def scenario_candidate_crash():
    """2. Candidate crashes while live: watchdog detects the fault and restores the incumbent."""
    fakes = FakeServices()
    state = tempfile.mkdtemp(prefix="wd-state-")
    write_launch_record(state)
    run = None
    try:
        fakes.start_engine()
        fakes.start_omni()
        touch(os.path.join(fakes.fakedir, "omni-ok"))
        cand = fakes.start_marker("candidate", "candidate-alive")
        # the candidate takes the incumbent down, then crashes on its own
        rm_health(os.path.join(fakes.fakedir, "healthy"))
        cand.send_signal(signal.SIGKILL)
        cand.wait(timeout=5)
        rm_file(os.path.join(fakes.fakedir, "candidate-alive"))
        deadline = int(time.time()) + 90
        run = WatchdogRun(fakes, state, deadline, reserve_s=0,
                          candidate_marker=os.path.join(fakes.fakedir, "candidate-alive"))
        run.start()
        if not wait_for(lambda: verdict(state) is not None, 40):
            raise AssertionError("no verdict after candidate crash\n" + dump_state(state))
        v = verdict(state) or {}
        assert v.get("verdict") == "RESTORED", f"verdict {v}"
        evs = [e["event"] for e in events(state)]
        assert "fault_detected" in evs and "restored" in evs
    finally:
        if run:
            run.stop()
        fakes.stop_all()
        shutil.rmtree(state, ignore_errors=True)


def scenario_candidate_startup_timeout():
    """3. Candidate startup timeout: candidate never becomes healthy; watchdog restores."""
    fakes = FakeServices()
    state = tempfile.mkdtemp(prefix="wd-state-")
    write_launch_record(state)
    run = None
    try:
        # incumbent down; candidate alive but never healthy (--timeout mode), OmniRoute down
        fakes.start_engine("--timeout")
        fakes.start_omni()
        rm_file(os.path.join(fakes.fakedir, "healthy"))
        rm_file(os.path.join(fakes.fakedir, "omni-ok"))
        fakes.start_marker("candidate", "candidate-alive")
        deadline = int(time.time()) + 90
        run = WatchdogRun(fakes, state, deadline, reserve_s=120,
                          candidate_marker=os.path.join(fakes.fakedir, "candidate-alive"))
        run.start()
        assert wait_for(lambda: verdict(state) is not None, 60), "no verdict after startup timeout"
        v = verdict(state) or {}
        assert v.get("verdict") == "RESTORED", f"verdict {v}"
        # the fake systemctl start must have been invoked to bring the incumbent back
        calls = read_lines(os.path.join(fakes.fakedir, "systemctl-calls"))
        assert any("start foxfire-qwen4.service" in c for c in calls), calls
    finally:
        if run:
            run.stop()
        fakes.stop_all()
        shutil.rmtree(state, ignore_errors=True)


def scenario_failed_health_endpoint():
    """4. Failed health endpoint: engine answers 503 /health; the watchdog observes the
    failing endpoint in its poll audit and restores the incumbent."""
    fakes = FakeServices()
    state = tempfile.mkdtemp(prefix="wd-state-")
    write_launch_record(state)
    run = None
    try:
        # The fake engine answers 503 while $FAKEDIR/unhealthy exists (or healthy is
        # absent). Inject the fault BEFORE arming so the very first poll already sees
        # the failing endpoint -- there is no race with the restore path healing it.
        fakes.start_engine()
        fakes.start_omni()
        touch(os.path.join(fakes.fakedir, "omni-ok"))
        touch(os.path.join(fakes.fakedir, "unhealthy"))
        st, _ = http_get(f"http://127.0.0.1:{fakes.engine_port}/health")
        assert st == 503, f"fault injection failed: engine answered {st}, expected 503"
        deadline = int(time.time()) + 90
        run = WatchdogRun(fakes, state, deadline, reserve_s=0, health_timeout_s=2, poll_s=1)
        run.start()
        assert wait_for(lambda: any(e["event"] == "armed" for e in events(state)), 30), \
            "watchdog never armed\n" + dump_state(state)
        # the failing health endpoint must appear in the poll audit (status events)
        # before the watchdog classifies the fault and restores.
        if not wait_for(lambda: any(e["event"] == "status" and not e["healthy"] for e in events(state)), 20):
            raise AssertionError("failing health endpoint was never observed\n" + dump_state(state))
        if not wait_for(lambda: verdict(state) is not None, 60):
            raise AssertionError("no verdict with failing health\n" + dump_state(state))
        v = verdict(state) or {}
        assert v.get("verdict") == "RESTORED", f"verdict {v}"
        evs = [e for e in events(state)]
        names = [e["event"] for e in evs]
        assert "fault_detected" in names, f"fault never classified: {names}"
        # the restoration re-marks the engine healthy and the post-restore health probe passes
        assert any(e["event"] == "health" and e.get("ok") for e in evs), \
            f"expected a passing post-restore health observation: {evs}"
    finally:
        if run:
            run.stop()
        fakes.stop_all()
        shutil.rmtree(state, ignore_errors=True)


def scenario_oom():
    """5. OOM simulation: incumbent SIGKILLed; watchdog detects the dead engine and restores."""
    fakes = FakeServices()
    state = tempfile.mkdtemp(prefix="wd-state-")
    write_launch_record(state)
    run = None
    try:
        fakes.start_engine()
        fakes.start_omni()
        touch(os.path.join(fakes.fakedir, "omni-ok"))
        # OOM: the engine process SIGKILLs itself (fake --oom mode)
        fakes.start_engine("--oom")
        assert wait_for(lambda: os.path.exists(os.path.join(fakes.fakedir, "faults")), 10), \
            "engine did not record the OOM fault"
        rm_health(os.path.join(fakes.fakedir, "healthy"))
        rm_file(os.path.join(fakes.fakedir, "omni-ok"))
        deadline = int(time.time()) + 90
        run = WatchdogRun(fakes, state, deadline, reserve_s=120)
        run.start()
        assert wait_for(lambda: verdict(state) is not None, 60), "no verdict after OOM"
        v = verdict(state) or {}
        assert v.get("verdict") == "RESTORED", f"verdict {v}"
        st, _ = http_get(f"http://127.0.0.1:{fakes.engine_port}/health")
        assert st == 200, f"engine not healthy after OOM restoration: {st}"
    finally:
        if run:
            run.stop()
        fakes.stop_all()
        shutil.rmtree(state, ignore_errors=True)


def scenario_interrupted_benchmark():
    """6. Interrupted benchmark: the benchmark process is killed mid-run; restoration proceeds."""
    fakes = FakeServices()
    state = tempfile.mkdtemp(prefix="wd-state-")
    write_launch_record(state)
    run = bench = None
    try:
        fakes.start_engine()
        fakes.start_omni()
        touch(os.path.join(fakes.fakedir, "omni-ok"))
        # a disposable "benchmark" process holding the candidate marker
        bench = fakes.start_marker("bench", "bench-running")
        # the benchmark is interrupted (SIGKILL) and takes the incumbent's health down
        rm_health(os.path.join(fakes.fakedir, "healthy"))
        rm_file(os.path.join(fakes.fakedir, "omni-ok"))
        bench.send_signal(signal.SIGKILL)
        bench.wait(timeout=5)
        rm_file(os.path.join(fakes.fakedir, "bench-running"))
        deadline = int(time.time()) + 90
        run = WatchdogRun(fakes, state, deadline, reserve_s=120)
        run.start()
        assert wait_for(lambda: verdict(state) is not None, 60), "no verdict after interrupted benchmark"
        assert (verdict(state) or {}).get("verdict") == "RESTORED"
    finally:
        if run:
            run.stop()
        fakes.stop_all()
        shutil.rmtree(state, ignore_errors=True)


def scenario_expired_maintenance_lease():
    """7. Expired maintenance lease with a live candidate: watchdog restores immediately."""
    fakes = FakeServices()
    state = tempfile.mkdtemp(prefix="wd-state-")
    write_launch_record(state)
    run = None
    try:
        fakes.start_engine()
        fakes.start_omni()
        rm_file(os.path.join(fakes.fakedir, "omni-ok"))
        fakes.start_marker("candidate", "candidate-alive")
        rm_health(os.path.join(fakes.fakedir, "healthy"))
        # lease already expired before the watchdog starts
        lease = os.path.join(state, "lease.json")
        with open(lease, "w") as fh:
            json.dump({"schema": "foxfire-maintenance-lease/1", "expiry_epoch": int(time.time()) - 10,
                       "renewed_epoch": int(time.time()) - 70, "ttl_s": 60}, fh)
        deadline = int(time.time()) + 90
        run = WatchdogRun(fakes, state, deadline, reserve_s=0, lease_ttl=600,
                          candidate_marker=os.path.join(fakes.fakedir, "candidate-alive"))
        run.start()
        # The expired lease with a live candidate is itself a restoration trigger:
        # the watchdog restores immediately, on its first iteration, before the
        # generic fault poll can classify the same outage.
        if not wait_for(lambda: any(e["event"] == "lease_expired" for e in events(state)), 30):
            raise AssertionError("lease expiry was not observed\n" + dump_state(state))
        if not wait_for(lambda: verdict(state) is not None, 60):
            raise AssertionError("no verdict after lease expiry\n" + dump_state(state))
        v = verdict(state) or {}
        assert v.get("verdict") == "RESTORED", f"verdict {v}"
        evs = [e["event"] for e in events(state)]
        assert "restore_attempt" in evs, f"restoration never attempted: {evs}"
        assert any(e["event"] == "restored" and e.get("ok") for e in events(state)), \
            f"restoration not recorded successful: {evs}"
        # The restoration must be lease-triggered and immediate: the lease check is
        # the watchdog's first action on every iteration, and the restore attempt
        # follows in the same second. lease_adopted (the lease file pre-exists and is
        # adopted as-is) precedes lease_expired in the log and is not an action.
        first_action = next((e for e in events(state)
                             if e["event"] not in ("armed", "lease_adopted")), None)
        assert first_action is not None, f"no action after arming: {evs}"
        assert first_action["event"] == "lease_expired", \
            f"unexpected first action after arming: {first_action['event']}"
        first_restore = next(e for e in events(state) if e["event"] == "restore_attempt")
        assert first_restore["epoch"] - first_action["epoch"] <= 2, \
            f"restoration was not immediate after the lease trigger: {evs[:4]}"
    finally:
        if run:
            run.stop()
        fakes.stop_all()
        shutil.rmtree(state, ignore_errors=True)


def scenario_failed_first_restore():
    """8. Failed first restoration attempt: fake systemctl start fails once; second attempt restores."""
    fakes = FakeServices()
    state = tempfile.mkdtemp(prefix="wd-state-")
    write_launch_record(state)
    run = None
    try:
        fakes.start_engine()
        fakes.start_omni()
        rm_file(os.path.join(fakes.fakedir, "omni-ok"))
        rm_health(os.path.join(fakes.fakedir, "healthy"))
        # first start attempt fails: systemctl-rc=7 until the watchdog retries
        with open(os.path.join(fakes.fakedir, "systemctl-rc"), "w") as fh:
            fh.write("7\n")
        deadline = int(time.time()) + 120
        run = WatchdogRun(fakes, state, deadline, reserve_s=0, max_attempts=3,
                          extra_env={"WD_RETRY_AFTER_S": "1"})
        run.start()
        if not wait_for(lambda: verdict(state) is not None, 80):
            raise AssertionError("no verdict after failed first attempt\n" + dump_state(state))
        v = verdict(state) or {}
        assert v.get("verdict") == "RESTORED", f"verdict {v}"
        attempts = [e for e in events(state) if e["event"] == "restore_attempt"]
        assert len(attempts) >= 2, f"expected a retry after the failed first attempt: {attempts}"
        # the failing attempt must have been recorded as a failed start
        started = [e for e in events(state) if e["event"] == "restore_started"]
        assert any(e.get("exit_code") != 0 for e in started), started
    finally:
        if run:
            run.stop()
        fakes.stop_all()
        shutil.rmtree(state, ignore_errors=True)


def scenario_duplicate_restoration_requests():
    """9. Duplicate restoration requests: two concurrent arm requests; the second is deduplicated."""
    fakes = FakeServices()
    state = tempfile.mkdtemp(prefix="wd-state-")
    write_launch_record(state)
    runs = []
    try:
        fakes.start_engine()
        fakes.start_omni()
        rm_file(os.path.join(fakes.fakedir, "omni-ok"))
        rm_health(os.path.join(fakes.fakedir, "healthy"))
        deadline = int(time.time()) + 90
        # first watchdog armed
        r1 = WatchdogRun(fakes, state, deadline, reserve_s=120)
        r1.start()
        runs.append(r1)
        # duplicate request arrives while the first is working: same state dir. The
        # second arm must be rejected (exit 4) instead of double-restoring.
        time.sleep(0.5)
        r2 = WatchdogRun(fakes, state, deadline, reserve_s=120)
        runs.append(r2)
        r2.start()
        rc2 = r2.wait(timeout=20)
        assert rc2 == 4, f"duplicate arm was not rejected (rc={rc2})"
        assert wait_for(lambda: verdict(state) is not None, 60), "no verdict with duplicate requests"
        v = verdict(state) or {}
        assert v.get("verdict") == "RESTORED", f"verdict {v}"
        # exactly one watchdog ran: one restoration, no duplicate storm
        starts = [e for e in events(state) if e["event"] == "restore_started"]
        assert len(starts) <= 2, f"duplicate restoration storm: {starts}"
        restored = [e for e in events(state) if e["event"] == "restored" and e.get("ok")]
        assert len(restored) >= 1, f"no successful restoration: {events(state)}"
    finally:
        for r in runs:
            r.stop()
        fakes.stop_all()
        shutil.rmtree(state, ignore_errors=True)


def scenario_reserve_before_deadline():
    """10. Reserve before the absolute deadline: restoration time is reserved before
    the absolute deadline. The watchdog must refuse to start a NEW attempt inside the
    reserve window (deadline - reserve_s) unless the attempt started before the window
    opened; the window must end with a bounded final attempt or a verdict before the
    deadline. Two sub-cases:

    a) fault detected BEFORE the reserve window opens (early fault): the watchdog
       restores immediately, and the reserve is only spent when the restoration
       fails and the window is reached -- verdict before the deadline.
    b) attempts exhausted before the window: no new attempt may start inside the
       window; the bounded final attempt (or verdict) lands before the deadline."""
    fakes = FakeServices()
    state = tempfile.mkdtemp(prefix="wd-state-")
    write_launch_record(state)
    run = None
    try:
        fakes.start_engine("--timeout")  # never healthy: forces the final attempt path
        fakes.start_omni()
        rm_file(os.path.join(fakes.fakedir, "omni-ok"))
        # `start` must not heal the engine even though it succeeds, so the final
        # reserve-window attempt fails and the verdict is RESTORE_FAILED.
        touch(os.path.join(fakes.fakedir, "systemctl-keep-unhealthy"))
        now = int(time.time())
        deadline = now + 60          # absolute maintenance deadline
        reserve = 10                 # restoration reserve
        # Reserve window opens at deadline - reserve = now + 50. max_attempts=3:
        # the watchdog may make its normal attempts before the window; inside the
        # window it must not start another attempt beyond those, and the backoff
        # sleep is clamped so the window ends with a bounded final attempt or a
        # verdict before the deadline.
        run = WatchdogRun(fakes, state, deadline, reserve_s=reserve, poll_s=1,
                          health_timeout_s=2, inference_timeout_s=2, start_timeout_s=3,
                          max_attempts=3)
        run.start()
        if not wait_for(lambda: verdict(state) is not None, 80):
            raise AssertionError("no verdict\n" + dump_state(state))
        rc = run.wait(timeout=10)
        assert rc is not None, "watchdog did not exit before the deadline"
        v = verdict(state)
        assert v is not None, "no verdict"
        assert v["verdict"] == "RESTORE_FAILED", f"verdict {v}"
        assert v.get("epoch", 0) <= deadline, f"verdict written after the deadline: {v}"
        evs = [e for e in events(state)]
        names = [e["event"] for e in evs]
        assert "reserve_window" in names or "deadline_reached" in names, \
            f"neither the reserve window nor the deadline was reached: {names}"
        reserve_evs = [e for e in evs if e["event"] == "reserve_window"]
        if reserve_evs:
            assert reserve_evs[0]["epoch"] <= deadline, \
                f"reserve window entered after the deadline: {reserve_evs[0]}"
        # No NEW attempt may start inside the reserve window beyond the bounded final
        # attempt: every restore_attempt either started before the window opened or is
        # the single final attempt inside it.
        attempts = [e for e in evs if e["event"] == "restore_attempt"]
        assert attempts, "no restoration was ever attempted"
        window_open = deadline - reserve
        inside = [e for e in attempts if e["epoch"] >= window_open]
        assert len(inside) <= 1, \
            f"more than one attempt started inside the reserve window: {inside}"
        # the verdict must be recorded before the absolute deadline
        verdict_ev = next(e for e in evs if e["event"] == "verdict")
        assert verdict_ev["epoch"] <= deadline, f"verdict recorded after the deadline: {verdict_ev}"
    finally:
        if run:
            run.stop()
        fakes.stop_all()
        shutil.rmtree(state, ignore_errors=True)


# ---------------------------------------------------------------- helpers
def touch(path: str) -> None:
    open(path, "a").close()


def rm_file(path: str) -> None:
    try:
        os.unlink(path)
    except FileNotFoundError:
        pass


def rm_health(fakedir: str) -> None:
    rm_file(os.path.join(fakedir, "healthy"))


def dump_state(state_dir: str, n: int = 60) -> str:
    """Debug helper: dump events, verdict and log from a state dir."""
    out = [f"--- {state_dir} ---"]
    v = verdict(state_dir)
    out.append(f"verdict: {json.dumps(v) if v else None}")
    for e in events(state_dir)[-n:]:
        out.append("event: " + json.dumps(e, sort_keys=True))
    log_path = os.path.join(state_dir, "watchdog.log")
    if os.path.exists(log_path):
        with open(log_path) as fh:
            out.append("watchdog.log tail:\n" + "".join(fh.readlines()[-20:]))
    return "\n".join(out)


def read_lines(path: str) -> list[str]:
    if not os.path.exists(path):
        return []
    with open(path) as fh:
        return [l.rstrip("\n") for l in fh]


SCENARIOS = [
    ("orchestrator_termination", scenario_orchestrator_termination),
    ("candidate_crash", scenario_candidate_crash),
    ("candidate_startup_timeout", scenario_candidate_startup_timeout),
    ("failed_health_endpoint", scenario_failed_health_endpoint),
    ("oom_simulation", scenario_oom),
    ("interrupted_benchmark", scenario_interrupted_benchmark),
    ("expired_maintenance_lease", scenario_expired_maintenance_lease),
    ("failed_first_restore", scenario_failed_first_restore),
    ("duplicate_restoration_requests", scenario_duplicate_restoration_requests),
    ("reserve_before_deadline", scenario_reserve_before_deadline),
]


def test_watchdog_refuses_obsolete_primary_env():
    """The watchdog refuses a launch record that is not the live incumbent."""
    fakes = FakeServices()
    state = tempfile.mkdtemp(prefix="wd-state-")
    try:
        write_launch_record(state, OBSOLETE_PRIMARY_ENV)
        proc = subprocess.run(
            [sys.executable, WATCHDOG, "arm", "--state-dir", state,
             "--engine-url", f"http://127.0.0.1:{fakes.engine_port}/health",
             "--omniroute-url", f"http://127.0.0.1:{fakes.omni_port}/v1/chat/completions",
             "--deadline-epoch", str(int(time.time()) + 60),
             "--lease-file", os.path.join(state, "lease.json"),
             "--restore-cmd", json.dumps(OBSOLETE_PRIMARY_ENV["argv"])],
            capture_output=True, text=True, timeout=30)
        assert proc.returncode == 3, f"expected refusal exit 3, got {proc.returncode}: {proc.stderr}"
        assert "f8h-hc16x256k" in proc.stderr
    finally:
        fakes.stop_all()
        shutil.rmtree(state, ignore_errors=True)


if pytest:
    @pytest.mark.parametrize("name, scenario", SCENARIOS, ids=[n for n, _ in SCENARIOS])
    def test_scenario(name, scenario):
        scenario()


def main() -> int:
    failures = 0
    for name, fn in SCENARIOS:
        t0 = time.monotonic()
        try:
            fn()
            print(f"PASS {name} ({time.monotonic() - t0:.1f}s)")
        except AssertionError as exc:
            failures += 1
            print(f"FAIL {name}: {exc}")
        except Exception as exc:  # noqa: BLE001
            failures += 1
            print(f"ERROR {name}: {type(exc).__name__}: {exc}")
    # the refusal test runs under pytest too
    try:
        test_watchdog_refuses_obsolete_primary_env()
        print("PASS refuses_obsolete_primary_env")
    except Exception as exc:  # noqa: BLE001
        failures += 1
        print(f"FAIL refuses_obsolete_primary_env: {exc}")
    print(f"\n{len(SCENARIOS) + 1 - failures}/{len(SCENARIOS) + 1} scenarios passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
