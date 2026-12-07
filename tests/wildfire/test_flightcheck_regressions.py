"""Regression tests for the three WILDFIRE II harness failures (FOXFIRE FLIGHTCHECK, directive section 1). Each runs the plan the generators emit NOW, through the real controller, against
the stub engine (tests/wildfire/flightcheck): the failures are reproduced in the real code path, not in an isolated fragment.

 1. Plan C   the engine logs every pass as a prefill mini-pass (pass_end batch=false, one window with entry=true and ends=true) plus a decode pass (pass_end batch=true, no pass_begin),
             sharing one pass id; the reconciler expected one of each and `windows - entry windows` window_decision records (181) while the log has `windows - prefill windows` (186).
 2. E-A      the VRAM step read `<run root>/wf2-e-prefill-v1/<cell>.stdout.gpu.jsonl` while the harness wrote `<run root>/<executed plan id>/...`, and its --home was not the run HOME.
 3. B1       SIGINT ended the engine child, the server supervisor stayed alive, restarted its engine and kept the port; the next cell's requests went to the stale server.
The fixture test at the end reproduces failure 3 with the stub whatever the code under test does (it documents the mechanism the repair must defeat)."""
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

CHUNKS = (256, 1024, 2048, 4096, 8192)


def ea_steps(chunks=CHUNKS):
    out = []
    for c in chunks:
        out += [f"wf2e-32k-c{c}-upgl", f"wf2e-32k-c{c}-upgl-vram", f"wf2e-32k-c{c}-sum"]
    return out


def server_stdout(rr: pr.RunResult, cell: str) -> str:
    return rr.path(cell, "bench.server.stdout" if cell.startswith("wf2e") else "server.stdout").read_text()


# ---------------------------------------------------------------------------------------------------------------------------------- 1. Plan C
def test_plan_c_runs_to_the_end_and_reconciles_prefill_and_decode_sub_passes(sandbox):
    rr = pr.run(sandbox, "C")
    assert {s: c["returncode"] for s, c in rr.commands.items()} == {s: 0 for s in rr.commands}, f"failed steps: {[s for s, c in rr.commands.items() if c['returncode']]}"
    assert "wf2c-compare" in rr.commands and rr.plan["status"] == "evidence_complete"
    rec = json.loads(rr.path("wf2c-requests", "requests.json").read_text())
    assert rec["pass"] is True and rec["reasons"] == [] and rec["totals"]["requests"] == 3
    log = rec["log"]
    assert log["window_decision_records"] == log["records"] - log["prefill_windows"], "one decision per window except the prefill windows"
    assert sandbox.processes() == [], "no stub process outlives the plan"


# ---------------------------------------------------------------------------------------------------------------------------------- 2. E-A
def test_ea_vram_step_resolves_the_samples_and_engine_log_of_its_own_cell(sandbox):
    rr = pr.run(sandbox, "E-A", ea_steps((256,)))
    assert rr.rc("wf2e-32k-c256-upgl") == 0
    assert rr.rc("wf2e-32k-c256-upgl-vram") == 0, rr.path(rr.plan_id, "wf2e-32k-c256-upgl-vram.stdout").read_text()
    v = json.loads(rr.path("wf2e-32k-c256-upgl-vram", "vram.json").read_text())
    assert v["pass"] is True and v["samples"] >= 20 and v["min_free_mib"] >= 1024
    spec, _ = pr.generated("E-A")
    bench_home = next(c["env"]["HOME"] for c in spec["commands"] if c["id"] == "wf2e-32k-c256-upgl").replace("${FOXFIRE_RUN_ROOT}", str(rr.run_root))
    named = [x for x in server_stdout(rr, "wf2e-32k-c256-upgl").splitlines() if x.startswith("[server] engine log: ")]
    assert len(named) == 1 and v["engine_log"] == named[0].split(": ", 1)[1], "the engine log the VRAM step read is the one this cell's server named"
    assert v["engine_log"].startswith(bench_home), "the engine log lies under the HOME the benchmark step ran with"
    assert v["engine_reported_free_mib"] is not None


