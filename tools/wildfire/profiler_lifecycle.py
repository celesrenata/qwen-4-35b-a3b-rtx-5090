#!/usr/bin/env python3
"""Profiler lifecycle for GRIDLOCK traces: capture duration is separate from server lifetime (CPU only; nothing here starts an engine on its own).
  profiler_lifecycle.py wrapper --cell ID --delay S --duration S [--runroot DIR] [--graph-trace graph|node]   the lifecycle-safe nsys argv
  profiler_lifecycle.py check --lifecycle lifecycle.json --requests requests.json [--cell DIR] [--expected N]   the state machine verdict of one profiled cell
Why (docs/GRIDLOCK_PROFILING_METHOD.md, Correction 2): `nsys profile --duration=N` ends the session when N seconds of collection have passed, and `--kill` defaults to
`sigterm`: nsys signals the application's process group, so the ten-second capture ended the inference server. Measured on the pinned Nsight Systems 2026.1.3.425
with a CPU-only dummy process (gremlin-1, results/wildfire2/ notes): default kill -> the application received SIGTERM at the end of the duration (rc 143); `--kill=none` -> the
application kept running, the .nsys-rep and .sqlite were written, and SIGINT sent to the application itself shut it down cleanly and ended nsys with rc 0. SIGINT sent to the
nsys launcher with `--kill=none` leaves the application running (nsys no longer forwards a signal), so ServerProc.stop() (which signals the process it started, the wrapper) is
not enough: ProfiledServerProc signals the server process itself.
Lifecycle states, in order (a cell is `qualified_eligible` only when every one is reached and checked):
  startup_warmup -> capture_start -> active_decode -> capture_stop (server alive) -> requests_complete -> clean_shutdown -> export
A truncated cohort (fewer valid completed requests than the cell sent), a server that died before the explicit stop, an unclean shutdown, a missing trace file, or a capture that did
not overlap decode is `diagnostic_only`: it can say which path ran and never yields a qualified throughput. Matching unprofiled controls are still required (profiling_plan.py)."""
from __future__ import annotations
import argparse
import json
import os
import pathlib
import signal
import subprocess
import sys
import threading
import time
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "server_regress"))
import profiling_plan as pp  # noqa: E402
STATES = ["startup_warmup", "capture_start", "active_decode", "capture_stop", "requests_complete", "clean_shutdown", "export"]
QUALIFIED_ELIGIBLE, DIAGNOSTIC = "qualified_eligible", "diagnostic_only"
MIN_CAPTURE_COVERAGE = 0.80      # of the time with any decode active inside the capture, the fraction with the cell's nominal number of decodes overlapping (the burst overlap gate's value)
MIN_DUTY = 0.30                  # fraction of the capture window with any decode active (bursts are separated by the harness's 2 s gap, so a window is never fully busy)
EXPORT_GRACE_S = 90.0            # nsys finalizes the report and exports the sqlite after the server exits (gen_gridlock_cells_h.TRACE_EXTRA_S)
ALIVE_MARGIN_S = 1.0             # the server must be alive this long after the capture ends
def nsys_wrapper(cell: str, runroot: str, delay_s: int, duration_s: int = 10, graph_trace: str = "graph") -> tuple[list[str], list[str]]:
    """(argv prefix, output files) of the lifecycle-safe nsys recipe: profiling_plan.nsys_wrapper plus `--kill=none` (the only option added: it is the one measured on 2026.1.3.425).
    `--kill=none`: the end of the capture (and of the session) sends no signal to the server. The explicit shutdown is ProfiledServerProc.stop()."""
    argv, out = pp.nsys_wrapper(cell, runroot, delay_s, duration_s, graph_trace)
    i = argv.index("--force-overwrite=true")
    argv[i:i] = ["--kill=none"]
    return argv, out
