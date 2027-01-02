#!/usr/bin/env python3
"""FOXFIRE restoration supervisor (S0.7 task 1). Stdlib only. Python 3.10+.

An INDEPENDENT restoration executor. It runs OUTSIDE both the screening
orchestrator's and the candidate service's cgroups (launch it in its own
session/cgroup; it records its sid/pgid in the evidence log so the placement
is auditable), and it executes the exact 12-step restoration sequence with a
bounded, explicit failure state at every step:

  1  acquire exclusive restoration ownership (lease file, O_CREAT|O_EXCL +
     holder-pid liveness; a stale lease from a dead holder is taken over once)
  2  prevent further screening jobs from launching (write the screening
     lockout/gate file -- contract below)
  3  stop the candidate service AND its entire cgroup:
       systemctl stop <candidate-unit>
       cgroup-scoped kill: systemctl kill --kill-who=all <candidate-unit>
       plus a direct cgroup.procs walk (SIGTERM to every recorded member)
  4  bounded termination escalation: SIGTERM -> bounded wait -> SIGKILL ->
     bounded wait -> CANDIDATE_ALIVE_AFTER_STOP failure state; never loops
  5  verify candidate processes exited (pid + /proc/<pid>/cmdline check,
     not unit state alone)
  6  verify candidate GPU allocations released (GPU-inventory abstraction:
     a probe command that prints JSON, or the default nvidia-smi queries)
  7  verify sufficient free VRAM for the incumbent (threshold MiB against the
     inventory's free memory)
  8  start the exact incumbent service (unit name; identity/flags verified in
     step 9 -- HTTP health alone must NOT declare success)
  9  confirm incumbent EXECUTABLE IDENTITY (sha256 of the engine binary vs
     the profile's engineSha256) and EFFECTIVE FLAGS (running process cmdline
     vs the profile flags list)
 10  confirm engine health (HTTP)
 11  confirm actual inference through OmniRoute (fresh nonce per attempt,
     echoed in the completion body -- the existing watchdog nonce design)
 12  record restoration evidence (JSONL: every step, timestamps, outcomes)
     and release the lease

Hard constraints encoded here:
  * NEVER terminate unrelated GPU processes: the supervisor kills ONLY pids
    read from the candidate pidfile / the candidate unit's cgroup.procs walk
    (optionally filtered by --candidate-match on /proc/<pid>/cmdline). Pids
    that belong to anything else are never signalled.
  * NEVER use GPU reset (nvidia-smi --gpu-reset) as routine recovery. This
    tool has no GPU-reset code path at all; GPU reset is a MANUAL action and
    can only be recorded as a manual-action state by an operator.
  * A healthy HTTP endpoint alone never declares success: steps 9-11 are
    mandatory and a failure in any of them yields the corresponding failure
    state, never RESTORED.

Lockout/gate file contract (step 2):
  The supervisor atomically writes <lockout-file> with
    {"schema": "foxfire-screening-lockout/1", "active": true,
     "holder_pid": <pid>, "acquired_epoch": <epoch>, "expires_epoch": <epoch>}
  The screening orchestrator / gpuq runner MUST refuse to launch a new
  candidate job while this file exists and expires_epoch is in the future.
  The supervisor removes the file in step 12 and on every terminal failure
  path, so a failed restoration never leaves the screening queue locked out
  forever.

Ownership lease contract (step 1):
  <lease-file> is created O_CREAT|O_EXCL. A second concurrent supervisor
  finds the file, sees a LIVE holder pid, and exits with the explicit
  failure state LEASE_HELD (exit code 2) -- it never double-restores. If the
  holder pid is dead the lease is stale and is taken over exactly once.

Failure states (verdicts): RESTORED, LEASE_HELD, PRIVILEGE_DENIED,
  CANDIDATE_ALIVE_AFTER_STOP, CANDIDATE_PROC_STILL_ALIVE,
  GPU_ALLOCATION_NOT_RELEASED, GPU_UNVERIFIED, VRAM_INSUFFICIENT,
  MAINTENANCE_LEASE_EXPIRED (informational), START_FAILED, IDENTITY_MISMATCH,
  IDENTITY_UNVERIFIED, FLAG_MISMATCH, HEALTH_FAILED, INFERENCE_FAILED.

CLI:
  foxfire-restore-supervisor.py run --state-dir D
      [--candidate-unit U] [--incumbent-unit U] [--systemctl PROG]
      [--candidate-pidfile F] [--candidate-cgroup-procs F] [--candidate-match S]
      [--gpu-inventory-cmd JSON-argv] [--gpu-required-vram-mib N]
      [--gpu-probe-attempts N] [--gpu-probe-interval-s X]
      [--maintenance-lease F] [--lease-file F] [--lockout-file F]
      [--term-timeout-s N] [--kill-timeout-s N]
      [--engine-binary P] [--engine-sha256 S] [--expected-flags JSON]
      [--incumbent-pidfile F] [--incumbent-match S]
      [--engine-url URL] [--omniroute-url URL] [--model M] [--inference-prompt P]
      [--health-timeout-s N] [--inference-timeout-s N] [--daemon]

All internal waits use time.monotonic; wall-clock time is only used for lease
expiry epoch comparisons (the S0.6 wall-clock defect is not reproduced).
"""
from __future__ import annotations

import argparse
import errno
import hashlib
import json
import os
import signal
import subprocess
import sys
import time
import uuid

SCHEMA_EVIDENCE = "foxfire-restore-supervisor-evidence/1"
SCHEMA_VERDICT = "foxfire-restore-supervisor-verdict/1"
SCHEMA_LOCKOUT = "foxfire-screening-lockout/1"
SCHEMA_LEASE = "foxfire-restore-ownership-lease/1"

