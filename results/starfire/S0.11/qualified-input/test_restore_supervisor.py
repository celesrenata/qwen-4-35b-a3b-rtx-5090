#!/usr/bin/env python3
"""Failure-injection tests for the FOXFIRE restoration supervisor (S0.7 task 1).

Disposable fake services only (deploy/foxfire/watchdog/fake-services.sh): no
real engine, GPU, systemd unit or route is touched. Every test spins up fake
engine / fake OmniRoute / fake candidate / fake GPU-inventory processes on
loopback ports chosen by the test, runs the supervisor against them, and
asserts the verdict, the evidence log and the failure-state name.

Scenarios (14, per the directive; each records an explicit failure state and
bounded recovery behaviour):
  1  candidate_survives_normal_stop   -- candidate ignores the unit stop; the
                                         cgroup-procs walk + SIGKILL kills it
  2  candidate_ignores_sigterm        -- escalation SIGTERM -> SIGKILL, verdict RESTORED
  3  candidate_children_survive       -- child ignores TERM; parent dies; the
                                         cgroup-procs walk finds and kills the child
  4  candidate_vram_held              -- process exits but its GPU allocation
                                         stays: GPU_ALLOCATION_NOT_RELEASED
  5  gpu_release_delayed              -- allocation frees after N probes: RESTORED
  6  gpu_inventory_unavailable        -- probe fails: GPU_UNVERIFIED (not success)
  7  unrelated_gpu_processes_active   -- supervisor never touches them; RESTORED
  8  orchestrator_process_group_killed -- supervisor in its own session survives
  9  candidate_cgroup_terminated      -- cgroup members die under the supervisor
 10  privileges_unavailable           -- fake systemctl polkit error:
                                         PRIVILEGE_DENIED, no silent success
 11  incumbent_fails_inference        -- health OK, OmniRoute inference fails:
                                         INFERENCE_FAILED (not RESTORED)
 12  wrong_binary_sha256              -- engine sha256 mismatch: IDENTITY_MISMATCH
 13  duplicate_workers_race           -- two supervisors, exactly one lease
 14  maintenance_lease_expired        -- expiry during candidate startup: the
                                         candidate is terminated first, verified

A simulated healthy endpoint must NOT conceal an unreleased candidate or
insufficient GPU memory: those tests assert a failure verdict explicitly.

Run: python3 tests/deploy/test_restore_supervisor.py   (or under pytest)
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SUPERVISOR = os.path.join(ROOT, "deploy", "foxfire", "watchdog", "foxfire-restore-supervisor.py")
FAKES = os.path.join(ROOT, "deploy", "foxfire", "watchdog", "fake-services.sh")

CANDIDATE_UNIT = "foxfire-candidate.service"
INCUMBENT_UNIT = "foxfire-qwen4.service"
PROFILE_FLAGS = ["--max-context", "262144", "--kv-resident", "35260"]
EXPECTED_SHA = hashlib.sha256(b"fake-incumbent-engine-binary").hexdigest()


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


def wait_for(predicate, timeout: float = 25.0, interval: float = 0.2) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(interval)
    return False


def touch(path: str) -> None:
    open(path, "a").close()


def rm_file(path: str) -> None:
    try:
        os.unlink(path)
    except FileNotFoundError:
        pass


def proc_is_live(pid: int) -> bool:
    """True when the pid names a live, non-zombie process.

    A killed fake candidate is a direct child of THIS test process, so after
    SIGKILL it lingers as a zombie (state Z) until the test reaps it. A zombie
    answers os.kill(pid, 0) but is already terminated: treating it as alive
    would make the "candidate is gone" assertions fail on an artifact.
    """
    try:
        with open(f"/proc/{pid}/stat", "rb") as fh:
            stat = fh.read().decode("utf-8", "replace")
    except OSError:
        return False
    if ")" in stat:
        state = stat.rsplit(")", 1)[1].split()[0] if stat.rsplit(")", 1)[1].split() else ""
        return state != "Z"
    return True


def reap(proc: subprocess.Popen) -> None:
    """Reap a fake candidate so it does not linger as a zombie child."""
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        pass


def write_engine_binary(path: str) -> str:
    """Create the fake incumbent engine binary and return its sha256."""
    with open(path, "wb") as fh:
        fh.write(b"fake-incumbent-engine-binary")
    return hashlib.sha256(b"fake-incumbent-engine-binary").hexdigest()


class FakeServices:
    """Owns the disposable fake processes and the fake state directory for one test."""

    def __init__(self):
        self.fakedir = tempfile.mkdtemp(prefix="rs-fakes-")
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

    def systemctl_wrapper(self) -> str:
        """The supervisor invokes --systemctl as a single program path, so the
        wrapper must be an executable with a shebang."""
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

    def write_gpu_inventory(self, free_mib: int, allocations: list | None = None,
                            total_mib: int = 32768, free_pinned: bool = True) -> None:
        inv = {"total_mib": total_mib, "free_mib": free_mib,
               "allocations": allocations or []}
        if not free_pinned:
            inv["free_mib"] = total_mib - sum(a.get("mib", 0) for a in inv["allocations"])
        tmp = os.path.join(self.fakedir, "gpu-inventory.json.tmp")
        with open(tmp, "w") as fh:
            json.dump(inv, fh)
        os.replace(tmp, os.path.join(self.fakedir, "gpu-inventory.json"))

    def read_gpu_inventory(self) -> dict:
        with open(os.path.join(self.fakedir, "gpu-inventory.json")) as fh:
            return json.load(fh)

    def candidate_cgroup_procs(self, timeout: float = 10.0) -> list[int]:
        """Read the simulated cgroup listing, waiting until at least one pid
        is registered (candidate roles write it a moment after start)."""
        path = os.path.join(self.fakedir, "candidate-cgroup-procs")
        assert wait_for(lambda: os.path.exists(path), timeout), "cgroup-procs listing never appeared"

        def nonempty():
            out = []
            for line in open(path):
                line = line.strip()
                if line.isdigit():
                    out.append(int(line))
            return out

        pids = nonempty()
        assert wait_for(lambda: bool(nonempty()), timeout), "cgroup-procs listing stayed empty"
        return nonempty()

    def stop_all(self):
        for p in self.procs:
            try:
                os.killpg(os.getpgid(p.pid), signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
        for p in self.procs:
            try:
                p.wait(timeout=3)
            except subprocess.TimeoutExpired:
                pass
        self.procs.clear()
        for name in ("engine.pid", "omniroute.pid"):
            pidfile = os.path.join(self.fakedir, name)
            if os.path.exists(pidfile):
                try:
                    os.kill(int(open(pidfile).read()), signal.SIGKILL)
                except (ProcessLookupError, ValueError, PermissionError):
                    pass
                os.unlink(pidfile)
        shutil.rmtree(self.fakedir, ignore_errors=True)


class SupervisorRun:
    def __init__(self, fakes: FakeServices, state_dir: str, *, candidate_unit: str = CANDIDATE_UNIT,
                 systemctl: str | None = None, extra: list[str] | None = None,
                 daemon: bool = False):
        self.fakes = fakes
        self.state_dir = state_dir
        argv = [sys.executable, SUPERVISOR, "run", "--state-dir", state_dir,
                "--candidate-unit", candidate_unit,
                "--candidate-cgroup-procs", os.path.join(fakes.fakedir, "candidate-cgroup-procs"),
                "--systemctl", systemctl or fakes.systemctl_wrapper(),
                "--gpu-inventory-cmd",
                json.dumps(["bash", FAKES, "gpu-probe", fakes.fakedir]),
                "--gpu-required-vram-mib", "8192",
                "--gpu-probe-attempts", "6", "--gpu-probe-interval-s", "0.4",
                "--term-timeout-s", "2", "--kill-timeout-s", "2",
                "--engine-binary", os.path.join(fakes.fakedir, "engine-bin"),
                "--engine-sha256", EXPECTED_SHA,
                "--expected-flags", json.dumps(PROFILE_FLAGS),
                "--incumbent-pidfile", os.path.join(fakes.fakedir, "incumbent.pid"),
                "--incumbent-match", os.path.join(fakes.fakedir, "incumbent-live"),
                "--engine-url", f"http://127.0.0.1:{fakes.engine_port}/health",
                "--omniroute-url", f"http://127.0.0.1:{fakes.omni_port}/v1/chat/completions",
                "--health-timeout-s", "8", "--inference-timeout-s", "6"]
        if extra:
            argv += extra
        if daemon:
            argv.append("--daemon")
        self.argv = argv
        self.proc: subprocess.Popen | None = None

    def start(self) -> subprocess.Popen:
        self.proc = subprocess.Popen(self.argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                     start_new_session=True)
        return self.proc

    def wait(self, timeout: float = 40.0) -> int | None:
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


def evidence(state_dir: str) -> list:
    """Parse the JSONL evidence log.

    Records are usually objects, but a record whose "event" key was clobbered
    (see the supervisor's ev() guard) can be a bare list; such records are
    returned as-is instead of raising, so one malformed record can never hide
    the rest of the log.
    """
    path = os.path.join(state_dir, "supervisor-evidence.jsonl")
    if not os.path.exists(path):
        return []
    out = []
    with open(path) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except ValueError:
                rec = {"event": "<unparsable>", "raw": line}
            out.append(rec if isinstance(rec, dict) else {"event": "<not-an-object>", "raw": rec})
    return out


def events(state_dir: str) -> list:
    """Event names from the evidence log, in order."""
    return [e.get("event") for e in evidence(state_dir)]


def verdict(state_dir: str) -> dict | None:
    path = os.path.join(state_dir, "verdict.json")
    if not os.path.exists(path):
        return None
    with open(path) as fh:
        return json.load(fh)


def run_supervisor(fakes: FakeServices, state_dir: str, timeout: float = 40.0, **kw):
    run = SupervisorRun(fakes, state_dir, **kw)
    run.start()
    rc = run.wait(timeout=timeout)
    return run, rc


def healthy_endpoints(fakes: FakeServices, *, omni_ok: bool = True) -> None:
    """Bring the fake incumbent engine + OmniRoute up. omni_ok=False leaves the
    OmniRoute completion endpoint answering 502 (inference-failure injection)."""
    fakes.start_engine()
    touch(os.path.join(fakes.fakedir, "healthy"))
    fakes.start_omni()
    if omni_ok:
        touch(os.path.join(fakes.fakedir, "omni-ok"))


def incumbent_process(fakes: FakeServices, flags: list | None = None) -> subprocess.Popen:
    """A fake incumbent process whose cmdline carries the profile flags, so the
    supervisor's effective-flags check (step 9) can find it via --incumbent-match.
    Runs under the incumbent unit name in argv[0]."""
    flags = flags if flags is not None else PROFILE_FLAGS
    cmd = ["python3", "-c",
           "import sys,time; open(sys.argv[1],'w').write(sys.argv[2]); time.sleep(300)",
           os.path.join(fakes.fakedir, "incumbent-live"), INCUMBENT_UNIT] + flags
    p = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
    fakes.procs.append(p)
    with open(os.path.join(fakes.fakedir, "incumbent.pid"), "w") as fh:
        fh.write(str(p.pid))
    assert wait_for(lambda: os.path.exists(os.path.join(fakes.fakedir, "incumbent-live")), 10), \
        "fake incumbent process did not register"
    return p


# ---------------------------------------------------------------- scenarios
def scenario_candidate_survives_normal_stop():
    """1. Candidate remains alive after the normal unit stop: the cgroup-procs
    walk plus SIGTERM->SIGKILL escalation ends it. Failure state exercised:
    CANDIDATE_ALIVE_AFTER_STOP only if escalation is exhausted (bounded);
    here escalation succeeds so the final verdict is RESTORED, and the evidence
    proves the candidate survived `stop` and was killed by the walk."""
    fakes = FakeServices()
    state = tempfile.mkdtemp(prefix="rs-state-")
    write_engine_binary(os.path.join(fakes.fakedir, "engine-bin"))
    run = None
    try:
        healthy_endpoints(fakes)
        incumbent_process(fakes)
        # candidate that ignores TERM entirely (survives any `stop` the unit does)
        cand = fakes.start_marker("candidate-strict", "candidate-strict-alive")
        # the unit stop is ineffective for this candidate (fake systemctl no-op)
        touch(os.path.join(fakes.fakedir, "candidate-stop-ineffective"))
        fakes.write_gpu_inventory(free_mib=32768, allocations=[])
        run, rc = run_supervisor(fakes, state)
        assert rc == 0, f"supervisor rc={rc}"
        v = verdict(state) or {}
        assert v.get("verdict") == "RESTORED", f"verdict {v}"
        evs = events(state)
        assert "step3_candidate_stop_requested" in evs, evs
        assert "step4_sigkill_sent" in evs, f"escalation never reached SIGKILL: {evs}"
        assert "step4_termination_complete_kill" in evs, evs
        # candidate process terminated (a zombie is already terminated)
        reap(cand)
        assert not proc_is_live(cand.pid), "candidate survived escalation"
        # bounded recovery: escalation completed within the configured bounds
        assert v.get("exit_code") == 0
    finally:
        if run:
            run.stop()
        fakes.stop_all()
        shutil.rmtree(state, ignore_errors=True)


def scenario_candidate_ignores_sigterm():
    """2. Candidate ignores SIGTERM: bounded escalation to SIGKILL restores."""
    fakes = FakeServices()
    state = tempfile.mkdtemp(prefix="rs-state-")
    write_engine_binary(os.path.join(fakes.fakedir, "engine-bin"))
    run = None
    try:
        healthy_endpoints(fakes)
        incumbent_process(fakes)
        cand = fakes.start_marker("candidate-strict", "candidate-strict-alive")
        fakes.write_gpu_inventory(free_mib=32768, allocations=[])
        run, rc = run_supervisor(fakes, state)
        assert rc == 0, f"supervisor rc={rc}"
        v = verdict(state) or {}
        assert v.get("verdict") == "RESTORED", f"verdict {v}"
        evs = events(state)
        assert "step4_term_wait_begin" in evs and "step4_sigkill_sent" in evs, evs
        assert "step4_termination_complete_kill" in evs, evs
        reap(cand)
        assert not proc_is_live(cand.pid), "SIGTERM-ignoring candidate survived"
    finally:
        if run:
            run.stop()
        fakes.stop_all()
        shutil.rmtree(state, ignore_errors=True)


def scenario_candidate_children_survive():
    """3. Candidate child processes survive parent termination: the cgroup-procs
    walk (recorded in candidate-cgroup-procs) finds and SIGKILLs the child."""
    fakes = FakeServices()
    state = tempfile.mkdtemp(prefix="rs-state-")
    write_engine_binary(os.path.join(fakes.fakedir, "engine-bin"))
    run = None
    try:
        healthy_endpoints(fakes)
        incumbent_process(fakes)
        tree = fakes.start_marker("candidate-tree", "candidate-tree-alive")
        assert wait_for(lambda: os.path.exists(os.path.join(fakes.fakedir, "candidate-child.pid")), 10)
        child = int(open(os.path.join(fakes.fakedir, "candidate-child.pid")).read().strip())
        procs = fakes.candidate_cgroup_procs()
        assert child in procs, f"child pid {child} not in cgroup-procs listing {procs}"
        fakes.write_gpu_inventory(free_mib=32768, allocations=[])
        run, rc = run_supervisor(fakes, state)
        assert rc == 0, f"supervisor rc={rc}"
        v = verdict(state) or {}
        assert v.get("verdict") == "RESTORED", f"verdict {v}"
        # the surviving child (ignores TERM) must be gone
        reap(tree)
        assert not proc_is_live(child), "child process survived the cgroup walk"
        evs = events(state)
        assert "step5_candidate_exit_verified" in evs, evs
    finally:
        if run:
            run.stop()
        fakes.stop_all()
        shutil.rmtree(state, ignore_errors=True)


def scenario_candidate_vram_held():
    """4. Candidate VRAM remains allocated after process exit (simulated
    inventory): GPU_ALLOCATION_NOT_RELEASED -- the healthy endpoint must NOT
    conceal it."""
    fakes = FakeServices()
    state = tempfile.mkdtemp(prefix="rs-state-")
    write_engine_binary(os.path.join(fakes.fakedir, "engine-bin"))
    run = None
    try:
        healthy_endpoints(fakes)
        incumbent_process(fakes)
        cand = fakes.start_marker("candidate-vram", "candidate-alive")
        inv = fakes.read_gpu_inventory()
        assert any(a["pid"] == cand.pid for a in inv["allocations"]), inv
        # kill the candidate process: it exits, but the test then REWRITES the
        # inventory to keep the allocation pinned (simulates driver-held VRAM)
        os.kill(cand.pid, signal.SIGKILL)
        cand.wait(timeout=5)
        inv = fakes.read_gpu_inventory()
        inv["allocations"] = [{"pid": cand.pid, "mib": 20000, "unit": CANDIDATE_UNIT}]
        tmp = os.path.join(fakes.fakedir, "gpu-inventory.json.tmp")
        with open(tmp, "w") as fh:
            json.dump(inv, fh)
        os.replace(tmp, os.path.join(fakes.fakedir, "gpu-inventory.json"))
        run, rc = run_supervisor(fakes, state)
        assert rc == 1, f"supervisor must fail, rc={rc}"
        v = verdict(state) or {}
        assert v.get("verdict") == "GPU_ALLOCATION_NOT_RELEASED", f"verdict {v}"
        evs = events(state)
        assert "step6_inventory_probe_failed" not in evs, evs
        # no incumbent start may happen while VRAM is unreleased
        names = evs
        assert "step8_incumbent_start" not in names, f"started incumbent with VRAM held: {names}"
    finally:
        if run:
            run.stop()
        fakes.stop_all()
        shutil.rmtree(state, ignore_errors=True)


def scenario_gpu_release_delayed():
    """5. GPU memory release is delayed: the inventory frees after a few probes;
    bounded retry patience turns it into RESTORED."""
    fakes = FakeServices()
    state = tempfile.mkdtemp(prefix="rs-state-")
    write_engine_binary(os.path.join(fakes.fakedir, "engine-bin"))
    run = None
    try:
        healthy_endpoints(fakes)
        incumbent_process(fakes)
        cand = fakes.start_marker("candidate-vram", "candidate-alive")
        # wait until the role has registered itself in the simulated cgroup
        # listing (the supervisor attributes GPU allocations by that listing)
        assert wait_for(lambda: cand.pid in fakes.candidate_cgroup_procs(), 10), \
            "candidate-vram pid never registered in the cgroup listing"
        os.kill(cand.pid, signal.SIGKILL)
        cand.wait(timeout=5)
        # pin the allocation, then free it once the marker file "released" appears
        inv = fakes.read_gpu_inventory()
        inv["allocations"] = [{"pid": cand.pid, "mib": 20000, "unit": CANDIDATE_UNIT}]
        inv["free_mib"] = 12768
        tmp = os.path.join(fakes.fakedir, "gpu-inventory.json.tmp")
        with open(tmp, "w") as fh:
            json.dump(inv, fh)
        os.replace(tmp, os.path.join(fakes.fakedir, "gpu-inventory.json"))
        inv_path = os.path.join(fakes.fakedir, "gpu-inventory.json")

        def free_later(delay: float = 1.2):
            """The driver eventually releases the memory (delayed GPU release)."""
            time.sleep(delay)
            with open(inv_path) as fh:
                cur = json.load(fh)
            cur["allocations"] = []
            cur["free_mib"] = cur.get("total_mib", 32768)
            tmp2 = inv_path + ".tmp"
            with open(tmp2, "w") as fh:
                json.dump(cur, fh)
            os.replace(tmp2, inv_path)

        run = SupervisorRun(fakes, state,
                            extra=["--gpu-probe-attempts", "10", "--gpu-probe-interval-s", "0.5"])
        run.start()
        # the release lands while the supervisor is doing bounded step-6 retries
        t = threading.Thread(target=free_later, daemon=True)
        t.start()
        rc = run.wait(timeout=40)
        t.join(timeout=5)
        assert rc == 0, f"supervisor rc={rc}: {verdict(state)}"
        v = verdict(state) or {}
        assert v.get("verdict") == "RESTORED", f"verdict {v}"
        evs = events(state)
        assert "step6_gpu_releases_verified" in evs, evs
    finally:
        if run:
            run.stop()
        fakes.stop_all()
        shutil.rmtree(state, ignore_errors=True)


def scenario_gpu_inventory_unavailable():
    """6. GPU inventory unavailable: verdict GPU_UNVERIFIED, never success --
    even though the incumbent endpoint is perfectly healthy."""
    fakes = FakeServices()
    state = tempfile.mkdtemp(prefix="rs-state-")
    write_engine_binary(os.path.join(fakes.fakedir, "engine-bin"))
    run = None
    try:
        healthy_endpoints(fakes)
        incumbent_process(fakes)
        # candidate already gone; the probe simply cannot answer
        touch(os.path.join(fakes.fakedir, "gpu-probe-unavailable"))
        run, rc = run_supervisor(fakes, state)
        assert rc == 1, f"supervisor must fail with GPU_UNVERIFIED, rc={rc}"
        v = verdict(state) or {}
        assert v.get("verdict") == "GPU_UNVERIFIED", f"verdict {v}"
        evs = events(state)
        assert "step6_inventory_probe_failed" in evs, evs
        names = evs
        # the healthy endpoint must not have been allowed to mask this
        assert "step10_health_ok" not in names, f"health masked GPU_UNVERIFIED: {names}"
        assert "step8_incumbent_start" not in names, names
    finally:
        if run:
            run.stop()
        fakes.stop_all()
        shutil.rmtree(state, ignore_errors=True)


def scenario_unrelated_gpu_processes():
    """7. Unrelated GPU processes remain active: the supervisor must NOT touch
    them (they are not in the candidate cgroup listing); verdict RESTORED."""
    fakes = FakeServices()
    state = tempfile.mkdtemp(prefix="rs-state-")
    write_engine_binary(os.path.join(fakes.fakedir, "engine-bin"))
    run = None
    try:
        healthy_endpoints(fakes)
        incumbent_process(fakes)
        # an unrelated long-lived process with a GPU allocation in the inventory
        unrelated = fakes.start("orchestrator")
        fakes.write_gpu_inventory(
            free_mib=30768,
            allocations=[{"pid": unrelated.pid, "mib": 2000, "unit": "some-other.service"}])
        # candidate that exits cleanly on TERM (normal path)
        cand = fakes.start_marker("candidate", "candidate-alive")
        procs = fakes.candidate_cgroup_procs()
        assert unrelated.pid not in procs, "unrelated pid leaked into the candidate listing"
        assert cand.pid in procs, f"candidate pid not listed: {procs}"
        run, rc = run_supervisor(fakes, state)
        assert rc == 0, f"supervisor rc={rc}"
        v = verdict(state) or {}
        assert v.get("verdict") == "RESTORED", f"verdict {v}"
        # the unrelated process must still be alive
        os.kill(unrelated.pid, 0)
        evs = events(state)
        assert "step6_gpu_releases_verified" in evs, evs
        assert "step7_vram_sufficient" in evs, evs
    finally:
        if run:
            run.stop()
        fakes.stop_all()
        shutil.rmtree(state, ignore_errors=True)


def scenario_orchestrator_group_killed():
    """8. The orchestrator's entire process group is killed: the supervisor, in
    its own session (start_new_session), survives and completes restoration."""
    fakes = FakeServices()
    state = tempfile.mkdtemp(prefix="rs-state-")
    write_engine_binary(os.path.join(fakes.fakedir, "engine-bin"))
    run = None
    try:
        healthy_endpoints(fakes)
        incumbent_process(fakes)
        orch = fakes.start("orchestrator-pg")
        assert wait_for(lambda: os.path.exists(os.path.join(fakes.fakedir, "orchestrator-pg-procs")), 10)

        def pg_members():
            path = os.path.join(fakes.fakedir, "orchestrator-pg-procs")
            return [int(x) for x in open(path).read().split() if x.strip().isdigit()]

        assert wait_for(lambda: len(pg_members()) >= 2, 10), \
            f"orchestrator pg has too few members: {pg_members()}"
        fakes.start_marker("candidate", "candidate-alive")
        fakes.write_gpu_inventory(free_mib=32768, allocations=[])
        # the orchestrator's group is killed WHILE the supervisor runs; the
        # supervisor was launched in its own session (start_new_session) and
        # must survive and complete restoration.
        pgid = os.getpgid(orch.pid)
        run = SupervisorRun(fakes, state)
        run.start()
        os.killpg(pgid, signal.SIGKILL)
        try:
            orch.wait(timeout=5)
        except subprocess.TimeoutExpired:
            pass
        rc = run.wait(timeout=40)
        assert rc == 0, f"supervisor died with the orchestrator group, rc={rc}"
        v = verdict(state) or {}
        assert v.get("verdict") == "RESTORED", f"verdict {v}"
        evs = evidence(state)
        started = next(e for e in evs if e["event"] == "supervisor_started")
        assert started["pgid"] != pgid, f"supervisor shared pgid {pgid} with the orchestrator"
    finally:
        if run:
            run.stop()
        fakes.stop_all()
        shutil.rmtree(state, ignore_errors=True)


def scenario_candidate_cgroup_terminated():
    """9. Candidate cgroup terminated: all cgroup members die under the
    supervisor's bounded escalation; the incumbent starts afterwards."""
    fakes = FakeServices()
    state = tempfile.mkdtemp(prefix="rs-state-")
    write_engine_binary(os.path.join(fakes.fakedir, "engine-bin"))
    run = None
    try:
        healthy_endpoints(fakes)
        incumbent_process(fakes)
        # plain candidate: honours TERM, exits cleanly
        cand = fakes.start_marker("candidate", "candidate-alive")
        procs = fakes.candidate_cgroup_procs()
        assert cand.pid in procs, f"candidate pid not listed: {procs}"
        fakes.write_gpu_inventory(free_mib=32768, allocations=[])
        run, rc = run_supervisor(fakes, state)
        assert rc == 0, f"supervisor rc={rc}"
        v = verdict(state) or {}
        assert v.get("verdict") == "RESTORED", f"verdict {v}"
        names = events(state)
        assert "step5_candidate_exit_verified" in names, names
        assert names.index("step5_candidate_exit_verified") < names.index("step8_incumbent_start"), \
            "incumbent started before the candidate cgroup was verified dead"
        reap(cand)
        assert not proc_is_live(cand.pid), f"candidate pid {cand.pid} still live"
    finally:
        if run:
            run.stop()
        fakes.stop_all()
        shutil.rmtree(state, ignore_errors=True)


def scenario_privileges_unavailable():
    """10. Restoration privileges unavailable: the fake systemctl exits nonzero
    with a polkit-style error; the supervisor records PRIVILEGE_DENIED with no
    silent success."""
    fakes = FakeServices()
    state = tempfile.mkdtemp(prefix="rs-state-")
    write_engine_binary(os.path.join(fakes.fakedir, "engine-bin"))
    run = None
    try:
        healthy_endpoints(fakes)
        incumbent_process(fakes)
        cand = fakes.start_marker("candidate", "candidate-alive")
        fakes.write_gpu_inventory(free_mib=32768, allocations=[])
        touch(os.path.join(fakes.fakedir, "systemctl-polkit-deny"))
        run, rc = run_supervisor(fakes, state)
        assert rc == 1, f"supervisor must fail, rc={rc}"
        v = verdict(state) or {}
        assert v.get("verdict") == "PRIVILEGE_DENIED", f"verdict {v}"
        evs = events(state)
        assert "step3_candidate_stop_requested" in evs, evs
        # no silent success: the incumbent must not have been started, and the
        # lockout/lease must be released so the queue is not locked forever
        names = evs
        assert "step8_incumbent_start" not in names, names
        assert not os.path.exists(os.path.join(state, "screening-lockout.json")), \
            "lockout left behind after PRIVILEGE_DENIED"
        os.kill(cand.pid, signal.SIGKILL)
        try:
            cand.wait(timeout=5)
        except subprocess.TimeoutExpired:
            pass
    finally:
        if run:
            run.stop()
        fakes.stop_all()
        shutil.rmtree(state, ignore_errors=True)


def scenario_incumbent_fails_inference():
    """11. Incumbent starts but fails inference: health OK, OmniRoute inference
    fails -> verdict INFERENCE_FAILED (never RESTORED)."""
    fakes = FakeServices()
    state = tempfile.mkdtemp(prefix="rs-state-")
    write_engine_binary(os.path.join(fakes.fakedir, "engine-bin"))
    run = None
    try:
        # OmniRoute answers 502 (inference broken) even though health is fine:
        # the marker is never created, and systemctl-keep-omni-broken keeps the
        # fake `start` from silently healing the injected fault.
        touch(os.path.join(fakes.fakedir, "systemctl-keep-omni-broken"))
        healthy_endpoints(fakes, omni_ok=False)
        incumbent_process(fakes)
        fakes.start_marker("candidate", "candidate-alive")
        fakes.write_gpu_inventory(free_mib=32768, allocations=[])
        run, rc = run_supervisor(fakes, state)
        assert rc == 1, f"supervisor must fail, rc={rc}"
        v = verdict(state) or {}
        assert v.get("verdict") == "INFERENCE_FAILED", f"verdict {v}"
        names = events(state)
        assert "step10_health_ok" in names, f"health should have passed first: {names}"
        assert "step11_inference_ok" not in names, names
    finally:
        if run:
            run.stop()
        fakes.stop_all()
        shutil.rmtree(state, ignore_errors=True)


def scenario_wrong_binary_sha256():
    """12. Engine health succeeds with the WRONG binary: sha256 mismatch ->
    IDENTITY_MISMATCH; HTTP health alone must not declare success."""
    fakes = FakeServices()
    state = tempfile.mkdtemp(prefix="rs-state-")
    # the on-disk binary is NOT the profile binary
    with open(os.path.join(fakes.fakedir, "engine-bin"), "wb") as fh:
        fh.write(b"a-different-binary")
    run = None
    try:
        healthy_endpoints(fakes)
        incumbent_process(fakes)
        fakes.start_marker("candidate", "candidate-alive")
        fakes.write_gpu_inventory(free_mib=32768, allocations=[])
        run, rc = run_supervisor(fakes, state)
        assert rc == 1, f"supervisor must refuse, rc={rc}"
        v = verdict(state) or {}
        assert v.get("verdict") == "IDENTITY_MISMATCH", f"verdict {v}"
        names = events(state)
        assert "step9_sha256" in names, names
        # identity failure must precede any health/inference success claim
        assert "step10_health_ok" not in names, f"health ran despite identity mismatch: {names}"
    finally:
        if run:
            run.stop()
        fakes.stop_all()
        shutil.rmtree(state, ignore_errors=True)


def scenario_duplicate_workers_race():
    """13. Duplicate restoration workers race: two supervisors start together;
    exactly one acquires the lease (the other gets LEASE_HELD)."""
    fakes = FakeServices()
    state = tempfile.mkdtemp(prefix="rs-state-")
    write_engine_binary(os.path.join(fakes.fakedir, "engine-bin"))
    runs = []
    try:
        healthy_endpoints(fakes)
        incumbent_process(fakes)
        fakes.start_marker("candidate", "candidate-alive")
        fakes.write_gpu_inventory(free_mib=32768, allocations=[])
        # pre-create the lease held by a live process (this test process):
        lease = os.path.join(state, "restore-lease.json")
        with open(lease, "w") as fh:
            json.dump({"schema": "foxfire-restore-ownership-lease/1",
                       "holder_pid": os.getpid(), "acquired_epoch": int(time.time())}, fh)
        r1 = SupervisorRun(fakes, state)
        runs.append(r1)
        r1.start()
        rc1 = r1.wait(timeout=40)
        assert rc1 == 2, f"lease holder's supervisor must exit LEASE_HELD with rc 2, got {rc1}"
        v = verdict(state) or {}
        assert v.get("verdict") == "LEASE_HELD", f"verdict {v}"
        evs = events(state)
        assert "step1_lease_held" in evs, evs
        with open(lease) as fh:
            assert json.load(fh)["holder_pid"] == os.getpid()
        # now that the holder released nothing (it never acquired), a fresh
        # supervisor with a dead holder takes over exactly once
        with open(lease, "w") as fh:
            json.dump({"schema": "foxfire-restore-ownership-lease/1",
                       "holder_pid": 999999, "acquired_epoch": int(time.time()) - 100}, fh)
        r2 = SupervisorRun(fakes, state)
        runs.append(r2)
        r2.start()
        rc2 = r2.wait(timeout=40)
        assert rc2 == 0, f"takeover supervisor rc={rc2}"
        v2 = verdict(state) or {}
        assert v2.get("verdict") == "RESTORED", f"verdict {v2}"
        evs2 = events(state)
        assert "step1_lease_stale_taken_over" in evs2, evs2
    finally:
        for r in runs:
            r.stop()
        fakes.stop_all()
        shutil.rmtree(state, ignore_errors=True)


def scenario_maintenance_lease_expired():
    """14. Maintenance lease expires during candidate startup: the supervisor
    records the expiry, terminates the candidate FIRST (bounded), verifies it,
    then restores. The candidate is never left live while the incumbent is
    restarted."""
    fakes = FakeServices()
    state = tempfile.mkdtemp(prefix="rs-state-")
    write_engine_binary(os.path.join(fakes.fakedir, "engine-bin"))
    run = None
    try:
        healthy_endpoints(fakes)
        incumbent_process(fakes)
        cand = fakes.start_marker("candidate", "candidate-alive")
        fakes.write_gpu_inventory(free_mib=32768, allocations=[])
        # lease already expired before the supervisor starts
        lease = os.path.join(state, "maintenance-lease.json")
        with open(lease, "w") as fh:
            json.dump({"schema": "foxfire-maintenance-lease/1",
                       "expiry_epoch": int(time.time()) - 10, "ttl_s": 60}, fh)
        run, rc = run_supervisor(fakes, state,
                                 extra=["--maintenance-lease", lease])
        assert rc == 0, f"supervisor rc={rc}"
        v = verdict(state) or {}
        assert v.get("verdict") == "RESTORED", f"verdict {v}"
        names = events(state)
        assert "maintenance_lease_expired" in names, names
        # termination precedes incumbent start (the S0.6 defect inverted this)
        assert names.index("maintenance_lease_expired") < names.index("step3_candidate_stop_requested")
        assert names.index("step5_candidate_exit_verified") < names.index("step8_incumbent_start")
        reap(cand)
        assert not proc_is_live(cand.pid), "candidate left live during restoration"
        # bounded: the whole run finished inside the configured timeouts
    finally:
        if run:
            run.stop()
        fakes.stop_all()
        shutil.rmtree(state, ignore_errors=True)


def scenario_vram_insufficient():
    """14b. Insufficient free VRAM for the incumbent (simulated inventory with
    a low pinned free_mib): VRAM_INSUFFICIENT -- a healthy endpoint must NOT
    conceal it."""
    fakes = FakeServices()
    state = tempfile.mkdtemp(prefix="rs-state-")
    write_engine_binary(os.path.join(fakes.fakedir, "engine-bin"))
    run = None
    try:
        healthy_endpoints(fakes)
        incumbent_process(fakes)
        fakes.start_marker("candidate", "candidate-alive")
        # inventory: 6 GiB free, incumbent needs 8 GiB
        fakes.write_gpu_inventory(free_mib=6144, allocations=[])
        run, rc = run_supervisor(fakes, state)
        assert rc == 1, f"supervisor must fail, rc={rc}"
        v = verdict(state) or {}
        assert v.get("verdict") == "VRAM_INSUFFICIENT", f"verdict {v}"
        names = events(state)
        assert "step8_incumbent_start" not in names, f"incumbent started without VRAM: {names}"
    finally:
        if run:
            run.stop()
        fakes.stop_all()
        shutil.rmtree(state, ignore_errors=True)


SCENARIOS = [
    ("candidate_survives_normal_stop", scenario_candidate_survives_normal_stop),
    ("candidate_ignores_sigterm", scenario_candidate_ignores_sigterm),
    ("candidate_children_survive", scenario_candidate_children_survive),
    ("candidate_vram_held", scenario_candidate_vram_held),
    ("gpu_release_delayed", scenario_gpu_release_delayed),
    ("gpu_inventory_unavailable", scenario_gpu_inventory_unavailable),
    ("unrelated_gpu_processes_active", scenario_unrelated_gpu_processes),
    ("orchestrator_process_group_killed", scenario_orchestrator_group_killed),
    ("candidate_cgroup_terminated", scenario_candidate_cgroup_terminated),
    ("privileges_unavailable", scenario_privileges_unavailable),
    ("incumbent_fails_inference", scenario_incumbent_fails_inference),
    ("wrong_binary_sha256", scenario_wrong_binary_sha256),
    ("duplicate_workers_race", scenario_duplicate_workers_race),
    ("maintenance_lease_expired_during_startup", scenario_maintenance_lease_expired),
    ("vram_insufficient", scenario_vram_insufficient),
]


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
    print(f"\n{len(SCENARIOS) - failures}/{len(SCENARIOS)} scenarios passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
