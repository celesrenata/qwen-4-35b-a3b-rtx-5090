"""Profiler lifecycle: capture end must not end the server. CPU-side integration fixture with a dummy long-running process and a model of nsys's lifecycle (fake_nsys.py)."""
import json
import pathlib
import socket
import sys
import threading
import time
import urllib.request
import pytest
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import profiler_lifecycle as pl  # noqa: E402
import profiling_plan as pp  # noqa: E402
FIX = ROOT / "tests" / "wildfire" / "fixtures" / "profiler"
FAKE = [sys.executable, str(FIX / "fake_nsys.py")]
DUMMY = [sys.executable, str(FIX / "dummy_server.py")]
def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]
def run_cell(tmp_path, wrapper, level=2, n_burst_ms=2600):
    """Launch the dummy server under the model profiler, send one warm request then a burst of `level` long decodes, stop explicitly, evaluate."""
    port = free_port()
    argv, outs = wrapper
    delay, duration = (float(next(a for a in argv if a.startswith(f"--{k}=")).split("=")[1]) for k in ("delay", "duration"))
    outs = [str(tmp_path / pathlib.Path(o).name) for o in outs]
    argv = [a.replace("/c/c", str(tmp_path / "c")) if "/c/c" in a else a for a in argv]
    i = argv.index("-o")
    argv[i + 1] = str(tmp_path / "c")
    cmd = FAKE + argv[1:] + DUMMY + [str(port)]
    proc = pl.ProfiledServerProc(cmd, f"http://127.0.0.1:{port}", str(tmp_path / "server"), DUMMY[0], delay_s=delay, duration_s=duration, ready_timeout=20, grace=10, export_grace=20,
                                 outputs=outs, poll_s=0.1)
    assert proc.start()
    reqs = []
    lock = threading.Lock()
    def send(key, ms):
        t_submit = proc.now()
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/gen?ms={ms}", timeout=30).read()
            ok, fin = True, "length"
        except Exception:        # noqa: BLE001  a dead server is the failure being tested
            ok, fin = False, "error"
        with lock:
            reqs.append({"key": key, "t_submit": t_submit, "t_end": proc.now(), "ok": ok, "finish_reason": fin})
    send("warm", 300)
    th = [threading.Thread(target=send, args=(f"b{i}", n_burst_ms)) for i in range(level)]
    [t.start() for t in th]
    [t.join() for t in th]
    time.sleep(0.4)                                     # harness teardown latency between the last reply and the explicit stop
    srv_stop = proc.stop()
    lc = proc.lifecycle
    return lc, reqs, srv_stop
def test_safe_wrapper_carries_kill_none_and_keeps_the_bounds():
    argv, out = pl.nsys_wrapper("c1", "/runs", 32, 10)
    assert "--kill=none" in argv and "--duration=10" in argv and "--delay=32" in argv and out == ["/runs/c1/c1.nsys-rep", "/runs/c1/c1.sqlite"]
    assert argv.index("--kill=none") < argv.index("-o") and argv[-1] == "--"
    assert pl.killing_wrapper_defect(argv) is None
    for bad in ((0, 10), (32, 0), (32, 61)):
        with pytest.raises(ValueError):
            pl.nsys_wrapper("c1", "/runs", *bad)
def test_the_original_wrapper_and_every_frozen_trace_cell_ends_the_server_with_the_capture():
    old, _ = pp.nsys_wrapper("c1", "/runs", 32, 10)
    assert "--kill=none" not in old and "sigterm" in pl.killing_wrapper_defect(old)
    n = 0
    for f in (ROOT / "results" / "wildfire" / "gridlock-h" / "cells.json", ROOT / "results" / "wildfire" / "gridlock" / "gridlock-cells.json"):
        if not f.is_file():
            continue
        for c in json.loads(f.read_text())["cells"]:
            argv = c.get("argv") or []
            if c.get("kind") == "gridlock-trace" and "--" in argv:
                j = next((k for k, a in enumerate(argv) if "NSYS" in a), None)
                if j is not None:
                    n += 1
                    assert pl.killing_wrapper_defect(argv[j:]), c["id"]
    assert n >= 1
def test_model_reproduces_the_measured_defect_default_kill_terminates_the_server(tmp_path):
    lc, reqs, stop = run_cell(tmp_path, pp.nsys_wrapper("c", "/c", 1, 1))
    assert not stop["server_alive_at_stop"]
    res = pl.evaluate(lc, reqs, expected=3, level=2, unprofiled=100, profiled=100)
    assert res["label"] == "diagnostic_only" and not res["throughput_qualified"]
    assert "capture_stop" in res["reasons"] and "profiler-terminated" in res["reasons"]["capture_stop"]
    assert "requests_complete" in res["reasons"] or "clean_shutdown" in res["reasons"]