UNIT_INCUMBENT_DEFAULT = "foxfire-qwen4.service"
UNIT_CANDIDATE_DEFAULT = "foxfire-candidate.service"

# Explicit, bounded failure states. Each is recorded as a verdict AND as a
# terminal evidence event; none of them is ever reported as RESTORED.
FAILURE_STATES = (
    "PACK_MISMATCH", "STOP_FAILED",
    "LEASE_HELD",
    "PRIVILEGE_DENIED",
    "CANDIDATE_ALIVE_AFTER_STOP",
    "CANDIDATE_PROC_STILL_ALIVE",
    "GPU_ALLOCATION_NOT_RELEASED",
    "GPU_UNVERIFIED",
    "VRAM_INSUFFICIENT",
    "START_FAILED",
    "IDENTITY_MISMATCH",
    "IDENTITY_UNVERIFIED",
    "FLAG_MISMATCH",
    "HEALTH_FAILED",
    "INFERENCE_FAILED",
)

PRIVILEGE_DENIAL_MARKERS = ("authentication", "polkit", "access denied",
                            "not permitted", "not in the sudoers")


class RestoreFailure(Exception):
    """Terminal failure with an explicit failure-state name."""

    def __init__(self, state: str, detail: str):
        assert state in FAILURE_STATES, f"unknown failure state {state}"
        super().__init__(f"{state}: {detail}")
        self.state = state
        self.detail = detail


# ---------------------------------------------------------------- utilities
def now_epoch() -> int:
    return int(time.time())


def run_cmd(argv, timeout: float) -> tuple[int, str]:
    """Run a command; return (exit_code, stdout+stderr). Never raises on nonzero exit."""
    try:
        proc = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
        return proc.returncode, (proc.stdout or "") + (proc.stderr or "")
    except subprocess.TimeoutExpired:
        return 124, "timeout"
    except OSError as exc:
        return 127, str(exc)


def write_json_atomic(path: str, obj: dict) -> None:
    d = os.path.dirname(path)
    if d:
        os.makedirs(d, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, indent=1, sort_keys=True)
        fh.write("\n")
    os.replace(tmp, path)


def read_json(path: str) -> dict | None:
    try:
        with open(path, encoding="utf-8") as fh:
            obj = json.load(fh)
        return obj if isinstance(obj, dict) else None
    except (OSError, ValueError):
        return None


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def proc_alive(pid: int) -> bool:
    """True when the pid is a live, non-zombie process. Zombies answer
    os.kill(pid, 0) successfully but are already terminated: counting them as
    alive would make bounded escalation never converge when the killed process
    is an unreaped child of the supervisor's harness."""
    try:
        os.kill(pid, 0)
    except OSError as exc:
        return exc.errno == errno.EPERM
    try:
        with open(f"/proc/{pid}/stat", "rb") as fh:
            stat = fh.read().decode("utf-8", "replace")
        # field 3 is the state letter; the comm field (2) may contain spaces,
        # so split after the last ')'
        state = stat.rsplit(")", 1)[1].split()[0] if ")" in stat else ""
        return state != "Z"
    except OSError:
        # no /proc entry: the process is gone (or /proc is unavailable; the
        # kill(0) above already proved existence, so be conservative only if
        # the state cannot be read at all)
        return True


def proc_cmdline(pid: int) -> list[str] | None:
    try:
        with open(f"/proc/{pid}/cmdline", "rb") as fh:
            raw = fh.read()
    except OSError:
        return None
    if not raw:
        return []
    return [tok for tok in raw.decode("utf-8", "replace").split("\0") if tok]


def looks_like_privilege_denial(rc: int, out: str) -> bool:
    low = out.lower()
    return rc != 0 and any(m in low for m in PRIVILEGE_DENIAL_MARKERS)


def http_get_json(url: str, timeout: float) -> tuple[int, dict]:
    import urllib.error
    import urllib.request
    try:
        req = urllib.request.Request(url, headers={"Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", "replace")
            try:
                return resp.status, json.loads(raw)
            except ValueError:
                return resp.status, {}
    except urllib.error.HTTPError as exc:
        try:
            raw = exc.read().decode("utf-8", "replace")
            body = json.loads(raw) if raw else {}
        except (OSError, ValueError):
            body = {}
        return exc.code, body if isinstance(body, dict) else {}
    except (OSError, ValueError):
        return -1, {}


def http_post_json(url: str, payload: dict, timeout: float) -> tuple[int, str]:
    import urllib.request
    req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json",
                                          "Accept": "application/json"})
    try:
        creds = os.environ.get("CREDENTIALS_DIRECTORY")
        if creds and url == "https://omniroute.celestium.life/v1/chat/completions":
            with open(os.path.join(creds, "omniroute-key")) as f:
                key = f.read().strip()
            if not key or not key.isprintable():
                return -1, "invalid credential"
            req.add_unredirected_header("Authorization", "Bearer " + key)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.geturl() != url:
                return -1, "unexpected redirect"
            return resp.status, resp.read().decode("utf-8", "replace")
    except Exception as exc:  # urllib raises several; any transport failure = not verified
        return -1, str(exc)[:200]