def killing_wrapper_defect(argv: list[str]) -> str | None:
    """The reason an nsys argv ends the server with the capture, or None. Applies to every frozen Campaign G and H trace cell (none sets --kill)."""
    if not argv or "nsys" not in argv[0].lower() or "profile" not in argv[:3]:
        return None
    kill = next((a.split("=", 1)[1] for a in argv if a.startswith("--kill=")), None)
    if kill in (None, "sigterm", "sigkill") or (kill and kill.isdigit()):
        return f"nsys profile without --kill=none (kill={kill or 'default sigterm'}): the end of the {next((a for a in argv if a.startswith('--duration=')), '--duration')} capture signals the server"
    return None
# ------------------------------------------------------------------------------------------------------------------ process control
def _ps() -> list[tuple[int, int, str]]:
    out = subprocess.run(["ps", "-axo", "pid=,ppid=,args="], capture_output=True, text=True, check=False).stdout
    rows = []
    for line in out.splitlines():
        p = line.split(None, 2)
        if len(p) == 3 and p[0].isdigit() and p[1].isdigit():
            rows.append((int(p[0]), int(p[1]), p[2]))
    return rows
def descendants(root: int) -> list[tuple[int, str]]:
    rows = _ps()
    kids: dict[int, list[tuple[int, str]]] = {}
    for pid, ppid, args in rows:
        kids.setdefault(ppid, []).append((pid, args))
    out, todo = [], [root]
    while todo:
        for pid, args in kids.get(todo.pop(), []):
            out.append((pid, args))
            todo.append(pid)
    return out
def find_server(root: int, server_argv0: str, skip=("nsys", "nsys-launcher", "nsys-tee")) -> int | None:
    """The descendant of the wrapper whose executable is the server's (basename of its argv[0]); the profiler's own processes are never the target."""
    want = os.path.basename(server_argv0)
    for pid, args in descendants(root):
        exe = os.path.basename(args.split()[0]) if args.split() else ""
        if exe in skip or "nsys" in exe:
            continue
        if exe == want or (len(want) > 15 and exe == want[:15]):
            return pid
    return None
def pid_alive(pid: int | None) -> bool:
    if not pid:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    try:
        st = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True, check=False).stdout.strip()
    except OSError:
        return True
    return bool(st) and not st.startswith("Z")
import proc_scope  # noqa: E402


