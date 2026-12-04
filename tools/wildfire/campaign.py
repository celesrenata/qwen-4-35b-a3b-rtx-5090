#!/usr/bin/env python3
"""WILDFIRE campaign controller (versioned wrapper around the FIRST LIGHT executor; executor.py, ledger.py and qwen4-window.sh are not edited).
It runs INSIDE the transient unit that `qwen4-window.sh run` starts (tools/deploy/qwen4-campaign.sh launches it), so it does not depend on SSH, holds
the production lease the window already holds (`flock -n LOCK_FILE controller...`: the lock lives as long as this process does) and ends before the
window's own restore: when it exits, for any reason, the window watcher restores Inkling and verifies health, ExecStart identity, GPU ownership and
/v1/models (qwen4-window.sh close_window / verify_prod). This file never grants a permission: it does not write authorizations.
  freeze    on the host: freeze every plan of a manifest with hash_inputs and write the host manifest (plan_sha256 filled in)
  validate  before anything is stopped: plan hash, spec hash, authorization present and unconsumed, binaries and inputs exist, for every plan of a window
  run       the window: absolute deadline, plans in order, per-plan time and memory limits, engine release between plans, classification of the evidence
  exec-plan internal: one plan, `executor.execute_gpu` in its own process group (the scoped authorization is consumed there, when the plan starts)
Statuses are about evidence, never about quality: `evidence_complete` means every required FOXFIRE_MEASURE line is present; acceptance criteria are
evaluated by a person afterwards (`acceptance_evaluated: false`). A completed plan that lacks required lines is `missing_evidence`, not a pass.
"""
from __future__ import annotations
import argparse
import contextlib
import hashlib
import json
import os
import pathlib
import re
import shutil
import signal
import socket
import subprocess
import sys
import time
from dataclasses import dataclass, field
from typing import Any, Callable

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(HERE))
import foxfire_env  # noqa: E402,F401
import partition as part  # noqa: E402
import yaml  # noqa: E402
from foxfire_quantize import executor as xe  # noqa: E402
from foxfire_quantize import ledger  # noqa: E402

ROLE_VARS = ("ENGINE_BIN", "ENGINE_ROOT", "CLOSURE_MANIFEST")
FATAL = ("timeout", "memory_limit", "deadline", "release_failed", "interrupted", "allocation_failure", "numerical_failure", "monitor_failed")
# a failed step whose stderr shows one of these ends the window (COMBUSTION: abort on allocation failures and unrecoverable numerical errors)
ABORT_PATTERNS = (("allocation_failure", re.compile(r"out of memory|cudaErrorMemoryAllocation|CUDA_ERROR_OUT_OF_MEMORY|failed to allocate|cannot allocate", re.I)),
                  ("numerical_failure", re.compile(r"\bNaN\b|non-finite|not finite")))
STATE_DIR_DEFAULT = "/run/qwen4-window"
EXIT_OK, EXIT_NONFATAL, EXIT_FATAL, EXIT_NO_TIME = 0, 1, 2, 3
# COMBUSTION admission accounting (one budget for admission, execution limit and release; see Controller.plan_budget)
EXEC_ALLOWANCE_S = 60        # execution allowance beyond the plan's worst-case estimate; never reduced after admission
GPU_QUERY_TIMEOUT_S = 10     # hard timeout of one nvidia-smi query (normally < 1 s)
SPAWN_SLACK_S = 5            # admission recheck to Popen, result and log writes
PORT_TIMEOUT_S = 1           # port_free connect timeout, per port per release poll


# ---------------------------------------------------------------- manifest and evidence rules
def load_manifest(path) -> dict:
    return json.loads(pathlib.Path(path).read_text())


def spec_canonical_sha256(spec: dict) -> str:
    return hashlib.sha256(xe._canonical(spec)).hexdigest()


def role_env(plan: dict, environ) -> dict[str, str]:
    """Plan's engine role to FOXFIRE_ENGINE_* values. `control` uses the unsuffixed variables; any other role reads FOXFIRE_ENGINE_BIN_<ROLE> etc."""
    role = plan.get("engine_role", "control")
    if role == "control":
        return {}
    out = {}
    for v in ROLE_VARS:
        src = f"FOXFIRE_{v}_{role.upper()}"
        if src not in environ:
            raise KeyError(f"{plan['experiment_id']}: engine role {role!r} needs {src}")
        out[f"FOXFIRE_{v}"] = environ[src]
    return out


