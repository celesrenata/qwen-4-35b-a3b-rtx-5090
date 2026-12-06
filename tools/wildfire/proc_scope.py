#!/usr/bin/env python3
"""Owned process scope for experimental servers (FOXFIRE FLIGHTCHECK, directive section 6; CPU only, starts only the command it is given).
WILDFIRE II B1: ProfiledServerProc found the server by executable name and signalled it; the process it found was the engine CHILD, the supervisor stayed alive, restarted its child and
kept the port, the next cell's requests were answered by the stale server and its own server could not bind. The repair is ownership, not name matching:
  start    the server command runs in its OWN session/process group (start_new_session; pgid == the pid of the process we started). A profiler launcher starts its application in a process
           group of its own (measured on Nsight Systems 2026.1.3, tests/wildfire/fixtures/profiler/fake_nsys.py), so the owned scope is that group PLUS every process group recorded among
           the launched process's descendants while they were descendants. Nothing outside the owned groups is ever signalled.
           FOXFIRE_CELL_ID=<cell>:<nonce> is put in the server's environment. Before the launch the previous cell's record must show a clean stop and the port must be free.
           After /health answers, readiness is accepted only when (a) the process that listens on the port is a member of OUR group and (b) its environment carries OUR cell id (the
           engine does not echo it, so provenance is the environment nonce plus group membership) and (c) an engine child exists below it. Otherwise the cell is refused and the
           requests are never sent: a stale server's /health cannot be taken for the new server's.
  stop     bounded graceful shutdown, then scoped escalation, all inside the owned group: SIGINT to the supervisor (the measured clean path: the profiler's launcher with --kill=none does
           not forward a signal), wait `grace`; SIGTERM to the group, `term_grace`; SIGKILL to the group, `kill_grace`. No pkill, no name match, no signal to any pid outside the group.
           Then three independent facts: the supervisor exited, no member of the group remains (supervisor, engine children, any descendant), the port is free, no group pid holds the GPU.
  Registry <run root>/.owned-servers/port-<port>.json keeps the record across the harness processes of one plan: the next cell refuses to start while the previous one is not clean.
The module never calls pkill/killall, never reads a process name to decide whom to signal, and never signals a pid it did not start or find in its own group."""
from __future__ import annotations
import json
import os
import pathlib
import re
import signal
import socket
import subprocess
import sys
import time
import uuid

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "server_regress"))

CELL_ENV = "FOXFIRE_CELL_ID"
SIGINT_GRACE_S, TERM_GRACE_S, KILL_GRACE_S, EXPORT_GRACE_S = 60.0, 10.0, 10.0, 10.0


# ---------------------------------------------------------------------------------------------------------------------------------- process facts (injectable in tests)
PS_CANDIDATES = ("/bin/ps", "/usr/bin/ps", "/run/current-system/sw/bin/ps")


def _proc_rows() -> list[dict]:
    """Linux: /proc directly (the window's systemd-run unit and the plans' hermetic step environment have no procps on PATH; campaign.py reads /proc for the same reason)."""
    rows = []
    for d in os.listdir("/proc"):
        if not d.isdigit():
            continue
        try:
            stat = open(f"/proc/{d}/stat").read()
            args = open(f"/proc/{d}/cmdline", "rb").read().replace(b"\0", b" ").decode(errors="replace").strip()
        except OSError:
            continue
        f = stat[stat.rindex(")") + 2:].split()                # state ppid pgrp ...
        rows.append({"pid": int(d), "ppid": int(f[1]), "pgid": int(f[2]), "stat": f[0], "args": args})
    return rows


def ps_bin() -> str:
    import shutil
    return next((c for c in PS_CANDIDATES if os.path.exists(c)), None) or shutil.which("ps") or "ps"