# ---------------------------------------------------------------- supervisor
class Supervisor:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.state_dir = cfg["state_dir"]
        os.makedirs(self.state_dir, exist_ok=True)
        self.evidence_path = cfg.get("evidence_file") or os.path.join(self.state_dir, "supervisor-evidence.jsonl")
        self.lease_path = cfg.get("lease_file") or os.path.join(self.state_dir, "restore-lease.json")
        self.lockout_path = cfg.get("lockout_file") or os.path.join(self.state_dir, "screening-lockout.json")
        # candidate pids as discovered at startup (pidfile / cgroup.procs walk);
        # GPU allocations are only attributed to the candidate when their pid
        # is in this set -- unrelated GPU processes are NEVER treated as
        # candidate leftovers and NEVER signalled.
        self.known_candidate_pids: set[int] = set()

    # -- evidence / verdicts
    def ev(self, event: str, **fields) -> None:
        # The record's own keys win: a caller may not overwrite schema/epoch/event
        # (the terminal `verdict` event carries a "verdict" payload field, and the
        # step number is passed as step=... alongside the free-form fields).
        rec = {"schema": SCHEMA_EVIDENCE, "epoch": now_epoch(), "event": event}
        step = fields.pop("step", None)
        fields.pop("schema", None)
        fields.pop("epoch", None)
        fields.pop("event", None)
        if step is not None:
            rec["step"] = step
        rec.update(fields)
        rec["event"] = event
        try:
            with open(self.evidence_path, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec, sort_keys=True) + "\n")
        except OSError:
            pass

    def finish(self, verdict: str, detail: str, exit_code: int) -> int:
        write_json_atomic(os.path.join(self.state_dir, "verdict.json"),
                          {"schema": SCHEMA_VERDICT, "verdict": verdict, "why": detail,
                           "exit_code": exit_code, "epoch": now_epoch()})
        self.ev("verdict", verdict=verdict, why=detail, exit_code=exit_code)
        if getattr(self, "_owns_lease", False):
            self.release_lockout()
            self.release_lease()
            self._owns_lease = False
        if getattr(self, "_guard", None):
            self._guard.close()
        return exit_code

    # -- step 1: exclusive ownership lease
    def acquire_lease(self) -> bool:
        import fcntl
        self._guard = open(self.lease_path + ".lock", "a")
        try:
            fcntl.flock(self._guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self.ev("step1_lease_held", step=1)
            return False
        try:
            fd = os.open(self.lease_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
        except FileExistsError:
            rec = read_json(self.lease_path) or {}
            pid = rec.get("holder_pid")
            try:
                pid_alive = bool(pid) and proc_alive(int(pid))
            except (TypeError, ValueError):
                pid_alive = False
            if pid_alive:
                self.ev("step1_lease_held", step=1, holder_pid=int(pid),  # type: ignore[arg-type]
                        lease_file=self.lease_path)
                return False
            # stale lease (holder dead): take over exactly once
            self.ev("step1_lease_stale_taken_over", step=1, previous_holder=pid)
            try:
                os.unlink(self.lease_path)
                fd = os.open(self.lease_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
            except OSError as exc:
                self.ev("step1_lease_held", step=1, detail=str(exc))
                return False
        except OSError:
            self.ev("step1_lease_held", step=1, detail="lease file not creatable")
            return False
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump({"schema": SCHEMA_LEASE, "holder_pid": os.getpid(),
                       "acquired_epoch": now_epoch()}, fh)
        self._owns_lease = True
        self.ev("step1_lease_acquired", step=1, holder_pid=os.getpid())
        return True

    def release_lease(self) -> None:
        try:
            os.unlink(self.lease_path)
        except OSError:
            pass

    # -- step 2: screening lockout/gate
    def write_lockout(self) -> None:
        write_json_atomic(self.lockout_path,
                          {"schema": SCHEMA_LOCKOUT, "active": True,
                           "holder_pid": os.getpid(), "acquired_epoch": now_epoch(),
                           "expires_epoch": now_epoch() + 3600})
        self.ev("step2_screening_lockout_written", step=2, path=self.lockout_path)

    def release_lockout(self) -> None:
        try:
            os.unlink(self.lockout_path)
        except OSError:
            pass

    # -- maintenance lease (bounds the candidate experiment window)
    def maintenance_expired(self) -> bool:
        path = self.cfg.get("maintenance_lease")
        if not path:
            return False  # no maintenance lease configured: unbounded window
        rec = read_json(path)
        if rec is None:
            return False
        try:
            return now_epoch() >= int(rec["expiry_epoch"])
        except (TypeError, ValueError, KeyError):
            return True

    # -- candidate process discovery (pidfile + cgroup.procs walk)
    def collect_candidate_pids(self) -> set[int]:
        pids: set[int] = set()
        for path in (self.cfg.get("candidate_pidfile"), self.cfg.get("candidate_cgroup_procs")):
            if not path:
                continue
            try:
                with open(path, encoding="utf-8") as fh:
                    text = fh.read().strip()
            except OSError:
                continue
            if not text:
                continue
            if text.startswith("{") or text.startswith("["):
                try:
                    obj = json.loads(text)
                    if isinstance(obj, dict):
                        obj = obj.get("pids", [])
                    for p in obj:
                        p = int(p)
                        if p > 0:
                            pids.add(p)
                except (ValueError, TypeError):
                    pass
            else:
                for line in text.splitlines():
                    line = line.strip()
                    if line.isdigit():
                        pids.add(int(line))
        # guard: never signal ourselves or our parent
        pids.discard(os.getpid())
        pids.discard(os.getppid())
        return pids

    def refresh_candidate_pids(self) -> set[int]:
        current = self.collect_candidate_pids()
        self.known_candidate_pids.update(current)
        return current

    def matches_candidate(self, pid: int) -> bool:
        """Safety filter: when --candidate-match is set, only signal pids whose
        cmdline contains the match string (pid-reuse protection)."""
        if not self.cfg.get("candidate_match"):
            return True
        cl = proc_cmdline(pid)
        if cl is None:
            return False
        return any(self.cfg["candidate_match"] in tok for tok in cl)

    def live_candidate_pids(self) -> set[int]:
        self.refresh_candidate_pids()
        out = set()
        for pid in sorted(self.known_candidate_pids):
            if not proc_alive(pid):
                self.ev("candidate_pid_already_exited", step=5, pid=pid)
            elif not self.matches_candidate(pid):
                self.ev("candidate_pid_skipped_not_matching", step=4, pid=pid,
                        detail="cmdline does not match --candidate-match; never signalled")
            else:
                out.add(pid)
        return out

    # -- systemctl abstraction (program path or JSON argv prefix)
    def systemctl(self, args: list[str]) -> tuple[int, str]:
        prog = self.cfg.get("systemctl") or "systemctl"
        argv = (list(prog) if isinstance(prog, list) else [str(prog)]) + args
        return run_cmd(argv, 30)

    # -- steps 3-5: candidate stop + bounded escalation + exit verification
    def step3_stop_candidate(self) -> None:
        unit = self.cfg["candidate_unit"]
        # The stop request itself is recorded FIRST, so a polkit/privilege
        # denial is always attributable to the exact call that was refused
        # (an operator reading the evidence log sees the refused unit and the
        # raw systemctl output, not just a bare failure state).
        self.ev("step3_candidate_stop_requested", step=3, unit=unit,
                command="stop", state="requested")
        rc, out = self.systemctl(["stop", unit])
        self.ev("step3_candidate_stop_result", step=3, unit=unit, exit_code=rc,
                output=out.strip()[:200])
        if looks_like_privilege_denial(rc, out):
            raise RestoreFailure("PRIVILEGE_DENIED", f"systemctl stop {unit}: {out.strip()[:200]}")
        if not self.cfg.get("systemctl"):
            # Real units use systemd KillMode=control-group. Never signal a recycled PID.
            if rc != 0:
                status, load = self.systemctl(["show", "-p", "LoadState", "--value", unit])
                if status or load.strip() != "not-found":
                    raise RestoreFailure("STOP_FAILED", "systemd candidate stop failed")
            return
        pids = self.refresh_candidate_pids()
        self.ev("step3_candidate_cgroup_procs", step=3, pids=sorted(pids))
        rc, out = self.systemctl(["kill", "--kill-who=all", unit])
        if looks_like_privilege_denial(rc, out):
            raise RestoreFailure("PRIVILEGE_DENIED", f"systemctl kill {unit}: {out.strip()[:200]}")
        self.ev("step3_candidate_cgroup_kill_requested", step=3, unit=unit,
                kill_who="all", exit_code=rc, output=out.strip()[:200])
        # cgroup.procs walk: SIGTERM every recorded member (only recorded members;
        # unrelated pids are never signalled)
        for pid in sorted(pids):
            if proc_alive(pid) and self.matches_candidate(pid):
                self.ev("step3_sigterm_sent", step=3, pid=pid)
                try:
                    os.kill(pid, signal.SIGTERM)
                except OSError:
                    pass

    def step4_escalation(self) -> None:
        """Bounded SIGTERM -> wait -> SIGKILL -> wait. Never loops forever;
        exhaustion is the explicit CANDIDATE_ALIVE_AFTER_STOP state."""
        if not self.cfg.get("systemctl"):
            return
        pids = self.live_candidate_pids()
        if not pids:
            self.ev("step4_no_candidate_processes", step=4)
            return
        self.ev("step4_term_wait_begin", step=4, pids=sorted(pids),
                term_timeout_s=self.cfg["term_timeout_s"])
        for pid in sorted(pids):
            try:
                os.kill(pid, signal.SIGTERM)
            except OSError:
                pass
        term_deadline = time.monotonic() + float(self.cfg["term_timeout_s"])
        while time.monotonic() < term_deadline:
            if not self.live_candidate_pids():
                self.ev("step4_termination_complete_term", step=4)
                return
            time.sleep(0.2)
        survivors = self.live_candidate_pids()
        self.ev("step4_sigkill_sent", step=4, pids=sorted(survivors),
                kill_timeout_s=self.cfg["kill_timeout_s"])
        for pid in sorted(survivors):
            try:
                os.kill(pid, signal.SIGKILL)
            except OSError:
                pass
        kill_deadline = time.monotonic() + float(self.cfg["kill_timeout_s"])
        while time.monotonic() < kill_deadline:
            if not self.live_candidate_pids():
                self.ev("step4_termination_complete_kill", step=4)
                return
            time.sleep(0.2)
        raise RestoreFailure("CANDIDATE_ALIVE_AFTER_STOP",
                             f"candidate pids still alive after bounded SIGTERM+SIGKILL "
                             f"escalation: {sorted(self.live_candidate_pids())}")

    def step5_verify_exit(self) -> None:
        """Verify candidate processes exited via pid/cmdline -- unit state alone
        is never sufficient evidence."""
        if not self.cfg.get("systemctl"):
            rc, state = self.systemctl(["show", "-p", "ActiveState", "--value", self.cfg["candidate_unit"]])
            if rc or state.strip() not in ("inactive", "failed"):
                raise RestoreFailure("CANDIDATE_PROC_STILL_ALIVE", "inactive unit unverified")
            path = self.cfg.get("candidate_cgroup_procs")
            if path != "/sys/fs/cgroup/system.slice/" + self.cfg["candidate_unit"] + "/cgroup.procs":
                raise RestoreFailure("CANDIDATE_PROC_STILL_ALIVE", "candidate cgroup unverified")
            try:
                with open(path) as f:
                    if f.read().strip():
                        raise RestoreFailure("CANDIDATE_PROC_STILL_ALIVE", "nonempty candidate cgroup")
            except FileNotFoundError:
                if os.path.exists(os.path.dirname(path)) or not os.path.isdir("/sys/fs/cgroup/system.slice"):
                    raise RestoreFailure("CANDIDATE_PROC_STILL_ALIVE", "cgroup unavailable")
        alive = self.live_candidate_pids()
        if alive:
            raise RestoreFailure("CANDIDATE_PROC_STILL_ALIVE",
                                 f"candidate processes still present after stop: {sorted(alive)}")
        self.ev("step5_candidate_exit_verified", step=5)

    # -- GPU inventory abstraction (steps 6-7)
    def probe_inventory(self) -> dict | None:
        """Return the parsed GPU inventory or None when the probe is unavailable.

        Inventory JSON schema:
          {"total_mib": int, "free_mib": int, "allocations": [{"pid": int, "mib": int}]}
        The default probe runs nvidia-smi memory queries (CSV fallback parsed);
        tests inject a fake probe command that reads simulated state files.
        """
        cmd = self.cfg.get("gpu_inventory_cmd")
        if not cmd:
            cmd = ["nvidia-smi", "-i", "0",
                   "--query-gpu=memory.total,memory.used,memory.free",
                   "--format=csv,noheader,nounits"]
        argv = cmd if isinstance(cmd, list) else ["sh", "-c", str(cmd)]
        rc, out = run_cmd(argv, 15)
        if rc != 0:
            self.ev("step6_inventory_probe_failed", step=6, exit_code=rc,
                    output=out.strip()[:200])
            return None
        try:
            obj = json.loads(out)
            if isinstance(obj, dict):
                return obj
        except ValueError:
            pass
        # nvidia-smi native CSV fallback: "total, used, free" per line
        try:
            first = out.strip().splitlines()[0]
            total, used, free = [int(x.strip()) for x in first.split(",")]
            rc, rows = run_cmd(["nvidia-smi", "-i", "0", "--query-compute-apps=pid,used_gpu_memory",
                                "--format=csv,noheader,nounits"], 10)
            if rc or not 0 <= free <= total:
                return None
            allocations = []
            for row in rows.splitlines():
                pid, mib = map(int, row.split(","))
                allocations.append({"pid": pid, "mib": mib})
            return {"total_mib": total, "free_mib": free, "allocations": allocations}
        except (ValueError, IndexError):
            self.ev("step6_inventory_probe_unparsable", step=6, output=out.strip()[:200])
            return None

    def _candidate_alloc(self, alloc) -> bool:
        """Is this GPU allocation attributable to the candidate unit? Only pids
        recorded in the candidate pidfile/cgroup walk count -- allocations
        belonging to anything else must NOT be treated as candidate leftovers
        (we never touch unrelated GPU processes)."""
        if not isinstance(alloc, dict):
            return False
        pid = alloc.get("pid")
        if pid is None:
            return False
        try:
            pid = int(pid)
        except (TypeError, ValueError):
            return False
        unit = str(alloc.get("unit") or "")
        if unit and unit != self.cfg["candidate_unit"]:
            return False
        return pid in self.known_candidate_pids

    def step6_gpu_released(self, attempts: int, interval: float) -> None:
        """Verify candidate GPU allocations released, with bounded retries for
        delayed-release hardware (inventory eventually frees)."""
        deadline = time.monotonic() + max(attempts - 1, 0) * max(interval, 0.05)
        inv = self.probe_inventory()
        attempt = 1
        while (inv is None or any(self._candidate_alloc(a) for a in inv.get("allocations", []))) \
                and time.monotonic() < deadline:
            time.sleep(interval)
            attempt += 1
            inv = self.probe_inventory()
        if inv is None:
            # A simulated healthy endpoint must NOT conceal this: GPU UNVERIFIED
            # is a failure state, never success.
            raise RestoreFailure("GPU_UNVERIFIED",
                                 "GPU inventory unavailable after bounded retries; "
                                 "release could not be verified")
        leftover = [a for a in inv.get("allocations", []) if self._candidate_alloc(a)]
        if leftover:
            raise RestoreFailure("GPU_ALLOCATION_NOT_RELEASED",
                                 f"candidate GPU allocations still present: {leftover}")
        self.ev("step6_gpu_releases_verified", step=6, attempts=attempt,
                free_mib=inv.get("free_mib"))

    def step7_vram_sufficient(self) -> None:
        required = int(self.cfg.get("gpu_required_vram_mib") or 0)
        if required <= 0:
            if not self.cfg.get("gpu_inventory_cmd"):
                raise RestoreFailure("GPU_UNVERIFIED", "missing VRAM threshold")
            self.ev("step7_vram_check_skipped", step=7, detail="fixture only")
            return
        inv = self.probe_inventory()
        if inv is None:
            raise RestoreFailure("GPU_UNVERIFIED",
                                 "GPU inventory unavailable; free VRAM cannot be verified")
        free = inv.get("free_mib")
        if not isinstance(free, (int, float)):
            raise RestoreFailure("GPU_UNVERIFIED", f"inventory has no numeric free_mib: {inv}")
        if free < required:
            raise RestoreFailure("VRAM_INSUFFICIENT",
                                 f"free {free} MiB < required {required} MiB")
        self.ev("step7_vram_sufficient", step=7, free_mib=free, required_mib=required)

    # -- steps 8-11: incumbent start + identity + health + inference
    def ensure_incumbent_started(self) -> None:
        # A previous attempt may have started the incumbent before verification.
        # Recheck identity, health and inference in all cases.
        if not self.cfg.get("systemctl") and self.cfg["candidate_unit"] == UNIT_CANDIDATE_DEFAULT:
            rc, state = self.systemctl(["show", "-p", "ActiveState", "--value", self.cfg["incumbent_unit"]])
            if rc:
                raise RestoreFailure("IDENTITY_UNVERIFIED", "unreadable incumbent state")
            if state.strip() in ("active", "activating"):
                self.ev("incumbent_already_started", step=8)
                return
        self.step7_vram_sufficient()
        self.step8_start_incumbent()

    def step8_start_incumbent(self) -> None:
        unit = self.cfg["incumbent_unit"]
        if self.cfg.get("candidate_unit") == "starfire-rehearsal-candidate.service":
            rc, state = self.systemctl(["is-active", unit])
            if rc or state.strip() != "active":
                raise RestoreFailure("START_FAILED", "rehearsal requires incumbent online")
            self.ev("rehearsal_incumbent_untouched", step=8)
            return
        self.ev("step8_incumbent_start", step=8, unit=unit)
        rc, out = self.systemctl(["start", unit])
        if looks_like_privilege_denial(rc, out):
            raise RestoreFailure("PRIVILEGE_DENIED", f"systemctl start {unit}: {out.strip()[:200]}")
        if rc != 0:
            raise RestoreFailure("START_FAILED", f"systemctl start {unit} rc={rc}: {out.strip()[:200]}")
        self.ev("step8_incumbent_started", step=8, unit=unit, exit_code=rc)

    def step9_identity(self) -> None:
        """EXECUTABLE IDENTITY (sha256 vs profile) and EFFECTIVE FLAGS (running
        process cmdline vs profile flags). HTTP health alone must not pass."""
        expected_sha = self.cfg.get("engine_sha256")
        binary = self.cfg.get("engine_binary")
        if expected_sha and binary:
            if not os.path.exists(binary):
                raise RestoreFailure("IDENTITY_UNVERIFIED",
                                     f"engine binary path absent: {binary}")
            actual = sha256_file(binary)
            self.ev("step9_sha256", step=9, expected=expected_sha, actual=actual)
            if actual != expected_sha:
                raise RestoreFailure("IDENTITY_MISMATCH",
                                     f"engine sha256 {actual[:16]}... != profile {expected_sha[:16]}...")
        else:
            raise RestoreFailure("IDENTITY_UNVERIFIED",
                                 "no engine-binary/engine-sha256 configured; identity unproven")
        # effective flags: the running incumbent process cmdline
        deadline = time.monotonic() + min(60, float(self.cfg.get("health_timeout_s", 0)))
        cmdline = self.running_incumbent_cmdline()
        while cmdline is None and not self.cfg.get("incumbent_pidfile") and time.monotonic() < deadline:
            time.sleep(0.5)
            cmdline = self.running_incumbent_cmdline()
        if cmdline is None:
            raise RestoreFailure("IDENTITY_UNVERIFIED",
                                 "incumbent process cmdline unreadable (unit identity unverified)")
        expected_flags = self.cfg.get("expected_flags") or []
        missing = self.missing_flags(cmdline, expected_flags)
        if not self.cfg.get("incumbent_pidfile") and cmdline[1:] != expected_flags:
            missing.append("effective argv differs")
        self.ev("step9_flags", step=9,  expected_flags=expected_flags,
                missing=missing)
        if missing:
            raise RestoreFailure("FLAG_MISMATCH",
                                 f"incumbent cmdline missing profile flags: {missing}")
        self.ev("step9_identity_verified", step=9)

    @staticmethod
    def missing_flags(argv, expected):
        # Verify adjacent values and reject ambiguous duplicates.
        if not expected:
            return ["empty profile"]
        missing = []
        i = 0
        while i < len(expected):
            name = expected[i]
            if not name.startswith("--"):
                return ["malformed profile"]
            i += 1
            hits = [k for k, a in enumerate(argv) if a.split("=", 1)[0] == name]
            ok = len(hits) == 1 and argv[hits[0]] == name
            if i < len(expected) and not expected[i].startswith("--"):
                ok = ok and argv[hits[0]+1:hits[0]+2] == [expected[i]]
                i += 1
            if not ok:
                missing.append(name)
        return missing

    def running_incumbent_cmdline(self) -> list[str] | None:
        path = self.cfg.get("incumbent_pidfile")
        try:
            if path:
                # Only the unprivileged simulation has a synthetic identity.
                if os.geteuid() == 0 or not self.cfg.get("systemctl"):
                    return None
                with open(path) as f:
                    pid = int(f.read().strip())
                argv = proc_cmdline(pid) if pid > 1 and proc_alive(pid) else None
                return argv if argv and self.cfg.get("incumbent_match") in argv else None
            unit = self.cfg["incumbent_unit"]
            rc, group = self.systemctl(["show", "-p", "ControlGroup", "--value", unit])
            group = group.strip()
            if rc or group != "/system.slice/" + unit:
                return None
            procs = "/sys/fs/cgroup" + group + "/cgroup.procs"
            def members():
                with open(procs) as f:
                    return {int(x) for x in f if x.strip()}
            binary = self.cfg["engine_binary"]
            candidates = []
            for pid in members():
                exe = f"/proc/{pid}/exe"
                if os.path.samefile(exe, binary) and "--serve" in (proc_cmdline(pid) or []):
                    candidates.append(pid)
            if len(candidates) != 1:
                return None
            pid = candidates[0]
            exe = f"/proc/{pid}/exe"
            argv = proc_cmdline(pid)
            if (argv and sha256_file(exe) == self.cfg["engine_sha256"]
                    and pid in members() and os.path.samefile(exe, binary)):
                return argv
        except (ValueError, OSError, KeyError):
            pass
        return None

    def step10_health(self) -> None:
        deadline = time.monotonic() + float(self.cfg["health_timeout_s"])
        detail = "not checked"
        while time.monotonic() < deadline:
            status, body = http_get_json(self.cfg["engine_url"], 10)
            ok = status == 200 and (body.get("status") == "ok" and body.get("loaded") is True and not body.get("loading"))
            if ok:
                self.ev("step10_health_ok", step=10)
                return
            detail = f"health http {status} body-not-ok"
            time.sleep(0.3)
        raise RestoreFailure("HEALTH_FAILED", f"engine health failed: {detail}")

    @staticmethod
    def valid_completion(raw, nonce):
        try:
            msg = json.loads(raw)["choices"][0]["message"]
            return msg["role"] == "assistant" and msg["content"].strip() == nonce
        except (ValueError, TypeError, KeyError, IndexError, AttributeError):
            return False

    def step11_inference(self) -> None:
        """Fresh nonce per attempt, echoed in the completion body (the existing
        watchdog nonce design): proves real inference, not a cached health."""
        if self.cfg.get("route_probe"):
            probe = self.cfg["route_probe"]
            if not probe.startswith("/nix/store/") or os.path.realpath(probe) != probe:
                raise RestoreFailure("INFERENCE_FAILED", "immutable probe required")
            for attempt in range(1, 4):
                try:
                    # Drop all supplementary groups and run the local client without a PAM session.
                    child = subprocess.run(["/run/current-system/sw/bin/python3", "-I", probe],
                        user="celes", group="users", extra_groups=[], cwd="/", timeout=27,
                        env={"HOME":"/home/celes","PATH":"/run/current-system/sw/bin",
                             "SSL_CERT_FILE":"/etc/ssl/certs/ca-certificates.crt"},
                        capture_output=True, text=True)
                    rc, out = child.returncode, child.stdout
                except subprocess.TimeoutExpired:
                    rc, out = 124, ""
                self.ev("route_probe", attempt=attempt, rc=rc,
                        timed_out=rc == 124 or "TimeoutError" in out)
                if rc == 0 and out.strip() == "model and nonce verified True":
                    self.ev("step11_inference_ok", step=11, attempt=attempt)
                    return
            raise RestoreFailure("INFERENCE_FAILED", "isolated OmniRoute probe failed")
        deadline = time.monotonic() + float(self.cfg["inference_timeout_s"])
        detail = "not checked"
        attempt = 0
        while time.monotonic() < deadline:
            attempt += 1
            nonce = f"sup-{uuid.uuid4().hex[:12]}"
            status, raw = http_post_json(self.cfg["omniroute_url"], {
                "model": self.cfg["model"],
                "messages": [{"role": "user", "content": "Reply with exactly this string and nothing else: " + nonce}],
                "max_tokens": 64,
                "user": f"restore-supervisor-{nonce}",
            }, 15)
            if status == 200 and self.valid_completion(raw, nonce):
                self.ev("step11_inference_ok", step=11, attempt=attempt, nonce=nonce)
                return
            detail = f"http {status}, nonce absent" if status == 200 else f"http {status}"
            time.sleep(0.3)
        raise RestoreFailure("INFERENCE_FAILED",
                             f"OmniRoute inference not confirmed: {detail} ({attempt} attempts)")

    # -- the 12-step sequence
    def run(self) -> int:
        try:
            self.known_candidate_pids = self.refresh_candidate_pids()
        except Exception:  # noqa: BLE001
            self.known_candidate_pids = set()
        self.ev("supervisor_started", pid=os.getpid(), sid=os.getsid(0), pgid=os.getpgid(0),
                candidate_unit=self.cfg["candidate_unit"], incumbent_unit=self.cfg["incumbent_unit"])
        try:
            if not self.acquire_lease():
                return self.finish("LEASE_HELD",
                                   "another supervisor holds the restoration lease", 2)
            self.write_lockout()
            # the maintenance window bounds the candidate experiment: an expired
            # maintenance lease means the candidate has overlong and must be
            # terminated (the S0.6 defect was restoring WHILE the candidate was
            # live; here termination comes first and is verified).
            if self.maintenance_expired():
                self.ev("maintenance_lease_expired", epoch=now_epoch(),
                        lease_file=self.cfg.get("maintenance_lease"))
            self.step3_stop_candidate()
            self.step4_escalation()
            self.step5_verify_exit()
            self.step6_gpu_released(int(self.cfg.get("gpu_probe_attempts") or 1),
                                    float(self.cfg.get("gpu_probe_interval_s") or 0.5))
            self.ensure_incumbent_started()
            self.step9_identity()
            self.step10_health()
            self.step11_inference()
        except RestoreFailure as exc:
            return self.finish(exc.state, exc.detail, 1)
        except Exception as exc:  # noqa: BLE001 -- never die silently: record it
            return self.finish("INFERENCE_FAILED",
                               f"unexpected error: {type(exc).__name__}: {exc}", 1)
        # step 12: evidence recorded throughout; release lockout + lease
        return self.finish("RESTORED", "all 12 steps verified", 0)


# ---------------------------------------------------------------- CLI
def _json_list(value):
    """Parse a JSON argv list; a plain string is returned as [string] so that
    --systemctl /path/to/prog works without requiring JSON quoting."""
    if value is None:
        return None
    if isinstance(value, (list, dict)):
        return value
    if not value.lstrip().startswith(("[", "{")):
        return value  # a plain program path / command string, not JSON
    try:
        parsed = json.loads(value)
    except ValueError:
        return value
    if isinstance(parsed, str):
        return [parsed]
    return parsed


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="FOXFIRE restoration supervisor (S0.7)",
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("run")
    p.add_argument("--state-dir", required=True)
    p.add_argument("--verify-only", action="store_true", help="verify incumbent without issuing any service actions")
    p.add_argument("--pack-sha256")
    p.add_argument("--route-probe")
    p.add_argument("--candidate-unit", default=UNIT_CANDIDATE_DEFAULT)
    p.add_argument("--incumbent-unit", default=UNIT_INCUMBENT_DEFAULT)
    p.add_argument("--systemctl", default=os.environ.get("RS_FAKE_SYSTEMCTL"),
                   help="systemctl program path (tests inject the fake); default: real systemctl")
    p.add_argument("--candidate-pidfile")
    p.add_argument("--candidate-cgroup-procs",
                   help="file listing candidate cgroup member pids (one per line or JSON)")
    p.add_argument("--candidate-match",
                   help="only signal candidate pids whose cmdline contains this substring")
    p.add_argument("--gpu-inventory-cmd",
                   help="JSON argv or shell command printing inventory JSON "
                        "{total_mib, free_mib, allocations:[{pid, mib}]}")
    p.add_argument("--gpu-required-vram-mib", type=int, default=0)
    p.add_argument("--gpu-probe-attempts", type=int, default=3)
    p.add_argument("--gpu-probe-interval-s", type=float, default=0.5)
    p.add_argument("--maintenance-lease",
                   help="maintenance lease JSON file; expiry while the candidate is live "
                        "triggers candidate termination")
    p.add_argument("--lease-file", help="default: <state-dir>/restore-lease.json")
    p.add_argument("--lockout-file", help="default: <state-dir>/screening-lockout.json")
    p.add_argument("--term-timeout-s", type=float, default=5.0)
    p.add_argument("--kill-timeout-s", type=float, default=5.0)
    p.add_argument("--engine-binary", help="incumbent engine binary path for sha256 identity")
    p.add_argument("--engine-sha256", help="profile engineSha256 to compare against")
    p.add_argument("--expected-flags", help="JSON list of required incumbent flags")
    p.add_argument("--incumbent-pidfile")
    p.add_argument("--incumbent-match",
                   help="cmdline substring identifying the incumbent (default: unit name)")
    p.add_argument("--engine-url", default="http://127.0.0.1:18083/health")
    p.add_argument("--omniroute-url", default="http://127.0.0.1:20128/v1/chat/completions")
    p.add_argument("--model", default="vllm/qwen4-35b-a3b")
    p.add_argument("--inference-prompt", default="Reply with the single word: ok")
    p.add_argument("--health-timeout-s", type=float, default=30.0)
    p.add_argument("--inference-timeout-s", type=float, default=20.0)
    p.add_argument("--evidence-file", help="default: <state-dir>/supervisor-evidence.jsonl")
    p.add_argument("--daemon", action="store_true",
                   help="double-fork into its own session (outside orchestrator/candidate cgroups)")
    return ap


def cmd_run(args) -> int:
    for sig in (signal.SIGHUP, signal.SIGQUIT):
        try:
            signal.signal(sig, signal.SIG_IGN)
        except (OSError, ValueError):
            pass
    if args.daemon:
        detach()
    cfg = {
        "state_dir": args.state_dir,
        "candidate_unit": args.candidate_unit,
        "incumbent_unit": args.incumbent_unit,
        "systemctl": _json_list(args.systemctl) or args.systemctl,
        "candidate_pidfile": args.candidate_pidfile,
        "candidate_cgroup_procs": args.candidate_cgroup_procs,
        "candidate_match": args.candidate_match,
        "gpu_inventory_cmd": _json_list(args.gpu_inventory_cmd),
        "gpu_required_vram_mib": args.gpu_required_vram_mib,
        "gpu_probe_attempts": args.gpu_probe_attempts,
        "gpu_probe_interval_s": args.gpu_probe_interval_s,
        "maintenance_lease": args.maintenance_lease,
        "lease_file": args.lease_file,
        "lockout_file": args.lockout_file,
        "term_timeout_s": args.term_timeout_s,
        "kill_timeout_s": args.kill_timeout_s,
        "engine_binary": args.engine_binary,
        "engine_sha256": args.engine_sha256,
        "expected_flags": _json_list(args.expected_flags),
        "incumbent_pidfile": args.incumbent_pidfile,
        "incumbent_match": args.incumbent_match,
        "engine_url": args.engine_url,
        "omniroute_url": args.omniroute_url,
        "model": args.model,
        "route_probe": args.route_probe,
        "inference_prompt": args.inference_prompt,
        "health_timeout_s": args.health_timeout_s,
        "inference_timeout_s": args.inference_timeout_s,
        "evidence_file": args.evidence_file,
    }
    if not cfg["systemctl"] and not args.verify_only:
        unit = cfg["candidate_unit"]
        if (unit not in (UNIT_CANDIDATE_DEFAULT, "starfire-rehearsal-candidate.service")
                or cfg["incumbent_unit"] != UNIT_INCUMBENT_DEFAULT
                or cfg["candidate_cgroup_procs"] != "/sys/fs/cgroup/system.slice/" + unit + "/cgroup.procs"
                or cfg["gpu_required_vram_mib"] <= 0 or not cfg["expected_flags"]
                or not cfg["engine_binary"] or not cfg["engine_sha256"]):
            print("unsafe or incomplete service profile")
            return 2
    supervisor = Supervisor(cfg)
    if args.verify_only:
        try:
            supervisor.step9_identity()
            flags = cfg["expected_flags"]
            pack = flags[flags.index("--model") + 1]
            if not args.pack_sha256 or sha256_file(pack) != args.pack_sha256:
                raise RestoreFailure("PACK_MISMATCH", "pack identity unverified")
            supervisor.ev("pack_verified")
            supervisor.step10_health()
            supervisor.step11_inference()
        except RestoreFailure as exc:
            supervisor.ev("preflight_failed", reason=exc.state)
            print(exc.state)
            return 1
        except (OSError, ValueError, IndexError):
            print("PREFLIGHT_UNVERIFIED")
            return 1
        supervisor.ev("preflight_passed")
        print("PREFLIGHT_PASSED")
        return 0
    return supervisor.run()


def detach() -> None:
    """Double fork into a new session: the supervisor must live outside the
    screening orchestrator's and the candidate's session/cgroup."""
    if os.fork() > 0:
        os._exit(0)
    os.setsid()
    if os.fork() > 0:
        os._exit(0)
    devnull = os.open(os.devnull, os.O_RDWR)
    os.dup2(devnull, 0)
    os.dup2(devnull, 1)
    os.dup2(devnull, 2)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.cmd == "run":
        return cmd_run(args)
    return 2


if __name__ == "__main__":
    sys.exit(main())