@contextlib.contextmanager
def overlay(env: dict[str, str]):
    saved = {k: os.environ.get(k) for k in env}
    os.environ.update(env)
    try:
        yield
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


PROBE_STEP_FOR_CHECK = {"tokenize": "tokenize", "template": "template_diag", "completion": "completion", "json": "structured_json",
                        "tool": "tool_call", "injection": "injection"}


def required_evidence(spec: dict) -> list[dict]:
    """The FOXFIRE_MEASURE lines each command must print for its plan to count as having produced evidence.
    fl_step.py (and the baseline harness around it) prints one line per step with `step` equal to the command id; the serve probes print
    `<label>_load`, one line per requested check, and `shutdown`. `--version` commands print nothing and need nothing."""
    need = []
    for c in spec.get("commands", []):
        argv, cid = c["argv"], c["id"]
        probe = next((a for a in argv if os.path.basename(a).startswith("serve_probe")), None)
        if probe:
            checks = argv[argv.index("--checks") + 1].split(",") if "--checks" in argv else ["tokenize", "injection", "completion", "json", "tool"]
            label = argv[argv.index("--label") + 1]
            names = [f"{label}_load"] + [PROBE_STEP_FOR_CHECK[k] for k in checks if k in PROBE_STEP_FOR_CHECK] + ["shutdown"]
            need += [{"command": cid, "measure": n} for n in names]
        elif any(os.path.basename(a) in ("fl_step.py", "baseline_harness.py") for a in argv):
            need.append({"command": cid, "measure": cid})
    return need


def classify(result: dict | None, required: list[dict]) -> dict:
    """Evidence classification of one executor result.json. Never `pass`."""
    if result is None:
        return {"status": "failed", "reason": "no result.json", "missing": [], "failed_commands": []}
    ran = {c["id"]: c for c in result.get("commands", [])}
    failed = [c["id"] for c in result.get("commands", []) if c.get("returncode") != 0]
    if result.get("outcome") != "completed" or failed:
        return {"status": "failed", "reason": f"executor outcome {result.get('outcome')!r}", "missing": [], "failed_commands": failed}
    missing = []
    for r in required:
        c = ran.get(r["command"])
        steps = {m.get("step") for m in (c or {}).get("measurements", [])}
        if r["measure"] not in steps:
            missing.append(r)
    if missing:
        return {"status": "missing_evidence", "reason": f"{len(missing)} required FOXFIRE_MEASURE line(s) absent", "missing": missing, "failed_commands": []}
    return {"status": "evidence_complete", "reason": "every required measurement line is present; acceptance not evaluated", "missing": [], "failed_commands": []}


# ---------------------------------------------------------------- freezing and validation
def load_spec(root: pathlib.Path, plan: dict) -> dict:
    return yaml.safe_load((root / plan["spec_path"]).read_text())


def freeze_plan(plan: dict, spec: dict, root: pathlib.Path, environ, *, hash_inputs: bool = True):
    with overlay({**role_env(plan, environ), "FOXFIRE_RUN_ROOT": environ["FOXFIRE_RUN_ROOT"]}):
        return xe.freeze(spec, root=root, hash_inputs=hash_inputs)


def plans_of(manifest: dict, window: str | int) -> list[dict]:
    if str(window) == "all":
        return list(manifest["plans"])
    return [p for p in manifest["plans"] if p["window"] == int(window)]


def validate(manifest: dict, window, *, root: pathlib.Path, ledger_path, environ=None) -> list[str]:
    """Every check that can be made before production is stopped. Returns the problems (empty: go)."""
    environ = os.environ if environ is None else environ
    problems = []
    for p in plans_of(manifest, window):
        eid = p["experiment_id"]
        try:
            spec = load_spec(root, p)
        except OSError as e:
            problems.append(f"{eid}: spec unreadable: {e}")
            continue
        if spec_canonical_sha256(spec) != p["spec_sha256"]:
            problems.append(f"{eid}: spec differs from the manifest (spec_sha256)")
            continue
        if not p.get("plan_sha256"):
            problems.append(f"{eid}: the manifest has no host plan_sha256 (run `campaign.py freeze` on the host first)")
            continue
        try:
            fp = freeze_plan(p, spec, root, environ)
        except (xe.PlanError, KeyError, xe.NoFrozenCommandsError) as e:
            problems.append(f"{eid}: cannot freeze: {e}")
            continue
        if fp.plan_sha256 != p["plan_sha256"]:
            problems.append(f"{eid}: frozen plan {fp.plan_sha256[:12]} differs from the manifest {p['plan_sha256'][:12]} (drift)")
            continue
        try:
            with overlay(role_env(p, environ)):
                xe.preflight(fp, root=root)
        except xe.PlanError as e:
            problems.append(f"{eid}: preflight: {e}")
        try:
            ledger.require_scoped_authorization(fp.authorization_step, fp.experiment_id, fp.plan_sha256, ledger_path)
        except ledger.AuthorizationRequiredError as e:
            problems.append(f"{eid}: {e}")
    return problems


