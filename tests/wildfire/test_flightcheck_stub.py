"""The stub engine and server alone (FOXFIRE FLIGHTCHECK): startup and readiness, port ownership, the supervisor/child pair with automatic child restart, concurrent requests, the thinking
phase and its budget, wrap-up injection, EOS and output-budget truncation, stream-event coalescing, done-line accounting, proposal windows with prefill mini-pass + decode pass, profiler
capture start and stop, clean process-group termination. Positive and negative. CPU only, loopback, temporary directories."""
import json
import os
import pathlib
import signal
import subprocess
import sys
import threading
import time

import pytest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "tools" / "wildfire"))
from flightcheck.conftest import sandbox  # noqa: E402,F401
import flightcheck.plan_runner as pr  # noqa: E402
import throughput_accounting as ta  # noqa: E402

SPEC = ["--spec", "8", "--drafter", "dflash2", "--dflash2-weights", "bf16"]


def stop(p: subprocess.Popen) -> int:
    if p.poll() is None:
        p.send_signal(signal.SIGINT)
    return p.wait(15)


def stdout(sb, name="server") -> str:
    return (sb.tmp / f"{name}.stdout").read_text()


def test_startup_readiness_and_port_ownership(sandbox):
    p = pr.start_server(sandbox, flags=SPEC)
    assert pr.http_json(sandbox.port, "GET", "/health")[0] == 200
    ident = pr.http_json(sandbox.port, "GET", "/stub/identity")[1]
    assert ident["pid"] == p.pid and ident["child_pid"] not in (None, p.pid) and ident["port"] == sandbox.port
    out = stdout(sandbox)
    assert "[server] ready" in out and "[server] engine log:" in out
    # a second server on the same port does not start: the first keeps the port
    q = pr.start_server(sandbox, flags=SPEC, name="second", wait=False)
    assert q.wait(15) == 1 and "cannot listen" in stdout(sandbox, "second")
    assert pr.http_json(sandbox.port, "GET", "/stub/identity")[1]["pid"] == p.pid
    assert stop(p) == 0
    assert "[server] stopped" in stdout(sandbox)


def test_unknown_flags_are_refused_in_serve_and_generate_mode(sandbox):
    p = pr.start_server(sandbox, flags=["--no-such-flag", "1"], wait=False)
    assert p.wait(15) == 2 and "unknown flag --no-such-flag" in (sandbox.tmp / "server.stderr").read_text()
    eng = sandbox.env["FOXFIRE_ENGINE_BIN_UPW2"]
    r = subprocess.run([eng, "--model", "x"], capture_output=True, text=True)              # generate mode (PHOENIX Stage 1, additive) needs its prompt
    assert r.returncode == 2 and "--tokens-file is required" in r.stderr
    r = subprocess.run([eng, "--model", "x", "--tokens-file", "y", "--no-such-flag", "1"], capture_output=True, text=True)
    assert r.returncode == 2 and "unknown flag --no-such-flag" in r.stderr
    r = subprocess.run([eng, "frobnicate"], capture_output=True, text=True)
    assert r.returncode == 2 and "implements `serve`, `--version`" in r.stderr
    assert subprocess.run([eng, "--version"], capture_output=True, text=True).stdout.startswith("basalt 0.6.2 (STUB")


def test_child_restart_keeps_port_and_supervisor_exactly_as_in_wildfire_ii(sandbox):
    p = pr.start_server(sandbox, flags=SPEC)
    before = pr.http_json(sandbox.port, "GET", "/stub/identity")[1]
    os.kill(before["child_pid"], signal.SIGINT)                         # the engine child alone is signalled
    end = time.monotonic() + 15
    while time.monotonic() < end:
        try:
            now = pr.http_json(sandbox.port, "GET", "/stub/identity", timeout=1)[1]
            if now["child_starts"] == 2 and pr.http_json(sandbox.port, "GET", "/health")[0] == 200:
                break
        except OSError:
            pass
        time.sleep(0.05)
    assert now["pid"] == p.pid and p.poll() is None, "the supervisor must survive the loss of its child"
    assert now["child_pid"] != before["child_pid"] and now["port"] == before["port"]
    assert "restarting it (the server keeps port" in stdout(sandbox)
    assert stop(p) == 0


def test_child_restart_can_be_disabled_for_the_negative_case(sandbox):
    sandbox.write_engine_config(restart=False)
    p = pr.start_server(sandbox, flags=SPEC)
    ident = pr.http_json(sandbox.port, "GET", "/stub/identity")[1]
    os.kill(ident["child_pid"], signal.SIGTERM)
    time.sleep(1.0)
    assert pr.http_json(sandbox.port, "GET", "/health")[0] == 503, "no child: the server is not healthy"
    assert "not restarting" in stdout(sandbox)
    stop(p)