class ProfiledServerProc(proc_scope.OwnedServer):
    """A server launched under a profiler wrapper, in an OWNED process group (tools/wildfire/proc_scope.py). FOXFIRE FLIGHTCHECK: in WILDFIRE II B1 the process found by its executable
    name below the wrapper was the engine CHILD; SIGINT ended only the child, the server supervisor restarted it and kept the port. Now the server is the process that LISTENS on the port and
    belongs to the owned group (and carries this cell's FOXFIRE_CELL_ID); find_server() is no longer used to choose a signal target.
    start() waits for /health, verifies that identity and samples the supervisor's liveness. stop(): SIGINT to the supervisor, bounded wait; the wrapper finalizes and exports within the export
    grace; scoped escalation (SIGTERM, then SIGKILL, of the owned group only). Records `lifecycle` (monotonic seconds relative to launch) for evaluate(), with three independent facts:
    capture_termination (did the server outlive the capture), normal_shutdown (did the supervisor exit on the SIGINT, unescalated) and cleanup (group empty, port free, GPU released)."""
    def __init__(self, cmd: list[str], base_url: str, log_prefix: str, server_argv0: str, *, delay_s: float, duration_s: float, ready_timeout: float = 900.0,
                 grace: float = 60.0, export_grace: float = EXPORT_GRACE_S, outputs: list[str] | None = None, poll_s: float = 0.25, **kw):
        super().__init__(cmd, base_url, log_prefix, ready_timeout, grace, export_grace=export_grace, engine=server_argv0, **kw)
        self.server_argv0, self.delay_s, self.duration_s, self.outputs, self.sample_s = server_argv0, delay_s, duration_s, outputs or [], poll_s
        self.t0 = None
        self.alive: list[tuple[float, bool]] = []
        self.lifecycle: dict = {}
        self._stop_evt = threading.Event()
        self._th = None
    def now(self) -> float:
        return time.monotonic() - self.t0
    def start(self) -> bool:
        self.t0 = time.monotonic()
        ok = super().start()
        self.lifecycle.update(launch_t=0.0, ready_t=self.now() if ok else None, delay_s=self.delay_s, duration_s=self.duration_s, wrapper_pid=self.proc.pid if self.proc else None,
                              owned_group=self.pgid, cell_id=self.cell_id, identity=self.provenance)
        if self.refused:
            self.lifecycle["identity_refused"] = self.refused
        if ok:
            self.lifecycle["server_pid"] = self.server_pid
            self.lifecycle["server_found_by"] = "listener of the port inside the owned process group (not the executable name)"
            self._th = threading.Thread(target=self._sample, daemon=True)
            self._th.start()
        return ok
    def _sample(self) -> None:
        while not self._stop_evt.is_set():
            self.alive.append((round(self.now(), 3), pid_alive(self.server_pid)))
            self._stop_evt.wait(self.sample_s)
    def stop(self) -> dict:
        """Explicit clean shutdown. Returns the server_stop record (agent_load's report field) with the lifecycle fields added."""
        if self.proc is None:
            return {}
        t_sig = self.now()
        was_alive = pid_alive(self.server_pid)
        self.alive.append((round(t_sig, 3), was_alive))
        self._stop_evt.set()
        if self._th:
            self._th.join(timeout=2)
        rec = super().stop()
        ev = {e["what"]: e["t"] for e in rec.get("events", [])}
        t_exit = t_sig + ev.get("supervisor_exited", rec["exit_latency_s"])
        killed = rec["escalation"] != "none"
        died = [t for t, a in self.alive if not a]
        self.lifecycle.update(stop_signal_t=t_sig, server_alive_at_stop=was_alive, server_exit_t=t_exit, wrapper_exit_t=self.now(), wrapper_returncode=rec["returncode"], killed_after_grace=killed,
                              alive_samples=self.alive, outputs={p: (os.path.getsize(p) if os.path.isfile(p) else None) for p in self.outputs},
                              capture_termination={"server_outlived_capture": bool(was_alive), "capture_end_t": (self.delay_s or 0) + (self.duration_s or 0),
                                                   "first_dead_sample_t": died[0] if died else None},
                              normal_shutdown={"supervisor_exited_on_sigint": "supervisor_exited" in ev and "sigterm_group" not in ev, "exit_latency_s": round(t_exit - t_sig, 3),
                                               "escalation": rec["escalation"], "wrapper_returncode": rec["returncode"]},
                              cleanup=rec["cleanup"], stop_events=rec["events"])
        return {"returncode": rec["returncode"], "killed_after_grace": killed, "exit_latency_s": round(t_exit - t_sig, 2), "explicit_stop": True, "server_alive_at_stop": was_alive,
                "escalation": rec["escalation"], "cleanup": rec["cleanup"], "owned_group": rec["owned_group"], "clean": rec["clean"]}
# ------------------------------------------------------------------------------------------------------------------ evaluation
def coverage(window: tuple[float, float], intervals: list[tuple[float, float]], need: int) -> float:
    """Fraction of `window` during which at least `need` of the intervals are active at once."""
    w0, w1 = window
    if w1 <= w0:
        return 0.0
    ev = []
    for a, b in intervals:
        a, b = max(a, w0), min(b, w1)
        if b > a:
            ev += [(a, 1), (b, -1)]
    ev.sort()
    n, last, tot = 0, w0, 0.0
    for t, d in ev:
        if n >= need:
            tot += t - last
        n, last = n + d, t
    return tot / (w1 - w0)