# ---------------------------------------------------------------- the child: one plan
def exec_plan(manifest: dict, eid: str, *, root: pathlib.Path, ledger_path, environ) -> int:
    """0 completed, 1 failed, 3 refused (nothing ran: authorization, drift or plan problem)."""
    p = next(x for x in manifest["plans"] if x["experiment_id"] == eid)
    spec = load_spec(root, p)
    os.environ.update(role_env(p, environ))
    run_dir = pathlib.Path(os.environ["FOXFIRE_RUN_ROOT"]) / f"executor-{eid}"
    try:
        rec = xe.execute_gpu(spec, run_dir=run_dir, ledger_path=ledger_path, root=root)
    except (ledger.AuthorizationRequiredError, xe.PlanError, KeyError) as e:
        print(f"REFUSED {eid}: {type(e).__name__}: {e}", file=sys.stderr)
        return 3
    return 0 if rec["outcome"] == "completed" else 1


# ---------------------------------------------------------------- runtime probes (injectable)
def _proc_rows() -> list[tuple[int, int, int, int]]:
    # Linux: read /proc directly. The window's systemd-run unit has no procps on PATH on NixOS (checked on esnixi).
    page_kib = os.sysconf("SC_PAGE_SIZE") // 1024
    rows = []
    for d in os.listdir("/proc"):
        if not d.isdigit():
            continue
        try:
            stat = open(f"/proc/{d}/stat").read()
        except OSError:                                   # the process exited between listdir and open
            continue
        f = stat[stat.rindex(")") + 2:].split()           # fields after comm: state ppid pgrp ... rss is field 24
        rows.append((int(d), int(f[1]), int(f[2]), int(f[21]) * page_kib))
    return rows
def _ps_rows() -> list[tuple[int, int, int, int]]:
    if os.path.isdir("/proc/self"):
        return _proc_rows()
    out = subprocess.run(["ps", "-A", "-o", "pid=,ppid=,pgid=,rss="], capture_output=True, text=True).stdout
    rows = []
    for line in out.splitlines():
        f = line.split()
        if len(f) == 4 and all(x.isdigit() for x in f):
            rows.append(tuple(int(x) for x in f))
    return rows


def rss_kib_of_group(pgid: int) -> int:
    return sum(r[3] for r in _ps_rows() if r[2] == pgid)


SYSTEM_SMI = "/run/current-system/sw/bin/nvidia-smi"   # the specs' FL_NVIDIA_SMI; the window's systemd-run unit has no nvidia-smi on PATH (esnixi)
def smi() -> str:
    env = os.environ.get("FL_NVIDIA_SMI") or os.environ.get("NVIDIA_SMI")
    if env:
        return env
    return shutil.which("nvidia-smi") or SYSTEM_SMI


def _smi_lines(args: list[str], timeout: float) -> list[str] | None:
    """Non-empty output lines of one nvidia-smi query, or None when the query failed (non-zero exit, timeout, not runnable)."""
    try:
        r = subprocess.run([smi(), *args], capture_output=True, text=True, timeout=max(0.1, timeout))
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0:
        return None
    return [x.strip() for x in r.stdout.splitlines() if x.strip()]


def gpu_used_mib(timeout: float = GPU_QUERY_TIMEOUT_S) -> float | None:
    """Whole-card memory.used of the one GPU; None when the query failed or its output is not exactly one number."""
    lines = _smi_lines(["--query-gpu=memory.used", "--format=csv,noheader,nounits"], timeout)
    if lines is None or len(lines) != 1:
        return None
    try:
        return float(lines[0])
    except ValueError:
        return None