def test_concurrent_requests_share_the_server_and_each_has_a_done_line(sandbox):
    p = pr.start_server(sandbox, flags=SPEC + ["--max-running", "2"])
    res = []

    def go(i):
        res.append(pr.chat(sandbox.port, f"request {i} [stub:think=100] [stub:visible=60]"))
    th = [threading.Thread(target=go, args=(i,)) for i in range(2)]
    [t.start() for t in th]
    [t.join(30) for t in th]
    assert len(res) == 2 and all(r["usage"]["completion_tokens"] == 161 and r["finish_reason"] == "stop" for r in res)
    dones = ta.parse_done_lines(stdout(sandbox))
    assert len(dones) == 2 and {d["slot"] for d in dones} == {1, 2} and all(d["generated"] == 161 for d in dones)
    stop(p)


def test_thinking_tokens_are_counted_but_never_streamed(sandbox):
    p = pr.start_server(sandbox, flags=["--max-running", "1"])
    r = pr.chat(sandbox.port, "x [stub:think=100] [stub:visible=30]")
    assert r["usage"]["completion_tokens"] == 131, "100 thinking + 30 visible + EOS are generated"
    assert len(r["text"].split()) == 30, "only the visible tokens reach the client"
    stop(p)


def test_thinking_budget_injects_the_wrap_up_tokens_and_the_done_line_counts_them(sandbox):
    env = {"BASALT_QWEN4_PROPOSAL_LOG": str(sandbox.tmp / "prop.jsonl"), "BASALT_QWEN4_PROPOSAL_IDS": "1"}
    p = pr.start_server(sandbox, flags=SPEC, env=env)
    r = pr.chat(sandbox.port, "budget [stub:think=400] [stub:visible=50]")
    out = stdout(sandbox)
    assert "thinking budget reached (240 tokens), wrapping up" in out
    assert r["usage"]["completion_tokens"] == 240 + 16 + 51, "240 budget tokens + 16 injected wrap-up tokens + reply and EOS"
    assert ta.parse_done_lines(out)[0]["generated"] == r["usage"]["completion_tokens"]
    evs = [json.loads(x) for x in (sandbox.tmp / "prop.jsonl").read_text().splitlines()]
    begins = [e for e in evs if e.get("ev") == "pass_begin"]
    assert [b["pass"] for b in begins] == [0, 1] and begins[1]["reply_from"] == begins[0]["n"]
    stop(p)


def test_output_budget_and_eos_truncation(sandbox):
    env = {"BASALT_QWEN4_PROPOSAL_LOG": str(sandbox.tmp / "prop.jsonl"), "BASALT_QWEN4_PROPOSAL_IDS": "1"}
    p = pr.start_server(sandbox, flags=SPEC, env=env)
    cut = pr.chat(sandbox.port, "cap [stub:think=10] [stub:visible=300]", max_tokens=50)
    assert cut["finish_reason"] == "length" and cut["usage"]["completion_tokens"] == 50
    overshoot = 0
    for n in range(20, 36):                                              # some visible lengths end inside a speculative window: the window commits past EOS, the request keeps up to EOS
        r = pr.chat(sandbox.port, f"eos {n} [stub:think=10] [stub:visible={n}]")
        assert r["finish_reason"] == "stop" and r["usage"]["completion_tokens"] == 10 + n + 1
    wins = [json.loads(x) for x in (sandbox.tmp / "prop.jsonl").read_text().splitlines() if '"window"' in x]
    overshoot = sum(len(w["committed"]) - w["kept"] for w in wins if w["ends"] and w["kept"] is not None)
    assert overshoot > 0, "at least one request ended inside a window that committed past EOS"
    stop(p)


def test_stream_events_are_coalesced(sandbox):
    sandbox.write_engine_config(coalesce=4)
    p = pr.start_server(sandbox, flags=["--max-running", "1"])
    r = pr.chat(sandbox.port, "c [stub:think=10] [stub:visible=40]")
    assert len(r["stamps"]) == 10 and len(r["text"].split()) == 40, "40 tokens in events of 4"
    sandbox.write_engine_config(coalesce=1)
    stop(p)


def test_proposal_log_has_prefill_mini_pass_and_decode_pass_sharing_one_pass_id(sandbox):
    env = {"BASALT_QWEN4_PROPOSAL_LOG": str(sandbox.tmp / "prop.jsonl"), "BASALT_QWEN4_PROPOSAL_IDS": "1", "BASALT_QWEN4_DFLASH2_REASONS": str(sandbox.tmp / "reasons.jsonl")}
    p = pr.start_server(sandbox, flags=SPEC, env=env)
    pr.chat(sandbox.port, "pass [stub:think=60] [stub:visible=80]")
    recs = [json.loads(x) for x in (sandbox.tmp / "prop.jsonl").read_text().splitlines()]
    begins = [r for r in recs if r.get("ev") == "pass_begin"]
    ends = [r for r in recs if r.get("ev") == "pass_end"]
    wins = [r for r in recs if "window" in r]
    assert len(begins) == 1 and [e["batch"] for e in ends] == [False, True] and {e["pass"] for e in ends} == {0}
    assert wins[0]["entry"] and wins[0]["ends"] and wins[0]["T"] == 1 and wins[1]["entry"] and not wins[1]["ends"]
    dec = [json.loads(x) for x in (sandbox.tmp / "reasons.jsonl").read_text().splitlines() if '"window_decision"' in x]
    assert len(dec) == len(wins) - 1, "one decision per window except the prefill window"
    assert [w["window"] for w in wins] == list(range(len(wins)))
    stop(p)