def ps_rows() -> list[dict]:
    if os.path.isdir("/proc/self"):
        return _proc_rows()
    out = subprocess.run([ps_bin(), "-axo", "pid=,ppid=,pgid=,stat=,args="], capture_output=True, text=True, check=False).stdout
    rows = []
    for line in out.splitlines():
        p = line.split(None, 4)
        if len(p) >= 4 and p[0].isdigit() and p[1].isdigit() and p[2].isdigit():
            rows.append({"pid": int(p[0]), "ppid": int(p[1]), "pgid": int(p[2]), "stat": p[3], "args": p[4] if len(p) > 4 else ""})
    return rows


def group_members(pgid: int, rows: list[dict] | None = None) -> list[dict]:
    """Live (non-zombie) members of a process group."""
    return [r for r in (rows if rows is not None else ps_rows()) if r["pgid"] == pgid and not r["stat"].startswith("Z")]


LSOF_CANDIDATES = ("/usr/sbin/lsof", "/usr/bin/lsof", "/run/current-system/sw/bin/lsof")


def listener_pids(port: int) -> list[int] | None:
    """pids that listen on TCP `port`, or None when the host cannot say. Linux: /proc/net/tcp{,6} inode to /proc/<pid>/fd (the window's unit has no procps or lsof on PATH);
    elsewhere lsof (macOS development hosts, the CPU certification)."""
    if os.path.isdir("/proc/self"):
        inodes = set()
        for f in ("/proc/net/tcp", "/proc/net/tcp6"):
            try:
                for line in open(f).read().splitlines()[1:]:
                    c = line.split()
                    if c[3] == "0A" and int(c[1].rsplit(":", 1)[1], 16) == port:
                        inodes.add(c[9])
            except OSError:
                pass
        pids: set[int] = set()
        for d in os.listdir("/proc") if inodes else []:
            if not d.isdigit():
                continue
            try:
                fds = os.listdir(f"/proc/{d}/fd")
            except OSError:
                continue
            for fd in fds:
                try:
                    t = os.readlink(f"/proc/{d}/fd/{fd}")
                except OSError:
                    continue
                if t.startswith("socket:[") and t[8:-1] in inodes:
                    pids.add(int(d))
        return sorted(pids)
    import shutil
    lsof = shutil.which("lsof") or next((c for c in LSOF_CANDIDATES if os.path.exists(c)), None)
    if lsof is None:
        return None
    r = subprocess.run([lsof, "-nP", f"-iTCP:{port}", "-sTCP:LISTEN", "-t"], capture_output=True, text=True, check=False)
    if r.returncode not in (0, 1):
        return None
    return sorted({int(x) for x in r.stdout.split() if x.isdigit()})


def environ_of(pid: int) -> str | None:
    """The environment of a process as text (`KEY=value` pairs), or None when it cannot be read. Linux /proc/<pid>/environ; elsewhere `ps eww`."""
    try:
        return open(f"/proc/{pid}/environ", "rb").read().replace(b"\0", b" ").decode(errors="replace")
    except OSError:
        pass
    r = subprocess.run([ps_bin(), "eww", "-p", str(pid), "-o", "command="], capture_output=True, text=True, check=False)
    return r.stdout if r.returncode == 0 and r.stdout.strip() else None


def port_free(port: int) -> bool:
    if listener_pids(port):                                     # None (cannot say) falls through to the connect probe
        return False
    with socket.socket() as s:
        s.settimeout(1)
        return s.connect_ex(("127.0.0.1", port)) != 0