def evaluate(lc: dict, requests: list[dict], *, expected: int | None = None, level: int = 1, cell_dir=None, stdout_path=None, unprofiled: float | None = None, profiled: float | None = None,
             min_coverage: float = MIN_CAPTURE_COVERAGE) -> dict:
    """The lifecycle verdict. `lc`: ProfiledServerProc.lifecycle (monotonic seconds from launch). `requests`: agent_load request records with t_submit/t_end on the SAME clock,
    shifted by `lc['client_t0']` (seconds from launch at which the client's t=0 happened; 0 when absent). `level`: the nominal sessions of the profiled cell, which the capture must actually overlap."""
    shift = lc.get("client_t0", 0.0)
    reasons: dict[str, str] = {}
    ok = [r for r in requests if r.get("ok")]
    n_exp = expected if expected is not None else len(requests)
    spans = [(r["t_submit"] + shift, r["t_end"] + shift) for r in ok]
    ready, delay, dur = lc.get("ready_t"), lc.get("delay_s"), lc.get("duration_s")
    cap0 = (lc.get("capture_start_t") if lc.get("capture_start_t") is not None else (lc.get("launch_t", 0.0) + delay)) if delay is not None else None
    cap1 = (cap0 + dur) if cap0 is not None and dur is not None else None
    reached: list[str] = []
    # 1 startup and warmup: healthy, and the capture starts after the first completed (warm) request
    first_end = min((b for _, b in spans), default=None)
    if ready is None:
        reasons["startup_warmup"] = "server never became healthy"
    elif first_end is None or cap0 is None or cap0 < first_end:
        reasons["startup_warmup"] = "capture starts before the first warm request completed (cold initialization inside the capture)"
    else:
        reached.append("startup_warmup")
    # 2 capture start
    if cap0 is None:
        reasons["capture_start"] = "no capture schedule"
    elif not spans or cap0 >= max(b for _, b in spans):
        reasons["capture_start"] = "capture starts after the last benchmark request ended: nothing was captured"
    elif "startup_warmup" in reached:
        reached.append("capture_start")
    # 3 representative active decode: the capture window is covered by the nominal number of overlapping decodes
    if cap1 is not None and spans:
        duty = coverage((cap0, cap1), spans, 1)
        cov = coverage((cap0, cap1), spans, level) / duty if duty > 0 else 0.0
        lc["capture_duty"], lc["capture_coverage"] = duty, cov
        if duty < MIN_DUTY:
            reasons["active_decode"] = f"only {duty:.2f} of the capture window has any decode active (need {MIN_DUTY}): the capture is mostly idle"
        elif cov < min_coverage:
            reasons["active_decode"] = f"only {cov:.2f} of the active decode time in the capture has {level} overlapping decode(s) (need {min_coverage}): nominal sessions are not overlapping decode"
        elif "capture_start" in reached:
            reached.append("active_decode")
    # 4 capture stop without server termination: the server stays alive past the capture end, until the explicit stop
    samples = lc.get("alive_samples") or []
    stop_t = lc.get("stop_signal_t")
    died = [t for t, a in samples if not a and (stop_t is None or t <= stop_t)]
    if cap1 is None or not samples:
        reasons["capture_stop"] = "no liveness samples"
    elif died and died[0] < cap1 + ALIVE_MARGIN_S:
        reasons["capture_stop"] = f"the server died at {died[0]:.1f} s, at or before the capture end {cap1:.1f} s + {ALIVE_MARGIN_S} s (profiler-terminated server)"
    elif died:
        reasons["capture_stop"] = f"the server died at {died[0]:.1f} s, before the explicit shutdown at {stop_t}"
    elif "active_decode" in reached:
        reached.append("capture_stop")
    # 5 all benchmark requests complete (a truncated cohort never qualifies)
    last_end = max((b for _, b in spans), default=None)
    if len(ok) < n_exp:
        reasons["requests_complete"] = f"truncated cohort: {len(ok)} of {n_exp} requests completed and valid"
    elif any(r.get("finish_reason") not in ("length", "stop") for r in ok):
        reasons["requests_complete"] = "a request ended without a length or stop finish reason"
    elif died and last_end is not None and died[0] < last_end:
        reasons["requests_complete"] = "a request was still running when the server died"
    elif "capture_stop" in reached:
        reached.append("requests_complete")
    # 6 explicit clean shutdown: signalled by the harness after the last request, server exited on its own, not killed, wrapper returned 0
    sd = []
    if stop_t is None:
        sd.append("no explicit stop was issued")
    else:
        if last_end is not None and stop_t < last_end:
            sd.append("the stop was issued before the last request ended")
        if not lc.get("server_alive_at_stop"):
            sd.append("the server was already gone at the stop")
    if lc.get("killed_after_grace"):
        sd.append("killed after the grace")
    if lc.get("wrapper_returncode") not in (0,):
        sd.append(f"wrapper returncode {lc.get('wrapper_returncode')}")
    if stdout_path is not None:
        try:
            if not any(x.strip() == pp.STOPPED_LINE for x in pathlib.Path(stdout_path).read_text(errors="replace").splitlines()):
                sd.append(f"server.stdout has no `{pp.STOPPED_LINE}` line")
        except OSError:
            sd.append("server.stdout is missing")
    if cell_dir is not None:
        cs = pp.clean_shutdown(cell_dir)
        if not cs["clean"]:
            sd += cs["reasons"]
    if sd:
        reasons["clean_shutdown"] = "; ".join(sd)
    elif "requests_complete" in reached:
        reached.append("clean_shutdown")
    # 7 export
    outs = lc.get("outputs") or {}
    missing = [p for p, s in outs.items() if not s]
    if not outs:
        reasons["export"] = "no trace outputs recorded"
    elif missing:
        reasons["export"] = "missing or empty: " + ", ".join(missing)
    elif "clean_shutdown" in reached:
        reached.append("export")
    label = QUALIFIED_ELIGIBLE if len(reached) == len(STATES) and not reasons else DIAGNOSTIC
    res = {"label": label, "states_reached": reached, "highest_state": reached[-1] if reached else None, "reasons": reasons, "throughput_qualified": False,
           "capture_window": [cap0, cap1], "capture_coverage": lc.get("capture_coverage"), "capture_duty": lc.get("capture_duty"), "requests": {"expected": n_exp, "valid": len(ok)}}
    ov = pp.overhead_verdict(unprofiled, profiled)
    res["overhead"] = ov
    # qualified throughput needs the whole lifecycle AND a matched control within the overhead limit; the trace itself is never a production rate
    res["throughput_qualified"] = label == QUALIFIED_ELIGIBLE and ov["verdict"] == pp.QUANTITATIVE
    if label == QUALIFIED_ELIGIBLE and not res["throughput_qualified"]:
        res["reasons"]["overhead"] = ov["reason"]
    return res