def test_identities_off_writes_the_v1_window_records_only(sandbox):
    env = {"BASALT_QWEN4_PROPOSAL_LOG": str(sandbox.tmp / "prop.jsonl")}
    p = pr.start_server(sandbox, flags=SPEC, env=env)
    pr.chat(sandbox.port, "off [stub:think=20] [stub:visible=30]")
    recs = [json.loads(x) for x in (sandbox.tmp / "prop.jsonl").read_text().splitlines()]
    assert all("ev" not in r and "v" not in r and "req" not in r for r in recs) and len(recs) > 5
    stop(p)


def test_gpu_state_follows_the_engine_child_and_is_released_when_it_dies(sandbox):
    assert sandbox.gpu_pids() == []
    p = pr.start_server(sandbox, flags=SPEC)
    child = pr.http_json(sandbox.port, "GET", "/stub/identity")[1]["child_pid"]
    assert sandbox.gpu_pids() == [child] and sandbox.gpu_used() > 20000
    smi = subprocess.run([sandbox.env["FL_NVIDIA_SMI"], "--query-compute-apps=pid", "--format=csv,noheader"], capture_output=True, text=True).stdout.split()
    assert smi == [str(child)]
    stop(p)
    assert sandbox.gpu_pids() == [] and sandbox.gpu_used() == 600


def test_process_group_termination_leaves_nothing_and_frees_the_port(sandbox):
    p = pr.start_server(sandbox, flags=SPEC, new_session=True)
    pgid = os.getpgid(p.pid)
    child = pr.http_json(sandbox.port, "GET", "/stub/identity")[1]["child_pid"]
    assert {r[0] for r in pr.listing() if r[2] == pgid} >= {p.pid, child}, "supervisor and engine child share the owned process group"
    os.killpg(pgid, signal.SIGINT)
    assert p.wait(15) == 0
    time.sleep(0.3)
    assert [r for r in pr.listing() if r[2] == pgid] == [] and sandbox.processes() == []
    import socket
    with socket.socket() as s:
        assert s.connect_ex(("127.0.0.1", sandbox.port)) != 0


def test_profiler_shim_records_capture_start_and_stop_and_writes_the_trace_after_exit(sandbox):
    out = sandbox.tmp / "trace" / "cell"
    code = "import time; time.sleep(1.2)"
    r = subprocess.run([sandbox.env["FOXFIRE_NSYS_BIN"], "profile", "--delay=0.2", "--duration=0.3", "--kill=none", "--force-overwrite=true", "--export=sqlite", "-o", str(out), "--",
                        sys.executable, "-c", code], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0
    ev = json.loads(pathlib.Path(str(out) + ".nsys-rep").read_bytes().split(b"\n", 1)[1])
    names = [e["ev"] for e in ev]
    assert names == ["capture_start", "capture_stop", "target_exit"] and ev[2]["rc"] == 0
    assert pathlib.Path(str(out) + ".sqlite").stat().st_size > 0


def test_profiler_shim_default_kill_ends_the_application_at_the_end_of_the_capture(sandbox):
    out = sandbox.tmp / "trace" / "killed"
    r = subprocess.run([sandbox.env["FOXFIRE_NSYS_BIN"], "profile", "--delay=0.1", "--duration=0.2", "-o", str(out), "--", sys.executable, "-c", "import time; time.sleep(30)"],
                       capture_output=True, text=True, timeout=30)
    ev = json.loads(pathlib.Path(str(out) + ".nsys-rep").read_bytes().split(b"\n", 1)[1])
    assert "target_signalled" in [e["ev"] for e in ev] and r.returncode != 0


def test_production_mechanisms_are_shims_that_only_record(sandbox):
    for name in ("systemctl", "sudo", "qwen4-window.sh"):
        assert pathlib.Path(sandbox.bin / name).read_text().startswith("#!") and subprocess.run([str(sandbox.bin / name), "stop", "inkling"]).returncode == 0
    assert len(sandbox.prod_calls()) == 3
    sandbox.calls.write_text("")                                           # the fixture asserts the log is empty at teardown: this test made its calls on purpose


def test_every_path_a_plan_step_resolves_is_inside_the_sandbox(sandbox):
    spec, _rec = pr.generated("C")
    spec = pr._subst(sandbox, spec, None)
    for c in spec["commands"]:
        assert c["env"].get("PATH", sandbox.path) == sandbox.path and c["env"].get("FL_NVIDIA_SMI", sandbox.env["FL_NVIDIA_SMI"]).startswith(str(sandbox.tmp))
        assert "18190" not in json.dumps(c["argv"]), "the production port stays out of the sandbox"
    for k, v in sandbox.env.items():
        if k.startswith("FOXFIRE_ENGINE") or k in ("FOXFIRE_PACK", "FOXFIRE_NSYS_BIN", "FOXFIRE_SERVE_PY", "FOXFIRE_RUN_ROOT"):
            assert v.startswith(str(sandbox.tmp)), (k, v)