def test_full_lifecycle_survives_capture_stop_and_exports(tmp_path):
    lc, reqs, stop = run_cell(tmp_path, pl.nsys_wrapper("c", "/c", 1, 1))
    assert stop["server_alive_at_stop"] and stop["returncode"] == 0 and not stop["killed_after_grace"] and stop["explicit_stop"]
    assert "[server] stopped" in (tmp_path / "server.stdout").read_text()
    res = pl.evaluate(lc, reqs, expected=3, level=2, unprofiled=100, profiled=95)
    assert res["states_reached"] == pl.STATES and res["label"] == "qualified_eligible" and res["reasons"] == {}
    assert res["throughput_qualified"] and res["capture_coverage"] >= 0.8
    assert lc["stop_signal_t"] > lc["delay_s"] + lc["duration_s"] and all(lc["outputs"].values())
    # the same cell without a matched control or over the overhead limit is eligible for evidence but never a qualified rate
    assert not pl.evaluate(lc, reqs, expected=3, level=2)["throughput_qualified"]
    assert not pl.evaluate(lc, reqs, expected=3, level=2, unprofiled=300, profiled=100)["throughput_qualified"]
def test_truncated_cohort_is_diagnostic_only(tmp_path):
    lc, reqs, _ = run_cell(tmp_path, pl.nsys_wrapper("c", "/c", 1, 1))
    res = pl.evaluate(lc, reqs, expected=5, level=2, unprofiled=100, profiled=100)
    assert res["label"] == "diagnostic_only" and "truncated cohort" in res["reasons"]["requests_complete"] and not res["throughput_qualified"]
    assert res["highest_state"] == "capture_stop"
    bad = [dict(r, ok=False) if r["key"] == "b1" else r for r in reqs]
    assert "requests_complete" in pl.evaluate(lc, bad, expected=3, level=2)["reasons"]
def test_capture_that_misses_decode_or_starts_cold_is_diagnostic_only(tmp_path):
    lc, reqs, _ = run_cell(tmp_path, pl.nsys_wrapper("c", "/c", 1, 1))
    late = dict(lc, delay_s=30.0)
    assert "capture starts after the last" in pl.evaluate(late, reqs, expected=3, level=2)["reasons"]["capture_start"]
    cold = dict(lc, delay_s=0.01)
    assert "cold initialization" in pl.evaluate(cold, reqs, expected=3, level=2)["reasons"]["startup_warmup"]
    # nominal sessions that do not overlap are not active decode
    seq = [dict(reqs[0])] + [dict(r, t_submit=lc["delay_s"] + 0.1 + 3 * i, t_end=lc["delay_s"] + 0.1 + 3 * i + 2.5) for i, r in enumerate(reqs[1:])]
    assert "active_decode" in pl.evaluate(lc, seq, expected=3, level=2)["reasons"]
def test_unclean_shutdown_and_missing_export_are_diagnostic_only(tmp_path):
    lc, reqs, _ = run_cell(tmp_path, pl.nsys_wrapper("c", "/c", 1, 1))
    assert "clean_shutdown" in pl.evaluate(dict(lc, killed_after_grace=True, wrapper_returncode=-9), reqs, expected=3, level=2)["reasons"]
    assert "clean_shutdown" in pl.evaluate(dict(lc, stop_signal_t=0.5), reqs, expected=3, level=2)["reasons"]          # stop issued while requests still ran
    r = pl.evaluate(dict(lc, outputs={k: None for k in lc["outputs"]}), reqs, expected=3, level=2)
    assert r["label"] == "diagnostic_only" and "export" in r["reasons"] and r["highest_state"] == "clean_shutdown"
def test_coverage_counts_simultaneous_decodes_not_nominal_sessions():
    assert pl.coverage((0, 10), [(0, 10), (0, 10)], 2) == 1.0
    assert pl.coverage((0, 10), [(0, 10), (5, 10)], 2) == pytest.approx(0.5)
    assert pl.coverage((0, 10), [(0, 4), (5, 10)], 2) == 0.0
    assert pl.coverage((2, 2), [(0, 10)], 1) == 0.0