def check_cell(lifecycle_path, requests_path, *, cell_dir=None, expected=None, level=1, unprofiled=None, profiled=None) -> dict:
    lc = json.loads(pathlib.Path(lifecycle_path).read_text())
    reqs = json.loads(pathlib.Path(requests_path).read_text())
    return evaluate(lc, reqs, expected=expected, level=level, cell_dir=cell_dir, unprofiled=unprofiled, profiled=profiled)
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    w = sub.add_parser("wrapper")
    w.add_argument("--cell", required=True)
    w.add_argument("--runroot", default="/var/lib/foxfire/runs/${FOXFIRE_RUN}")
    w.add_argument("--delay", type=int, required=True)
    w.add_argument("--duration", type=int, default=10)
    w.add_argument("--graph-trace", default="graph")
    c = sub.add_parser("check")
    c.add_argument("--lifecycle", required=True)
    c.add_argument("--requests", required=True)
    c.add_argument("--cell")
    c.add_argument("--expected", type=int)
    c.add_argument("--level", type=int, default=1)
    c.add_argument("--unprofiled-tok-s", type=float)
    c.add_argument("--profiled-tok-s", type=float)
    a = ap.parse_args(argv)
    if a.cmd == "wrapper":
        try:
            print(json.dumps(nsys_wrapper(a.cell, a.runroot, a.delay, a.duration, a.graph_trace)[0]))
        except ValueError as e:
            print(f"profiler_lifecycle: {e}", file=sys.stderr)
            return 2
        return 0
    print(json.dumps(check_cell(a.lifecycle, a.requests, cell_dir=a.cell, expected=a.expected, level=a.level, unprofiled=a.unprofiled_tok_s, profiled=a.profiled_tok_s), indent=1, sort_keys=True))
    return 0
if __name__ == "__main__":
    sys.exit(main())
