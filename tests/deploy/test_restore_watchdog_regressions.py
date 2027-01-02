"""Regressions found on 2027-01-02, against the disposable fakes of test_restore_watchdog.py. No GPU, no real unit."""
import json, os, signal, subprocess, sys, time
import pytest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_restore_watchdog as t
from test_restore_watchdog import WATCHDOG, WatchdogRun, events, touch, verdict, wait_for

@pytest.fixture
def env(tmp_path):
    f = t.FakeServices(); s = str(tmp_path / "state"); t.write_launch_record(s); f.start_engine(); f.start_omni(); runs = []
    class E:
        fakes, state = f, s
        def healthy(self):
            for n in ("healthy", "omni-ok"): touch(os.path.join(f.fakedir, n))
        def run(self, seconds, **k):
            r = WatchdogRun(f, s, int(time.time()) + seconds, **k); runs.append(r); return r
        def calls(self, what): return [c for c in t.read_lines(os.path.join(f.fakedir, "systemctl-calls")) if f" {what} " in c]
        def names(self): return [e["event"] for e in events(s)]
        def cli(self, *a): return subprocess.run([sys.executable, WATCHDOG, *a, "--state-dir", s], capture_output=True, text=True, timeout=60)
    yield E()
    for r in runs: r.stop()
    f.stop_all()

def test_a_healthy_engine_is_never_restarted_and_the_window_ends_restored(env):
    env.healthy(); r = env.run(6, reserve_s=3); r.start(); assert r.wait(15) == 0
    assert not env.calls("stop") and not env.calls("start") and verdict(env.state)["verdict"] == "RESTORED"
    body = json.load(open(os.path.join(env.fakes.fakedir, "omni-last.json")))["body"]
    assert "nonce" not in body and body["max_tokens"] == 64 and body["chat_template_kwargs"] == {"enable_thinking": False} and "wd-" in body["messages"][0]["content"]
def test_a_completion_without_the_string_is_not_verified(env):
    env.healthy(); touch(os.path.join(env.fakes.fakedir, "omni-chatty")); r = env.run(8, reserve_s=3, max_attempts=1, inference_timeout_s=1); r.start()
    assert r.wait(20) == 1 and verdict(env.state)["verdict"] == "RESTORE_FAILED"
def test_expired_lease_retries_stop_at_the_limit_and_the_deadline(env):
    f = env.fakes; touch(os.path.join(f.fakedir, "systemctl-keep-unhealthy")); marker = os.path.join(f.fakedir, "cand"); touch(marker)
    with open(os.path.join(env.state, "lease.json"), "w") as fh: json.dump({"expiry_epoch": 1}, fh)
    r = env.run(14, reserve_s=4, max_attempts=2, health_timeout_s=1, candidate_marker=marker, extra_env={"WD_RETRY_AFTER_S": "0.1"}); deadline = int(r.argv[r.argv.index("--deadline-epoch") + 1]); r.start()
    assert r.wait(25) == 1; v = verdict(env.state); at = [e for e in events(env.state) if e["event"] == "restore_attempt"]
    assert v["verdict"] == "RESTORE_FAILED" and v["epoch"] <= deadline and len(at) == 3
    assert at[1]["epoch"] < deadline - 4 <= at[2]["epoch"] and "reserve_window" in env.names(), "the last attempt belongs to the reserve window"
def test_final_attempt_can_still_restore(env):
    f = env.fakes; keep = os.path.join(f.fakedir, "systemctl-keep-unhealthy"); touch(keep)
    r = env.run(16, reserve_s=6, max_attempts=1, health_timeout_s=1); r.start(); assert wait_for(lambda: "restore_backoff" in env.names(), 12); os.unlink(keep)
    assert r.wait(25) == 0 and verdict(env.state)["verdict"] == "RESTORED"
def test_profile_comes_from_the_deployment(env):
    rec = {"profile": "foxfire64-16x256k", "kv_resident": 1, "argv": ["true"]}; t.write_launch_record(env.state, rec); env.healthy()
    r = env.run(5, reserve_s=0); r.start(); assert r.wait(10) == 3
    r = env.run(3, reserve_s=0); r.argv += ["--expected-profile", "foxfire64-16x256k"]; r.start(); assert r.wait(10) == 0
    r = env.run(3, reserve_s=0); r.argv += ["--expected-profile", "foxfire64-16x256k", "--expected-kv-resident", "2"]; r.start(); assert r.wait(10) == 3