def gpu_compute_pids(timeout: float = GPU_QUERY_TIMEOUT_S) -> list[int] | None:
    """Compute-app PIDs; [] only from a successful query with empty output. None when the query failed or a line is not a PID."""
    lines = _smi_lines(["--query-compute-apps=pid", "--format=csv,noheader"], timeout)
    if lines is None or not all(x.isdigit() for x in lines):
        return None
    return [int(x) for x in lines]


def group_alive(pgid: int) -> bool:
    return any(r[2] == pgid for r in _ps_rows())


def port_free(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(1)
        return s.connect_ex(("127.0.0.1", port)) != 0


@dataclass
class Runtime:
    clock: Callable[[], float] = time.time
    sleep: Callable[[float], None] = time.sleep
    rss_kib: Callable[[int], int] = rss_kib_of_group
    gpu_mib: Callable[[], float | None] = gpu_used_mib
    gpu_pids: Callable[[], list[int] | None] = gpu_compute_pids
    port_free: Callable[[int], bool] = port_free
    poll_s: float = 1.0
    mono: Callable[[], float] = time.monotonic      # intervals; the absolute deadline is also checked against the wall clock
    group_alive: Callable[[int], bool] = group_alive
    query_timeout_s: float = GPU_QUERY_TIMEOUT_S


@dataclass
class Controller:
    manifest: dict
    window: int
    root: pathlib.Path
    run_root: pathlib.Path
    ledger_path: pathlib.Path
    deadline: float
    rt: Runtime = field(default_factory=Runtime)
    budgets: part.Budgets = field(default_factory=part.Budgets)
    environ: dict = field(default_factory=lambda: dict(os.environ))
    python: str = sys.executable
    stop_requested: bool = False
    records: list = field(default_factory=list)
    fatal: str | None = None

    def __post_init__(self):
        # the absolute deadline as a monotonic instant, fixed once; remaining() takes the smaller of both clocks
        self._mono_deadline = self.rt.mono() + (self.deadline - self.rt.clock())

    # -- time accounting
    def remaining(self) -> float:
        return min(self.deadline - self.rt.clock(), self._mono_deadline - self.rt.mono())

    @property
    def reserve_s(self) -> float:
        """Kept free at the end of the window: the window's restore budget plus the stop grace of the controller unit (RuntimeMaxSec ends it there)."""
        return self.budgets.restore_s + self.budgets.kill_grace_s

    def monitor_slack_s(self, plan: dict) -> float:
        """Bounded monitoring overhead not in the plan estimate: overrun detection (one poll + one GPU query), the SIGINT-to-SIGKILL poll, spawn and
        result writes, and port checks in the last release poll."""
        return 2 * self.rt.poll_s + self.rt.query_timeout_s + SPAWN_SLACK_S + PORT_TIMEOUT_S * len(plan.get("ports", []))

    def plan_budget(self, plan: dict) -> dict:
        """The one budget for admission, execution limit and release. Admission needs `total_s` before the reserve; the execution limit is
        always estimate + allowance; the kill grace and the release allowance are always the full values."""
        b = {"estimate_s": plan["estimate_s"], "exec_allowance_s": EXEC_ALLOWANCE_S, "kill_grace_s": self.budgets.kill_grace_s,
             "release_s": self.budgets.gpu_free_s, "monitor_s": self.monitor_slack_s(plan)}
        b["exec_limit_s"] = b["estimate_s"] + b["exec_allowance_s"]
        b["total_s"] = b["exec_limit_s"] + b["kill_grace_s"] + b["release_s"] + b["monitor_s"]
        return b

    def admission(self, plan: dict) -> tuple[bool, float, dict]:
        b = self.plan_budget(plan)
        avail = self.remaining() - self.reserve_s
        return avail + 1e-3 >= b["total_s"], avail, b          # 1 ms: float rounding of epoch-scale sums

    # -- result file
    def write_result(self, final: bool = False, note: str = "") -> None:
        res = {"campaign": self.manifest.get("campaign_id"), "window": self.window, "deadline_epoch": self.deadline, "plans": self.records,
               "fatal": self.fatal, "final": final, "note": note, "acceptance_evaluated": False,
               "restoration": "performed by qwen4-window.sh when this controller exits (watcher, ExecStopPost, deadman); outage record in its LOG_DIR"}
        tmp = self.run_root / ".campaign-result.json.tmp"
        tmp.write_text(json.dumps(res, indent=1, sort_keys=True, default=str) + "\n")
        os.replace(tmp, self.run_root / "campaign-result.json")

    def _handler(self, signum, _frame):
        self.stop_requested = True

    # -- engine release: port free and no compute app on the GPU
    def release(self, plan: dict, child: subprocess.Popen | None) -> tuple[bool, str]:
        """Released = the plan's process group is gone, its ports are free and a successful GPU query shows no compute app. Bounded by the
        release allowance (monotonic): no query is started with less time than it may take, and a failed query never counts as released."""
        pgid = child.pid if child is not None else None
        if pgid:
            with contextlib.suppress(ProcessLookupError, PermissionError):
                os.killpg(pgid, signal.SIGKILL)
        end = self.rt.mono() + self.budgets.gpu_free_s
        why = "release allowance exhausted before any check"
        while True:
            left = end - self.rt.mono()
            if left <= 0:
                return False, why
            if child is not None:
                child.poll()
            gone = child is None or (child.returncode is not None and not self.rt.group_alive(pgid))
            busy_ports = [pt for pt in plan.get("ports", []) if not self.rt.port_free(pt)]
            left = end - self.rt.mono()
            if left <= 0:
                return False, why
            pids = self.rt.gpu_pids(min(self.rt.query_timeout_s, left))
            if gone and not busy_ports and pids == []:
                return True, ""
            why = (f"process group {'gone' if gone else 'still running'}; ports still busy {busy_ports}; GPU compute apps "
                   f"{pids if pids is not None else 'unknown (nvidia-smi query failed)'}")
            left = end - self.rt.mono()
            if left <= 0:
                return False, why
            self.rt.sleep(min(self.rt.poll_s, left))

    # -- one plan
    def run_plan(self, plan: dict) -> dict:
        eid = plan["experiment_id"]
        rec: dict[str, Any] = {"experiment_id": eid, "plan_sha256": plan["plan_sha256"], "status": "not_started"}
        ok, avail, budget = self.admission(plan)
        rec["budget"] = budget
        if not ok:
            rec.update(reason=f"insufficient time: {avail:.0f} s left before the {self.reserve_s} s reserve, plan needs {budget['total_s']:.0f} s")
            return rec
        try:                                           # read-only: the child consumes it when the plan starts
            ledger.require_scoped_authorization(plan["authorization_step"], eid, plan["plan_sha256"], self.ledger_path)
        except ledger.AuthorizationRequiredError as e:
            rec.update(status="refused", reason=str(e))
            return rec
        env = {**self.environ, **role_env(plan, self.environ), "FOXFIRE_RUN_ROOT": str(self.run_root)}
        log = self.run_root / f"controller-{eid}.log"
        argv = [self.python, str(HERE / "campaign.py"), "exec-plan", "--manifest", str(self.manifest["_path"]), "--plan", eid, "--root", str(self.root),
                "--ledger", str(self.ledger_path)]
        host_kib = plan["memory"]["host_mib_max"] * 1024
        gpu_mib = plan["memory"]["gpu_mib_max"]
        limit = budget["exec_limit_s"]
        # what must still fit after a verdict: the whole tail minus the detection lag (one poll + one query), which the verdict itself used
        tail = budget["kill_grace_s"] + budget["release_s"] + budget["monitor_s"] - (self.rt.poll_s + self.rt.query_timeout_s)
        ok, avail, _ = self.admission(plan)            # recheck after the authorization lookup and preparation, immediately before the spawn
        if not ok:
            rec.update(reason=f"insufficient time at spawn: {avail:.0f} s left before the {self.reserve_s} s reserve, plan needs {budget['total_s']:.0f} s")
            return rec
        with open(log, "wb") as lf:
            t0 = self.rt.mono()
            child = subprocess.Popen(argv, cwd=str(self.root), env=env, stdout=lf, stderr=subprocess.STDOUT, start_new_session=True)
        rec.update(status="running", started_epoch=self.rt.clock(), child_pid=child.pid, log=str(log), time_limit_s=limit, admitted_with_s=round(avail, 1))
        verdict, peak_rss, peak_gpu, sent_int = None, 0, 0.0, None
        while child.poll() is None:
            self.rt.sleep(self.rt.poll_s)
            if verdict is None:
                rss = self.rt.rss_kib(child.pid)
                peak_rss = max(peak_rss, rss)
                g = self.rt.gpu_mib(self.rt.query_timeout_s)
                peak_gpu = max(peak_gpu, g or 0.0)
                elapsed = self.rt.mono() - t0
                if self.stop_requested:
                    verdict = "interrupted"
                elif elapsed > limit:
                    verdict = "timeout"
                elif self.remaining() - self.reserve_s < tail:   # only after a clock discontinuity: admission reserved the full tail
                    verdict = "deadline"
                elif rss > host_kib:
                    verdict = "memory_limit"
                    rec["memory_detail"] = f"host RSS {rss // 1024} MiB over {plan['memory']['host_mib_max']} MiB"
                elif g is None:
                    verdict = "monitor_failed"
                    rec["memory_detail"] = "GPU memory query failed or malformed: GPU memory is not monitored"
                elif g > gpu_mib:
                    verdict = "memory_limit"
                    rec["memory_detail"] = f"GPU {g:.0f} MiB over {gpu_mib} MiB"
                if verdict:
                    with contextlib.suppress(ProcessLookupError, PermissionError):
                        os.killpg(child.pid, signal.SIGINT)         # the engine and server stop on SIGINT
                    sent_int = self.rt.mono()
            elif self.rt.mono() - sent_int >= self.budgets.kill_grace_s:
                with contextlib.suppress(ProcessLookupError, PermissionError):
                    os.killpg(child.pid, signal.SIGKILL)
                break                                              # the release allowance waits for the exit (bounded)
        rc = child.returncode
        rec.update(child_rc=rc, ended_epoch=self.rt.clock(), duration_s=round(self.rt.mono() - t0, 2), peak_host_rss_mib=peak_rss // 1024, peak_gpu_mib=peak_gpu)
        ok, why = self.release(plan, child)
        rc = child.returncode if rc is None else rc
        rec["child_rc"] = rc
        rec["release"] = {"ok": ok, "detail": why}
        if verdict:
            rec["status"] = verdict
        elif rc == 3:
            rec.update(status="refused", reason=log.read_text(errors="replace")[-400:])
        else:
            rp = self.run_root / f"executor-{eid}" / "result.json"
            result = json.loads(rp.read_text()) if rp.exists() else None
            rec.update(classify(result, plan["required_evidence"]))
            if rc not in (0, 1) and rec["status"] == "evidence_complete":
                rec.update(status="failed", reason=f"controller child exit {rc}")
            if rec["status"] == "failed" and rec.get("failed_commands"):
                hit = self.abort_reason(plan, rec["failed_commands"])
                if hit:
                    rec.update(status=hit[0], reason=hit[1])
        if not ok and rec["status"] not in FATAL:
            rec["status"] = "release_failed"
        return rec

    def abort_reason(self, plan: dict, failed: list[str]) -> tuple[str, str] | None:
        """The first abort pattern in the stderr files of the plan's failed commands (paths from the frozen spec)."""
        try:
            cmds = {c["id"]: c for c in load_spec(self.root, plan).get("commands", [])}
        except (OSError, yaml.YAMLError):
            return None
        for cid in failed:
            for out in cmds.get(cid, {}).get("outputs", []):
                if not out.endswith(".stderr"):
                    continue
                f = pathlib.Path(out.replace("${FOXFIRE_RUN_ROOT}", str(self.run_root)))
                try:
                    text = f.read_text(errors="replace")[-200_000:]
                except OSError:
                    continue
                for status, rx in ABORT_PATTERNS:
                    m = rx.search(text)
                    if m:
                        return status, f"{cid}: {f.name}: {text[max(0, m.start() - 120):m.end() + 120].strip()}"
        return None
    # -- the campaign window
    def run(self) -> int:
        self.run_root.mkdir(parents=True, exist_ok=True)
        old = {s: signal.signal(s, self._handler) for s in (signal.SIGTERM, signal.SIGINT)}
        code = EXIT_OK
        try:
            # production is stopped before the controller starts, so any GPU compute app now is unexpected ownership: end before any
            # plan starts or any authorization is consumed (a desktop client holding a context would otherwise fail the first release check)
            pids = self.rt.gpu_pids(self.rt.query_timeout_s)
            if pids != []:
                self.fatal = ("gpu_not_exclusive: GPU compute apps at start: " + (", ".join(map(str, pids)) if pids is not None
                                                                                   else "unknown (nvidia-smi query failed)"))
                code = EXIT_FATAL
            for plan in plans_of(self.manifest, self.window) if code == EXIT_OK else []:
                if self.stop_requested:
                    self.records.append({"experiment_id": plan["experiment_id"], "status": "not_started", "reason": "interrupted"})
                    code = EXIT_FATAL
                    continue
                rec = self.run_plan(plan)
                self.records.append(rec)
                self.write_result()
                if rec["status"] in FATAL:
                    self.fatal = f"{plan['experiment_id']}: {rec['status']}"
                    code = EXIT_FATAL
                    break
                if rec["status"] == "not_started" and "insufficient time" in rec.get("reason", ""):
                    code = EXIT_NO_TIME if code in (EXIT_OK, EXIT_NONFATAL) else code
                    break
                if rec["status"] in ("failed", "missing_evidence", "refused") and code == EXIT_OK:
                    code = EXIT_NONFATAL
            started = {r["experiment_id"] for r in self.records}
            for plan in plans_of(self.manifest, self.window):
                if plan["experiment_id"] not in started:
                    self.records.append({"experiment_id": plan["experiment_id"], "status": "not_started",
                                         "reason": self.fatal if self.fatal and self.fatal.startswith("gpu_not_exclusive")
                                         else "an earlier plan ended the window" if self.fatal or code == EXIT_NO_TIME else "not reached"})
            self.write_result(final=True)
        finally:
            for s, h in old.items():
                signal.signal(s, h)
        return code


def deadline_from(environ, state_dir: str) -> float:
    cands = []
    if environ.get("FOXFIRE_CAMPAIGN_DEADLINE"):
        cands.append(float(environ["FOXFIRE_CAMPAIGN_DEADLINE"]))
    armed = pathlib.Path(state_dir) / "armed"
    if armed.exists():
        for line in armed.read_text().splitlines():
            if line.startswith("deadline="):
                cands.append(float(line.split("=", 1)[1]))
    if not cands:
        raise SystemExit("campaign: no deadline: no armed window in " + state_dir + " and FOXFIRE_CAMPAIGN_DEADLINE is not set")
    return min(cands)


# ---------------------------------------------------------------- CLI
def cmd_freeze(a) -> int:
    m = load_manifest(a.manifest)
    root = pathlib.Path(a.root).resolve()
    for p in m["plans"]:
        spec = load_spec(root, p)
        if spec_canonical_sha256(spec) != p["spec_sha256"]:
            raise SystemExit(f"{p['experiment_id']}: spec differs from the manifest")
        fp = freeze_plan(p, spec, root, {**os.environ, "FOXFIRE_RUN_ROOT": p["run_root"]})     # the window's run root is a plan variable
        p["plan_sha256"] = fp.plan_sha256
        print(f"{p['experiment_id']} {fp.plan_sha256}")
    m["host_frozen"] = True
    pathlib.Path(a.out).write_text(json.dumps(m, indent=1, sort_keys=True) + "\n")
    return 0


def cmd_validate(a) -> int:
    m = load_manifest(a.manifest)
    problems = validate(m, a.window, root=pathlib.Path(a.root).resolve(), ledger_path=a.ledger)
    for x in problems:
        print("FAIL", x)
    print("validate: " + ("FAILED" if problems else "ok"), f"window={a.window}")
    return 1 if problems else 0


def cmd_run(a) -> int:
    m = load_manifest(a.manifest)
    m["_path"] = str(pathlib.Path(a.manifest).resolve())
    c = Controller(m, int(a.window), pathlib.Path(a.root).resolve(), pathlib.Path(os.environ["FOXFIRE_RUN_ROOT"]), pathlib.Path(a.ledger),
                   deadline_from(os.environ, a.state_dir))
    return c.run()


def cmd_exec_plan(a) -> int:
    m = load_manifest(a.manifest)
    return exec_plan(m, a.plan, root=pathlib.Path(a.root).resolve(), ledger_path=a.ledger, environ=os.environ)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, fn in (("freeze", cmd_freeze), ("validate", cmd_validate), ("run", cmd_run), ("exec-plan", cmd_exec_plan)):
        s = sub.add_parser(name)
        s.add_argument("--manifest", required=True)
        s.add_argument("--root", default=str(ROOT))
        s.set_defaults(fn=fn)
        if name == "freeze":
            s.add_argument("--out", required=True)
        else:
            s.add_argument("--ledger", default=str(ledger.DEFAULT_LEDGER_PATH))
        if name in ("validate", "run"):
            s.add_argument("--window", required=True)
        if name == "run":
            s.add_argument("--state-dir", default=os.environ.get("STATE_DIR", STATE_DIR_DEFAULT))
        if name == "exec-plan":
            s.add_argument("--plan", required=True)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