def test_cli_wrapper_and_check(tmp_path, capsys):
    assert pl.main(["wrapper", "--cell", "x", "--delay", "0"]) == 2
    assert pl.main(["wrapper", "--cell", "x", "--delay", "32", "--duration", "10"]) == 0
    assert "--kill=none" in json.loads(capsys.readouterr().out)
    lc, reqs, _ = run_cell(tmp_path, pl.nsys_wrapper("c", "/c", 1, 1))
    (tmp_path / "lc.json").write_text(json.dumps(lc))
    (tmp_path / "rq.json").write_text(json.dumps(reqs))
    assert pl.main(["check", "--lifecycle", str(tmp_path / "lc.json"), "--requests", str(tmp_path / "rq.json"), "--level", "2", "--expected", "3"]) == 0
    assert json.loads(capsys.readouterr().out)["label"] == "qualified_eligible"
def test_agent_load_runs_the_profiled_server_lifecycle_end_to_end(tmp_path, monkeypatch):
    """agent_load.main with --profiled-server-argv0: the dummy server under the model profiler is stopped explicitly, lifecycle.json is written and report.json carries the verdict."""
    import agent_load as al
    port = free_port()
    argv, outs = pl.nsys_wrapper("c", "/c", 1, 1)
    outs = [str(tmp_path / pathlib.Path(o).name) for o in outs]
    argv[argv.index("-o") + 1] = str(tmp_path / "c")
    def fake_bursts(base_url, pattern, levels, repeats, seed, workloads=None, **kw):
        recs, lock = [], threading.Lock()
        def one(i, level, ms):
            t = time.monotonic()
            urllib.request.urlopen(f"{base_url}/gen?ms={ms}", timeout=30).read()
            with lock:
                recs.append({"agent": i, "level": level, "burst": 0, "item": f"decode-{i}", "key": f"L{level}:0:{i}", "t_submit": t, "t_end": time.monotonic(), "stamps": [t + 0.1], "completion_tokens": 10,
                             "prompt_tokens": 5, "finish_reason": "length", "ok": True, "error": None, "text": ""})
        one(0, 1, 300)                                       # the warm request
        th = [threading.Thread(target=one, args=(i, 2, 2600)) for i in range(2)]
        [t.start() for t in th]
        [t.join() for t in th]
        return sorted(recs, key=lambda r: r["t_submit"])
    monkeypatch.setattr(al, "run_bursts", fake_bursts)
    cmd = FAKE + argv[1:] + DUMMY + [str(port)]
    rc = al.main(["--base-url", f"http://127.0.0.1:{port}", "--out", str(tmp_path / "cell"), "--burst", "decode", "--levels", "1,2", "--repeats", "1", "--profiled-server-argv0", DUMMY[0],
                  "--capture-delay", "1", "--capture-duration", "1", "--trace-outputs", ",".join(outs), "--"] + cmd)
    rep = json.loads((tmp_path / "cell" / "report.json").read_text())
    lc = json.loads((tmp_path / "cell" / "lifecycle.json").read_text())
    assert rep["server_stop"]["explicit_stop"] and rep["server_stop"]["returncode"] == 0 and lc["client_t0"] > 0
    pr = rep["profiler_lifecycle"]
    assert pr["label"] == "qualified_eligible" and pr["states_reached"] == pl.STATES and not pr["throughput_qualified"]   # no matched control in this fixture
    assert rc == 1                                                                                                  # the dummy prints no server done lines: agent_load's own done gate fails


# ------------------------------------------------------------------------------------------------------------------ FOXFIRE FLIGHTCHECK: the stub supervisor+child under the nsys shim
sys.path.insert(0, str(ROOT / "tests" / "wildfire"))
from flightcheck.conftest import sandbox  # noqa: E402,F401
import flightcheck.plan_runner as fpr  # noqa: E402


