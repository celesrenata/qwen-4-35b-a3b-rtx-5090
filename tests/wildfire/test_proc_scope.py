"""Owned process scope for experimental servers (tools/wildfire/proc_scope.py, FOXFIRE FLIGHTCHECK directive section 6). The stub engine is a supervisor that restarts a terminated
engine child and keeps the port, as the server did in WILDFIRE II B1. Positive: the owned stop ends supervisor, children and descendants; the next cell starts on a free port and its
identity is verified. Negative: a stale server on the port, a listener of another group, a wrong cell identity, a wrong engine, a surviving descendant, a GPU still held, a SIGINT-ignoring
server (bounded escalation), an unrelated process with the same name (never touched), an owner killed with SIGKILL (the lifeline ends the group)."""
import json
import os
import pathlib
import signal
import subprocess
import sys
import time

import pytest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "tools" / "wildfire"))
from flightcheck.conftest import sandbox  # noqa: E402,F401
import flightcheck.plan_runner as pr  # noqa: E402
import proc_scope as ps  # noqa: E402

SPEC = ["--spec", "8", "--drafter", "dflash2"]


def cmd(sb, key="UPGL", extra=()):
    return [sb.env[f"FOXFIRE_ENGINE_BIN_{key}"], "serve", sb.env["FOXFIRE_PACK"], "--port", str(sb.port), *SPEC, *extra]


def owned(sb, cell, key="UPGL", **kw):
    d = sb.run_root / cell
    d.mkdir(parents=True, exist_ok=True)
    kw.setdefault("ready_timeout", 30)
    kw.setdefault("grace", 10)
    kw.setdefault("previous_wait", 2)
    return ps.OwnedServer(cmd(sb, key), f"http://127.0.0.1:{sb.port}", str(d / "server"), **kw)


@pytest.fixture(autouse=True)
def smi(sandbox, monkeypatch):
    monkeypatch.setenv("FL_NVIDIA_SMI", sandbox.env["FL_NVIDIA_SMI"])
    monkeypatch.setenv("PATH", sandbox.path)
    monkeypatch.setenv("HOME", str(sandbox.tmp / "home"))


def test_owned_start_verifies_the_listener_identity_and_stop_ends_the_whole_group(sandbox):
    srv = owned(sandbox, "cell-1")
    assert srv.start(), srv.refused
    prov = srv.provenance
    ident = pr.http_json(sandbox.port, "GET", "/stub/identity")[1]
    assert prov["identity_verified"] and prov["supervisor_pid"] == ident["pid"] and ident["child_pid"] in prov["engine_children"]
    assert ident["cell_id"] == srv.cell_id and srv.cell_id.startswith("cell-1:")
    assert sandbox.gpu_pids() == [ident["child_pid"]]
    rec = srv.stop()
    assert rec["clean"] and rec["escalation"] == "none" and rec["returncode"] == 0
    assert rec["cleanup"] == {"supervisor_exited": True, "group_empty": True, "leftover_pids": [], "port_free": True, "gpu_released": True}
    assert sandbox.processes() == [] and sandbox.gpu_pids() == []
    assert "[server] stopped" in (sandbox.run_root / "cell-1" / "server.stdout").read_text()
    reg = json.loads(srv.registry.read_text())
    assert reg["state"] == "stopped" and reg["cell_id"] == srv.cell_id


def test_consecutive_cells_each_reach_their_own_server(sandbox):
    a = owned(sandbox, "cell-a")
    assert a.start()
    pr.chat(sandbox.port, "a [stub:think=10] [stub:visible=10]")
    a.stop()
    b = owned(sandbox, "cell-b")
    assert b.start(), b.refused
    pr.chat(sandbox.port, "b [stub:think=10] [stub:visible=10]")
    b.stop()
    for c in ("cell-a", "cell-b"):
        out = (sandbox.run_root / c / "server.stdout").read_text()
        assert out.count(" done ") == 1 and "restarting it" not in out