def test_disarm_stops_the_watchdog(env):
    env.healthy(); r = env.run(60, reserve_s=0); r.start(); assert wait_for(lambda: "status" in env.names())
    d = env.cli("disarm"); assert d.returncode == 0, d.stderr
    assert r.wait(5) == 0 and env.names()[-1] == "disarmed" and not os.path.exists(os.path.join(env.state, "watchdog.json")) and verdict(env.state) is None
    t.rm_health(env.fakes.fakedir); time.sleep(1.5); assert not env.calls("start")
def test_disarm_lets_a_restart_finish_and_keeps_its_files(env):
    touch(os.path.join(env.fakes.fakedir, "systemctl-keep-unhealthy")); r = env.run(60, reserve_s=0, health_timeout_s=4); r.start(); assert wait_for(lambda: "restore_started" in env.names())
    assert env.cli("disarm", "--wait-s", "0.5").returncode == 5 and os.path.exists(os.path.join(env.state, "watchdog.json"))
    assert env.cli("disarm").returncode == 0 and len(env.calls("start")) == 1
def test_disarm_leaves_a_reused_pid_alone(env):
    p = subprocess.Popen(["sleep", "60"])
    try:
        with open(os.path.join(env.state, "watchdog.json"), "w") as fh: json.dump({"pid": p.pid, "armed_epoch": int(time.time())}, fh)
        assert env.cli("disarm").returncode == 0 and p.poll() is None
    finally: p.kill(); p.wait()
def fallback(env, seconds, cmd, **k):
    """no unit on this host: a systemctl that knows nothing comes first in PATH"""
    b = os.path.join(env.fakes.fakedir, "bin"); os.makedirs(b, exist_ok=True)
    with open(os.path.join(b, "systemctl"), "w") as fh: fh.write("#!/bin/sh\nexit 1\n")
    os.chmod(os.path.join(b, "systemctl"), 0o755)
    r = env.run(seconds, restore_cmd=["bash", "-c", cmd], extra_env={"WD_FAKE_SYSTEMCTL": "", "PATH": b + ":" + os.environ["PATH"]}, **k); r.start(); return r
def test_fallback_server_keeps_running(env):
    d = env.fakes.fakedir; r = fallback(env, 30, f"echo $$ > {d}/fb; echo loading; touch {d}/healthy {d}/omni-ok; exec sleep 60", reserve_s=0)
    try:
        assert r.wait(20) == 0 and verdict(env.state)["verdict"] == "RESTORED"; os.kill(int(open(f"{d}/fb").read()), 0)
        assert open(os.path.join(env.state, "fallback.log")).read() == "loading\n"
    finally: os.killpg(int(open(f"{d}/fb").read()), signal.SIGKILL)
def test_fallback_is_stopped_before_the_next_one(env):
    d = env.fakes.fakedir; r = fallback(env, 12, f"pgrep -F {d}/fb && touch {d}/overlap; echo $$ > {d}/fb; echo x >> {d}/n; exec sleep 60", reserve_s=0, max_attempts=2, start_timeout_s=1, health_timeout_s=1)
    try: assert r.wait(25) == 1 and len(t.read_lines(f"{d}/n")) == 2 and not os.path.exists(f"{d}/overlap")
    finally: os.killpg(int(open(f"{d}/fb").read()), signal.SIGKILL)
def test_fallback_that_exits_is_reported(env):
    r = fallback(env, 6, "exit 9", reserve_s=3, max_attempts=1); assert r.wait(15) == 1
    assert any("exited with 9" in str(e.get("detail")) for e in events(env.state))
def test_key_is_sent_but_never_recorded(env, tmp_path):
    k = tmp_path / "key"; k.write_text("sk-test-123\n"); env.healthy(); r = env.run(3, reserve_s=0); r.argv += ["--api-key-file", str(k)]; r.start(); assert r.wait(10) == 0
    assert json.load(open(os.path.join(env.fakes.fakedir, "omni-last.json")))["authorization"] == "Bearer sk-test-123"
    assert not any("sk-test" in open(os.path.join(env.state, n), errors="replace").read() for n in os.listdir(env.state))
def test_status_reports_health(env):
    u = ("--engine-url", f"http://127.0.0.1:{env.fakes.engine_port}/health", "--omniroute-url", f"http://127.0.0.1:{env.fakes.omni_port}/v1/chat/completions")
    assert env.cli("status", *u).returncode == 1; env.healthy(); r = env.cli("status", *u); assert r.returncode == 0 and json.loads(r.stdout)["healthy"]
    r = env.run(60, reserve_s=0); r.start(); assert wait_for(lambda: "status" in env.names()); assert env.cli("status").returncode == 0, "status uses the armed watchdog's addresses"