def stub_cell(sb, monkeypatch, kill="none", cfg=None, cell="trace-1", grace=10.0):
    """The stub engine (supervisor + engine child, restart-on-death) under the nsys shim, one request, explicit stop. -> (proc, server_stop, lifecycle)."""
    monkeypatch.setenv("FL_NVIDIA_SMI", sb.env["FL_NVIDIA_SMI"])
    monkeypatch.setenv("PATH", sb.path)
    monkeypatch.setenv("HOME", str(sb.tmp / "home"))
    if cfg:
        sb.write_engine_config(**cfg)
    d = sb.run_root / cell
    d.mkdir(parents=True)
    eng = sb.env["FOXFIRE_ENGINE_BIN_UPGL"]
    out = str(d / cell)
    cmd = [sb.env["FOXFIRE_NSYS_BIN"], "profile", "--delay=1", "--duration=1", *([f"--kill={kill}"] if kill else []), "--force-overwrite=true", "--export=sqlite", "-o", out, "--",
           eng, "serve", sb.env["FOXFIRE_PACK"], "--port", str(sb.port), "--spec", "0"]
    proc = pl.ProfiledServerProc(cmd, f"http://127.0.0.1:{sb.port}", str(d / "server"), eng, delay_s=1, duration_s=1, ready_timeout=30, grace=grace, export_grace=10,
                                 outputs=[out + ".nsys-rep", out + ".sqlite"], poll_s=0.1, term_grace=2.0, kill_grace=5.0, previous_wait=2)
    assert proc.start(), proc.refused
    fpr.chat(sb.port, "warm [stub:think=10] [stub:visible=10]")
    time.sleep(2.6)                                                         # past the capture end
    try:
        fpr.chat(sb.port, "after [stub:think=10] [stub:visible=10]")
    except Exception:                                                       # noqa: BLE001 - a profiler-terminated server is the case under test
        pass
    stop = proc.stop()
    return proc, stop, proc.lifecycle


def test_capture_termination_normal_shutdown_and_cleanup_are_three_facts_all_good(sandbox, monkeypatch):
    proc, stop, lc = stub_cell(sandbox, monkeypatch)
    assert lc["server_found_by"].startswith("listener") and lc["identity"]["identity_verified"]
    assert lc["capture_termination"]["server_outlived_capture"] is True
    assert lc["normal_shutdown"]["supervisor_exited_on_sigint"] is True and lc["normal_shutdown"]["escalation"] == "none" and lc["normal_shutdown"]["wrapper_returncode"] == 0
    assert lc["cleanup"] == {"supervisor_exited": True, "group_empty": True, "leftover_pids": [], "port_free": True, "gpu_released": True}
    assert all(lc["outputs"].values()) and stop["clean"]
    assert len(lc["identity"]["owned_pgids"]) == 2, "the launcher's group and the application's own group (nsys starts it in a group of its own)"
    assert sandbox.processes() == []


def test_capture_termination_fails_alone_when_the_profiler_kills_the_server(sandbox, monkeypatch):
    proc, stop, lc = stub_cell(sandbox, monkeypatch, kill=None)             # the default --kill=sigterm: the capture end signals the application's group
    assert lc["capture_termination"]["server_outlived_capture"] is False and lc["capture_termination"]["first_dead_sample_t"] is not None
    assert lc["cleanup"]["group_empty"] and lc["cleanup"]["port_free"] and lc["cleanup"]["gpu_released"], "cleanup is still verified on its own"
    assert sandbox.processes() == []


def test_normal_shutdown_fails_alone_when_the_server_ignores_sigint(sandbox, monkeypatch):
    proc, stop, lc = stub_cell(sandbox, monkeypatch, cfg={"ignore_sigint": True}, grace=1.0)
    assert lc["capture_termination"]["server_outlived_capture"] is True
    assert lc["normal_shutdown"]["supervisor_exited_on_sigint"] is False and lc["normal_shutdown"]["escalation"] != "none" and stop["killed_after_grace"]
    assert lc["cleanup"]["group_empty"] and lc["cleanup"]["port_free"], "the scoped escalation still cleaned up"
    sandbox.write_engine_config(ignore_sigint=False)


def test_cleanup_fails_alone_when_the_gpu_is_not_released():
    """The cleanup fact reads the GPU compute apps independently of the process facts: a pid of the owned scope still listed by the driver fails it, nothing else."""
    rows = []
    srv = pl.proc_scope.OwnedServer(["/x/basalt"], "http://127.0.0.1:1", "/tmp/never/cell/server", guard=False,
                                    facts=pl.proc_scope.Facts(ps_rows=lambda: rows, port_free=lambda p: True, gpu_compute_pids=lambda: [4242], listener_pids=lambda p: []))
    srv.proc = type("P", (), {"pid": 4242, "poll": lambda self: 0, "wait": lambda self, timeout=None: 0})()
    srv.pgid, srv.owned_pgids, srv.server_pid = 4242, {4242}, 4242
    srv._write_registry = lambda **kw: None
    rec = srv.stop()
    assert rec["cleanup"]["supervisor_exited"] and rec["cleanup"]["group_empty"] and rec["cleanup"]["port_free"]
    assert rec["cleanup"]["gpu_released"] is False and rec["clean"] is False