def test_the_wildfire_ii_failure_signalling_the_child_alone_is_caught_before_the_next_cell(sandbox):
    """The old stop (SIGINT to the process found by name, which was the engine child): the supervisor restarts the child and keeps the port. The next cell refuses to start, and nothing
    is sent to the stale server."""
    a = owned(sandbox, "cell-a")
    assert a.start()
    child = a.provenance["engine_children"][0]
    os.kill(child, signal.SIGINT)
    end = time.monotonic() + 30
    while time.monotonic() < end and pr.http_json(sandbox.port, "GET", "/stub/identity")[1]["child_starts"] < 2:
        time.sleep(0.05)
    b = owned(sandbox, "cell-b")
    assert b.start() is False and b.proc is None, "the next cell's server is never launched"
    assert any("still has" in x and "live member" in x for x in b.refused) and any(f"port {sandbox.port} is not free" in x for x in b.refused)
    assert json.loads((sandbox.run_root / "cell-b" / "server.provenance.json").read_text())["launched"] is False
    a.stop()
    c = owned(sandbox, "cell-c")
    assert c.start(), c.refused
    c.stop()


def test_a_stale_server_that_is_not_ours_is_refused_and_never_signalled(sandbox):
    stale = pr.start_server(sandbox, key="UPGL", flags=SPEC, cell_id="old-plan:old-cell:0000", name="stale")
    srv = owned(sandbox, "cell-1")
    assert srv.start() is False and any(f"port {sandbox.port} is not free" in x for x in srv.refused)
    assert stale.poll() is None, "a process this cell did not start is never signalled"
    stale.send_signal(signal.SIGINT)
    assert stale.wait(15) == 0


def test_readiness_from_a_listener_outside_the_owned_group_is_refused(sandbox):
    srv = owned(sandbox, "cell-1")
    other = pr.start_server(sandbox, key="UPGL", flags=SPEC, cell_id="foreign:0", name="foreign", new_session=True)
    facts = ps.Facts(port_free=lambda port: True, gpu_compute_pids=lambda: [])                # the pre-launch checks are bypassed: the race between the check and the bind
    srv.facts = facts
    srv.cmd = [sys.executable, "-c", "import time; time.sleep(60)"]                         # our launched process never binds
    srv.engine = srv.cmd[0]
    srv.ready_timeout = 5
    assert srv.start() is False
    assert any("not by this cell's owned process group" in x for x in srv.refused), srv.refused
    srv.stop()
    assert other.poll() is None
    other.send_signal(signal.SIGINT)
    other.wait(15)


def test_a_listener_without_this_cells_identity_is_refused():
    rows = [{"pid": 10, "ppid": 1, "pgid": 10, "stat": "S", "args": "/x/basalt serve"}, {"pid": 11, "ppid": 10, "pgid": 10, "stat": "S", "args": "/x/basalt --stub-child"}]
    srv = ps.OwnedServer(["/x/basalt", "serve"], "http://127.0.0.1:1", "/tmp/never/cell/server", facts=ps.Facts(ps_rows=lambda: rows, listener_pids=lambda p: [10],
                                                                                                          environ_of=lambda pid: "FOXFIRE_CELL_ID=other:abc HOME=/h"))
    srv.pgid, srv.owned_pgids, srv.proc = 10, {10}, type("P", (), {"pid": 10})()
    why = srv.identity_issues()
    assert any("does not carry FOXFIRE_CELL_ID" in x for x in why)
    srv.facts.environ_of = lambda pid: f"FOXFIRE_CELL_ID={srv.cell_id} HOME=/h"
    assert srv.identity_issues() == []
    srv.proc = type("P", (), {"pid": 99})()                                       # the listener does not descend from the process this cell launched
    assert any("is not the engine process 99 this cell launched" in x for x in srv.identity_issues())
    srv.proc = type("P", (), {"pid": 10})()
    srv.facts.environ_of = lambda pid: None
    assert any("cannot be read" in x for x in srv.identity_issues())


def test_a_server_that_ignores_sigint_is_escalated_within_the_bound(sandbox):
    sandbox.write_engine_config(ignore_sigint=True)
    srv = owned(sandbox, "cell-1", grace=1.0, term_grace=2.0, export_grace=1.0)
    assert srv.start()
    t = time.monotonic()
    rec = srv.stop()
    assert rec["escalation"] in ("sigterm", "sigkill") and time.monotonic() - t < 1.0 + 2.0 + 1.0 + 2.0 + 10.0 + 2
    assert rec["cleanup"]["group_empty"] and rec["cleanup"]["port_free"] and sandbox.processes() == []
    assert any(e["what"] == "sigterm_group" for e in rec["events"])