def test_ea_sweep_of_five_chunks_resolves_every_step_to_its_own_cell(sandbox):
    rr = pr.run(sandbox, "E-A", ea_steps())
    failed = {s: c["returncode"] for s, c in rr.commands.items() if c["returncode"]}
    assert not failed, failed
    seen_logs = set()
    for chunk in CHUNKS:
        cell = f"wf2e-32k-c{chunk}-upgl"
        v = json.loads(rr.path(f"{cell}-vram", "vram.json").read_text())
        s = json.loads(rr.path(f"wf2e-32k-c{chunk}-sum", "summary.json").read_text())
        out = server_stdout(rr, cell)
        assert f"prefill={chunk}" in out, "the server of this cell ran this chunk"
        log = [x for x in out.splitlines() if x.startswith("[server] engine log: ")][0].split(": ", 1)[1]
        assert v["engine_log"] == log and log not in seen_logs, "each cell's VRAM evidence names its own engine log"
        seen_logs.add(log)
        assert f"for chunk {chunk}" in pathlib.Path(log).read_text()
        assert s["chunk"] == chunk and v["min_free_mib"] >= 1024
    assert sandbox.processes() == []


# ---------------------------------------------------------------------------------------------------------------------------------- 3. B1
def test_b1_each_profiled_server_ends_with_its_supervisor_before_the_next_cell(sandbox):
    cells = ["wf2b-b1-graph-s0-l1-upgl", "wf2b-b1-node-s0-l1-upgl"]
    rr = pr.run(sandbox, "B1", cells)
    left = sandbox.processes()                                           # checked before the fixture's scoped cleanup
    assert left == [], f"processes left behind by the plan: {left}"
    assert {c: rr.rc(c) for c in cells} == {c: 0 for c in cells}, {c: rr.rc(c) for c in cells}
    for c in cells:
        out = server_stdout(rr, c)
        reqs = json.loads(rr.path(c, "requests.json").read_text())
        assert out.count(" done ") == len(reqs), "every request of this cell was served by this cell's server"
        assert out.count("[server] stopped") == 1 and "restarting it" not in out and "cannot listen" not in out
    assert rr.plan["status"] == "evidence_complete" and rr.plan["release"]["ok"] is True


def test_wildfire_ii_b1_failure_is_reproduced_by_the_fixture(sandbox):
    """The supervisor restarts a terminated child and keeps the port: signalling the engine child alone stops nothing, and a second server cannot take the port."""
    p = pr.start_server(sandbox, flags=["--spec", "8", "--drafter", "dflash2"], cell_id="plan:cell-1:aaaa")
    first = pr.http_json(sandbox.port, "GET", "/stub/identity")[1]
    os.kill(first["child_pid"], signal.SIGINT)                          # what ProfiledServerProc.stop() did: the process it found by name was the child
    deadline = time.monotonic() + 30
    ident = first
    while time.monotonic() < deadline and ident["child_starts"] < 2:
        time.sleep(0.05)
        try:
            ident = pr.http_json(sandbox.port, "GET", "/stub/identity", timeout=1)[1]
        except OSError:
            pass
    assert p.poll() is None and ident["pid"] == p.pid and ident["child_starts"] == 2 and ident["child_pid"] != first["child_pid"], "the supervisor survived and restarted its engine"
    while pr.http_json(sandbox.port, "GET", "/health")[0] != 200:
        time.sleep(0.05)
    nxt = pr.start_server(sandbox, flags=["--spec", "8", "--drafter", "dflash2"], name="next", cell_id="plan:cell-2:bbbb", wait=False)
    assert nxt.wait(20) == 1 and "cannot listen" in (sandbox.tmp / "next.stdout").read_text(), "the next cell's server cannot start: the stale server keeps the port"
    r = pr.chat(sandbox.port, "next cell request [stub:think=20] [stub:visible=20]")
    assert r["usage"]["completion_tokens"] == 41, "...and the next cell's requests are answered by the stale server"
    assert "s1 done" in (sandbox.tmp / "server.stdout").read_text() and not (sandbox.tmp / "next.stdout").read_text().count(" done ")
    assert pr.http_json(sandbox.port, "GET", "/stub/identity")[1]["cell_id"] == "plan:cell-1:aaaa", "the answering server belongs to the previous cell"
    p.send_signal(signal.SIGINT)
    p.wait(15)