def gpu_compute_pids() -> list[int] | None:
    """Compute-app pids by nvidia-smi (FL_NVIDIA_SMI, else PATH); None when it cannot say (not installed or the query failed)."""
    smi = os.environ.get("FL_NVIDIA_SMI") or os.environ.get("NVIDIA_SMI") or "nvidia-smi"
    try:
        r = subprocess.run([smi, "--query-compute-apps=pid", "--format=csv,noheader"], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0:
        return None
    lines = [x.strip() for x in r.stdout.splitlines() if x.strip()]
    return [int(x) for x in lines] if all(x.isdigit() for x in lines) else None


class Facts:
    """The probes OwnedServer uses; replaced field by field in tests."""
    def __init__(self, **kw):
        self.ps_rows, self.listener_pids, self.environ_of, self.port_free, self.gpu_compute_pids = ps_rows, listener_pids, environ_of, port_free, gpu_compute_pids
        self.sleep, self.mono = time.sleep, time.monotonic
        for k, v in kw.items():
            setattr(self, k, v)


# ---------------------------------------------------------------------------------------------------------------------------------- the previous cell must be gone
def registry_path(log_prefix: str, port: int) -> pathlib.Path:
    """<run root>/.owned-servers/port-<port>.json: the run root is the parent of the cell directory (every generated step writes its server logs under <run root>/<cell>/)."""
    return pathlib.Path(os.path.abspath(log_prefix)).parent.parent / ".owned-servers" / f"port-{port}.json"


def previous_cell_issues(reg: pathlib.Path, port: int, facts: Facts, notes: list[str] | None = None) -> list[str]:
    """Why the next cell must not start now: the previous owned server is not gone (supervisor, engine children, any descendant: any live member of its group), a GPU compute app is still
    present (production is stopped during a window, so any compute app is a previous server that has not released the card), or the port is busy. A previous cell whose harness died before it
    recorded the stop is not a refusal when all of this holds; it is noted."""
    issues: list[str] = []
    rec = None
    if reg.exists():
        try:
            rec = json.loads(reg.read_text())
        except ValueError:
            issues.append(f"{reg} is unreadable: the previous cell's record cannot be trusted")
    if rec:
        groups = set(rec.get("pgids") or ([rec["pgid"]] if rec.get("pgid") else []))
        rows = facts.ps_rows()
        live = [r for r in rows if r["pgid"] in groups and not r["stat"].startswith("Z")]
        if live:
            issues.append(f"the previous cell {rec.get('cell_id')} still has {len(live)} live member(s) in its process group(s) {sorted(groups)}: {[m['pid'] for m in live]}")
        elif rec.get("state") != "stopped" and notes is not None:
            notes.append(f"the previous cell {rec.get('cell_id')} recorded no clean stop (state {rec.get('state')!r}); its process group {rec.get('pgid')} is gone")
    held = facts.gpu_compute_pids()
    if held:
        issues.append(f"GPU compute app(s) {held} still present: the previous server has not released the GPU")
    elif held is None and rec and rec.get("gpu_query") == "ok":
        issues.append("the GPU compute-app query failed: the previous server's release is not verified")
    if not facts.port_free(port):
        issues.append(f"port {port} is not free: listener pid(s) {facts.listener_pids(port)}")
    return issues


def wait_previous_cell(reg: pathlib.Path, port: int, facts: Facts, timeout: float, poll: float = 0.25) -> tuple[list[str], list[str]]:
    """previous_cell_issues, polled for at most `timeout` seconds (the GPU and the port are released shortly after the process exits). -> (issues, notes)."""
    end = facts.mono() + timeout
    while True:
        notes: list[str] = []
        issues = previous_cell_issues(reg, port, facts, notes)
        if not issues or facts.mono() >= end:
            return issues, notes
        facts.sleep(poll)


# ---------------------------------------------------------------------------------------------------------------------------------- the owned server
class OwnedServer:
    """Drop-in for server_regress.client.ServerProc (start() -> bool, stop() -> dict) that owns the server's process group."""
    def __init__(self, cmd: list[str], base_url: str, log_prefix: str, ready_timeout: float = 900.0, grace: float = SIGINT_GRACE_S, *, term_grace: float = TERM_GRACE_S,
                 kill_grace: float = KILL_GRACE_S, export_grace: float = EXPORT_GRACE_S, cell: str | None = None, facts: Facts | None = None, poll_s: float = 0.05,
                 engine: str | None = None, previous_wait: float = 30.0, guard: bool = True):
        self.cmd, self.base_url, self.log_prefix = cmd, base_url, log_prefix
        self.ready_timeout, self.grace, self.term_grace, self.kill_grace, self.export_grace, self.poll_s = ready_timeout, grace, term_grace, kill_grace, export_grace, poll_s
        self.port = int(base_url.rsplit(":", 1)[1].split("/")[0])
        self.cell = cell or pathlib.Path(os.path.abspath(log_prefix)).parent.name
        self.nonce = uuid.uuid4().hex[:12]
        self.cell_id = f"{self.cell}:{self.nonce}"
        self.facts = facts or Facts()
        self.proc: subprocess.Popen | None = None
        self.pgid: int | None = None
        self.server_pid: int | None = None            # the supervisor: the process that listens on the port
        self.refused: list[str] = []
        self.provenance: dict = {}
        self.registry = registry_path(log_prefix, self.port)
        self.stop_record: dict = {}
        self.engine = engine or cmd[0]                # the server executable whose process must hold the port
        self.previous_wait, self.use_guard, self.guard = previous_wait, guard, None
        self.own_pgid = os.getpgid(0)
        self.owned_pgids: set[int] = set()

    # -- bookkeeping
    def _write_registry(self, **kw) -> None:
        self.registry.parent.mkdir(parents=True, exist_ok=True)
        rec = {"cell_id": self.cell_id, "port": self.port, "pgid": self.pgid, "pgids": sorted(self.owned_pgids), "supervisor_pid": self.server_pid, **kw}
        tmp = self.registry.with_name(self.registry.name + f".{os.getpid()}.tmp")
        tmp.write_text(json.dumps(rec, indent=1, sort_keys=True) + "\n")
        os.replace(tmp, self.registry)

    def _write_provenance(self) -> None:
        pathlib.Path(self.log_prefix + ".provenance.json").write_text(json.dumps(self.provenance, indent=1, sort_keys=True) + "\n")

    def refresh_owned(self, rows: list[dict] | None = None) -> list[dict]:
        """Record the process groups of the launched process's descendants (the profiler's application lives in its own group). -> rows."""
        rows = rows if rows is not None else self.facts.ps_rows()
        if not self.pgid:
            return rows
        kids: dict[int, list[dict]] = {}
        for r in rows:
            kids.setdefault(r["ppid"], []).append(r)
        todo = [self.proc.pid] + [r["pid"] for r in rows if r["pgid"] in self.owned_pgids]
        seen: set[int] = set()
        new = []
        while todo:
            pid = todo.pop()
            if pid in seen:
                continue
            seen.add(pid)
            for r in kids.get(pid, []):
                if r["pgid"] not in self.owned_pgids and r["pgid"] not in (0, 1, self.own_pgid):
                    self.owned_pgids.add(r["pgid"])
                    new.append(r["pgid"])
                todo.append(r["pid"])
        if new and self.guard is not None:
            try:
                self.guard.stdin.write("".join(f"pgid {g}\n" for g in new).encode())
                self.guard.stdin.flush()
            except (OSError, ValueError):
                pass
        return rows

    def members(self) -> list[dict]:
        if not self.pgid:
            return []
        rows = self.refresh_owned()
        return [r for r in rows if r["pgid"] in self.owned_pgids and not r["stat"].startswith("Z")]

    # -- start
    def _launch(self) -> None:
        os.makedirs(os.path.dirname(os.path.abspath(self.log_prefix)), exist_ok=True)
        env = dict(os.environ)
        env[CELL_ENV] = self.cell_id
        self.t_launch = self.facts.mono()
        self.proc = subprocess.Popen(self.cmd, stdout=open(self.log_prefix + ".stdout", "ab"), stderr=open(self.log_prefix + ".stderr", "ab"), env=env, start_new_session=True)
        self.pgid = self.proc.pid
        assert self.pgid != self.own_pgid, "the owned group must not be our own"
        self.owned_pgids = {self.pgid}
        if self.use_guard:
            # the lifeline: the server's group is outside the plan's process group, so the controller's killpg of the plan no longer reaches it. A guard in its own session holds a pipe
            # from this process; when this process dies without releasing the group (SIGKILL, a crash), the pipe closes and the guard ends the OWNED group (and only it).
            self.guard = subprocess.Popen([sys.executable, str(pathlib.Path(__file__).resolve()), "guard", "--pgid", str(self.pgid), "--label", self.log_prefix], stdin=subprocess.PIPE,
                                          stdout=subprocess.DEVNULL, stderr=open(self.log_prefix + ".guard.log", "ab"), start_new_session=True)

    def identity_issues(self) -> list[str]:
        """Is the listener on the port THIS cell's server? Group membership of the listener, our nonce in its environment, an engine child below it."""
        why: list[str] = []
        rows = self.refresh_owned()
        mem = {r["pid"]: r for r in rows if r["pgid"] in self.owned_pgids and not r["stat"].startswith("Z")}
        listeners = self.facts.listener_pids(self.port)
        if listeners is None:
            return [f"the listener of port {self.port} cannot be determined on this host: readiness is not attributed to this cell's server"]
        if not listeners:
            return [f"nothing listens on port {self.port}"]
        foreign = [p for p in listeners if p not in mem]
        if foreign:
            why.append(f"port {self.port} is held by pid(s) {foreign}, not by this cell's owned process group(s) {sorted(self.owned_pgids)}: a stale or foreign server answered /health")
            return why
        sup = listeners[0]
        env = self.facts.environ_of(sup)
        if env is None:
            why.append(f"the environment of listener pid {sup} cannot be read: the cell identity is not verified")
        elif not re.search(rf"(^|\s){CELL_ENV}={re.escape(self.cell_id)}(\s|$)", env):
            why.append(f"listener pid {sup} does not carry {CELL_ENV}={self.cell_id}: it belongs to another cell")
        args = mem[sup]["args"]
        # engine identity: the listener is the engine process this cell launched or a descendant of it (the engine may exec or hand serving to its --python interpreter, so its
        # command line is not compared); the experiment identity is the nonce above
        parent = {r["pid"]: r["ppid"] for r in rows}
        chain, p = [], sup
        while p and p not in chain and len(chain) < 64:
            chain.append(p)
            p = parent.get(p)
        if self.proc is not None and self.proc.pid not in chain:
            why.append(f"listener pid {sup} is not the engine process {self.proc.pid} this cell launched nor a descendant of it (ancestry {chain[:6]})")
        self.server_pid = sup
        kids = [m for m in mem.values() if m["ppid"] == sup]
        self.provenance.update(supervisor_pid=sup, supervisor_args=args[:300], engine_children=[m["pid"] for m in kids], member_pids=sorted(mem), listener_pids=listeners,
                               engine=self.engine, owned_pgids=sorted(self.owned_pgids))
        return why

    def start(self) -> bool:
        try:
            return self._start()
        except Exception as e:                                  # noqa: BLE001 - a broken check must never leave a launched server behind
            self.refused = [f"start failed: {type(e).__name__}: {e}"]
            self.provenance["refused"] = self.refused
            if self.proc is not None:
                self.stop()
            raise

    def _start(self) -> bool:
        from client import Client
        self.refused, notes = wait_previous_cell(self.registry, self.port, self.facts, self.previous_wait)
        self.provenance = {"cell": self.cell, "cell_id": self.cell_id, "port": self.port, "argv": self.cmd[:12], "launched": False, "refused": self.refused, "previous_cell_notes": notes}
        if self.refused:
            self._write_provenance()
            print(json.dumps({"server": "refused: the previous cell is not gone", "reasons": self.refused}))
            return False
        self._launch()
        self._write_registry(state="running", gpu_query="ok" if self.facts.gpu_compute_pids() is not None else "unavailable")
        ok = Client(self.base_url).wait_healthy(self.ready_timeout, lambda: self.proc.poll() is None)
        t_ready = self.facts.mono() - self.t_launch
        self.provenance.update(launched=True, pgid=self.pgid, wrapper_pid=self.proc.pid, ready=bool(ok), ready_t=round(t_ready, 3) if ok else None)
        if ok:
            self.refused = self.identity_issues()
            self.provenance.update(identity_verified=not self.refused, identity_issues=self.refused)
            ok = not self.refused
        self._write_registry(state="running", member_pids=self.provenance.get("member_pids", []), gpu_query="ok" if self.facts.gpu_compute_pids() is not None else "unavailable")
        self._write_provenance()
        if self.refused:
            print(json.dumps({"server": "refused: readiness does not belong to this cell's server", "reasons": self.refused}))
        return bool(ok)

    # -- stop
    def _wait(self, cond, timeout: float) -> bool:
        end = self.facts.mono() + timeout
        while True:
            if self.proc is not None:
                self.proc.poll()                                     # reap: a zombie child is not a live member
            if cond():
                return True
            if self.facts.mono() >= end:
                return False
            self.facts.sleep(self.poll_s)

    def _signal_group(self, sig: int) -> None:
        self.refresh_owned()
        for g in sorted(self.owned_pgids):
            if g in (0, 1, self.own_pgid):
                continue
            try:
                os.killpg(g, sig)
            except (ProcessLookupError, PermissionError):
                pass

    def _signal_supervisor(self, sig: int) -> bool:
        """Signal the supervisor if it is still a member of the owned group (never a pid that left the group)."""
        pid = self.server_pid
        if pid and any(m["pid"] == pid for m in self.members()):
            try:
                os.kill(pid, sig)
                return True
            except (ProcessLookupError, PermissionError):
                return False
        return False

    def stop(self) -> dict:
        if self.proc is None or self.pgid is None:
            return {}
        t0 = self.facts.mono()
        sup = self.server_pid
        was_alive = bool(self.members())
        events: list[dict] = []

        seen = {m["pid"] for m in self.members()}

        def mark(what, **kw):
            events.append({"t": round(self.facts.mono() - t0, 3), "what": what, **kw})
        sup_alive = lambda: bool(sup) and any(m["pid"] == sup for m in self.members())    # noqa: E731
        group_gone = lambda: not self.members()                                          # noqa: E731
        escalation = "none"
        sup_done = (lambda: not sup_alive()) if sup else group_gone
        if was_alive:
            if not self._signal_supervisor(signal.SIGINT):
                self._signal_group(signal.SIGINT)
            mark("sigint", target=sup or "group")
            if not self._wait(sup_done, self.grace):
                escalation = "sigterm"
                self._signal_group(signal.SIGTERM)
                mark("sigterm_group")
                self._wait(sup_done, self.term_grace)
            mark("supervisor_exited" if sup_done() else "supervisor_alive")
            # the rest of the group (the profiler launcher finalizing its trace, the engine child) gets the export grace; then the scoped escalation
            if not self._wait(group_gone, self.export_grace):
                if escalation == "none":
                    escalation = "sigterm"
                self._signal_group(signal.SIGTERM)
                mark("sigterm_group")
                if not self._wait(group_gone, self.term_grace):
                    escalation = "sigkill"
                    self._signal_group(signal.SIGKILL)
                    mark("sigkill_group")
                    self._wait(group_gone, self.kill_grace)
        rc = self.proc.poll()
        if rc is None:
            try:
                rc = self.proc.wait(timeout=1)
            except subprocess.TimeoutExpired:
                rc = None
        left = self.members()
        port_ok = self.facts.port_free(self.port)
        pids = self.facts.gpu_compute_pids()
        mine = set(self.provenance.get("member_pids", [])) | seen | {self.pgid} | ({sup} if sup else set())
        gpu_ok = None if pids is None else not (mine & set(pids))
        facts = {"supervisor_exited": not sup_alive() if sup else True, "group_empty": not left, "leftover_pids": [m["pid"] for m in left], "port_free": port_ok, "gpu_released": gpu_ok}
        clean = facts["supervisor_exited"] and facts["group_empty"] and port_ok and gpu_ok is not False and escalation != "sigkill"
        self.stop_record = {"returncode": rc, "killed_after_grace": escalation == "sigkill", "exit_latency_s": round(self.facts.mono() - t0, 2), "escalation": escalation, "owned_group": self.pgid,
                            "owned_groups": sorted(self.owned_pgids),
                            "was_alive": was_alive, "events": events, "cleanup": facts, "clean": bool(clean), "explicit_stop": True}
        self._write_registry(state="stopped" if (facts["group_empty"] and port_ok and gpu_ok is not False) else "unclean", member_pids=sorted(mine), stop=self.stop_record,
                             gpu_query="ok" if pids is not None else "unavailable")
        self._release_guard(facts["group_empty"])
        return self.stop_record

    def _release_guard(self, released: bool) -> None:
        g, self.guard = self.guard, None
        if g is None:
            return
        try:
            g.stdin.write(b"released\n" if released else b"")
            g.stdin.close()
        except (OSError, ValueError):
            pass
        try:
            g.wait(timeout=30)
        except subprocess.TimeoutExpired:
            g.kill()


def guard_main(pgids: list[int], label: str) -> int:
    """The lifeline (see OwnedServer._launch): read stdin; `pgid N` lines add owned groups, `released` means the owner stopped them itself. EOF without `released`: SIGTERM the owned
    groups, 10 s, SIGKILL them. Only the groups the owner named are ever signalled."""
    signal.signal(signal.SIGINT, signal.SIG_IGN)               # a terminal ^C or the plan's SIGINT is for the owner, which then releases the guard
    groups = set(pgids)
    for line in sys.stdin.buffer:
        t = line.decode(errors="replace").split()
        if t[:1] == ["released"]:
            return 0
        if len(t) == 2 and t[0] == "pgid" and t[1].isdigit() and int(t[1]) > 1:
            groups.add(int(t[1]))
    groups.discard(os.getpgid(0))

    def live():
        return [r for r in ps_rows() if r["pgid"] in groups and not r["stat"].startswith("Z")]
    print(f"proc_scope guard {label}: owner gone without releasing groups {sorted(groups)}; {len(live())} live member(s)", file=sys.stderr, flush=True)
    for sig, wait in ((signal.SIGTERM, TERM_GRACE_S), (signal.SIGKILL, KILL_GRACE_S)):
        if not live():
            return 0
        for g in sorted(groups):
            try:
                os.killpg(g, sig)
            except (ProcessLookupError, PermissionError):
                pass
        end = time.monotonic() + wait
        while time.monotonic() < end and live():
            time.sleep(0.1)
    return 0 if not live() else 1


def main(argv=None) -> int:
    """proc_scope.py check-next --log-prefix PREFIX --port N: print the reasons the next cell must not start (exit 1), or `clear` (exit 0).
    proc_scope.py guard --pgid N --label TEXT: the lifeline process (internal)."""
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check-next")
    c.add_argument("--log-prefix", required=True)
    c.add_argument("--port", type=int, required=True)
    g = sub.add_parser("guard")
    g.add_argument("--pgid", type=int, action="append", required=True)
    g.add_argument("--label", default="")
    a = ap.parse_args(argv)
    if a.cmd == "guard":
        return guard_main(a.pgid, a.label)
    issues = previous_cell_issues(registry_path(a.log_prefix, a.port), a.port, Facts())
    print(json.dumps({"clear": not issues, "reasons": issues}, indent=1))
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