def test_a_descendant_that_survives_the_stop_is_killed_and_a_lingering_one_blocks_the_next_cell(sandbox):
    sandbox.write_engine_config(ignore_sigint=False)
    sandbox.write_engine_config(stubborn_helper=True)                                     # the supervisor starts a helper that ignores SIGINT and SIGTERM
    srv = owned(sandbox, "cell-1", export_grace=0.5, term_grace=1.0)
    assert srv.start()
    sandbox.write_engine_config(stubborn_helper=False)
    rec = srv.stop()
    assert rec["escalation"] == "sigkill" and rec["cleanup"]["group_empty"] and not rec["clean"], "a group that needed SIGKILL is never a clean stop"
    assert not [r for r in pr.listing() if "stub-stubborn-helper" in r[3]]
    # the registry blocks the next cell while any member of the recorded group is alive
    reg = srv.registry
    d = json.loads(reg.read_text())
    lingering = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)", str(sandbox.tmp)], start_new_session=True)
    d["pgids"] = [lingering.pid]
    reg.write_text(json.dumps(d))
    nxt = owned(sandbox, "cell-2")
    assert nxt.start() is False and any(f"[{lingering.pid}]" in x for x in nxt.refused)
    lingering.kill()
    lingering.wait()


def test_a_gpu_still_held_blocks_the_next_cell(sandbox):
    st = json.loads(sandbox.state.read_text())
    holder = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)", str(sandbox.tmp)])
    st["procs"][str(holder.pid)] = 20000
    sandbox.state.write_text(json.dumps(st))
    srv = owned(sandbox, "cell-1")
    assert srv.start() is False and any(f"GPU compute app(s) [{holder.pid}] still present" in x for x in srv.refused)
    holder.kill()
    holder.wait()
    srv2 = owned(sandbox, "cell-1b")
    assert srv2.start(), srv2.refused
    srv2.stop()


def test_an_unrelated_process_with_the_engine_name_is_never_touched(sandbox):
    """No name-based kill: a process whose command line names the same engine binary but that this cell did not start survives the stop."""
    eng = sandbox.env["FOXFIRE_ENGINE_BIN_UPGL"]
    decoy = subprocess.Popen([sys.executable, "-c", "import time, sys; time.sleep(60)", eng, "serve", "decoy"], start_new_session=True)
    srv = owned(sandbox, "cell-1")
    assert srv.start()
    srv.stop()
    assert decoy.poll() is None, "the decoy with the engine's name is alive"
    decoy.kill()
    decoy.wait()


def test_the_lifeline_ends_the_owned_group_when_the_owner_is_killed(sandbox):
    """The owner (the benchmark client) is SIGKILLed while the server runs: the guard ends the server's group (outside the plan's process group, so the controller could not)."""
    d = sandbox.run_root / "cell-1"
    d.mkdir(parents=True)
    code = (f"import sys; sys.path.insert(0, {str(HERE.parents[1] / 'tools' / 'wildfire')!r}); import proc_scope as ps, time\n"
            f"s = ps.OwnedServer({cmd(sandbox)!r}, 'http://127.0.0.1:{sandbox.port}', {str(d / 'server')!r}, ready_timeout=30, previous_wait=1)\n"
            "print('started' if s.start() else 'refused', flush=True); time.sleep(120)\n")
    owner = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, text=True, env=dict(os.environ))
    assert owner.stdout.readline().strip() == "started"
    sup = pr.http_json(sandbox.port, "GET", "/stub/identity")[1]
    owner.kill()
    owner.wait()
    end = time.monotonic() + 20
    while time.monotonic() < end and [r for r in pr.listing() if r[0] in (sup["pid"], sup["child_pid"])]:
        time.sleep(0.1)
    assert not [r for r in pr.listing() if r[0] in (sup["pid"], sup["child_pid"])], "the lifeline ended the orphaned server"
    assert "owner gone without releasing" in (d / "server.guard.log").read_text()
    assert ps.port_free(sandbox.port)


def test_check_next_cli(sandbox, capsys):
    d = sandbox.run_root / "cell-1"
    d.mkdir(parents=True)
    assert ps.main(["check-next", "--log-prefix", str(d / "server"), "--port", str(sandbox.port)]) == 0
    p = pr.start_server(sandbox, key="UPGL", flags=SPEC, name="busy")
    assert ps.main(["check-next", "--log-prefix", str(d / "server"), "--port", str(sandbox.port)]) == 1
    assert "is not free" in capsys.readouterr().out
    p.send_signal(signal.SIGINT)
    p.wait(15)


def test_the_module_never_kills_by_name():
    src = (HERE.parents[1] / "tools" / "wildfire" / "proc_scope.py").read_text()
    for bad in ("pkill", "killall", "pgrep"):
        assert f'"{bad}"' not in src and f"'{bad}'" not in src
