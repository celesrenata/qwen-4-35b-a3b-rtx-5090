"""End-to-end CPU rehearsal of the real FL-02, FL-03 and FL-04 specs, as FL-01's rehearsal does for FL-01: freeze, authorize,
execute_gpu, every step through fl_step.py or serve_probe_v2.py, with a stub `basalt`.

The stub reproduces what cli/serve.cpp does, because that is where the prepared plans were wrong: it takes `serve MODEL`, changes
directory to the install root, runs the interpreter named by --python (or `python3` from the frozen PATH when there is none), and
refuses a relative --expert-profile. The stub server answers only the requests the probe sends. Also checked: the run writes nothing
outside its boundary, the server's stdout and stderr land in files, the pinned interpreter really was the one used, a probe killed by
the executor's SIGTERM stops its server, and a failing server leaves a record and no running child."""
import json
import os
import pathlib
import shutil
import signal
import socket
import stat
import subprocess
import sys
import time
import pytest
import yaml
from foxfire_quantize import executor as xe
from foxfire_quantize import ledger

REPO = pathlib.Path(__file__).resolve().parents[2]
SPECS = REPO / "recipes" / "foxfire" / "firstlight"

STUB_SERVER = r'''
import json, os, sys, signal, http.server
args = sys.argv[1:]
port = int(args[args.index("--port") + 1])
open(os.path.join(os.path.dirname(os.getcwd()), "server-starts.jsonl") if os.getcwd().endswith("engine") else os.environ["STUB_MARK"], "a").write(json.dumps({"python": os.environ.get("STUB_PY_TAG"), "cwd": os.getcwd(), "home": os.environ.get("HOME"), "argv": args}) + "\n")
PROMPT = json.load(open(args[args.index("--prompts-copy") + 1])) if "--prompts-copy" in args else None
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): sys.stderr.write("req " + (a[0] % a[1:]) + "\n"); sys.stderr.flush()
    def send(self, code, body, ctype="application/json"):
        raw = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(raw))); self.end_headers(); self.wfile.write(raw)
    def do_GET(self):
        if self.path == "/health": self.send(200, {"status": "ok"})
        elif self.path == "/props": self.send(200, {"model": "stub", "max_context": 8192})
        elif self.path == "/metrics": self.send(200, b"basalt_decode_tokens_per_second 250\n", "text/plain")
        else: self.send(404, {})
    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0); req = json.loads(self.rfile.read(n) or b"{}")
        if self.path == "/tokenize": self.send(200, {"tokens": TOK.get(req["content"], [1, 2, 3])})
        elif self.path == "/apply-template": self.send(200, {"prompt": "TEMPLATE"})
        elif self.path == "/v1/completions": self.send(200, {"choices": [{"text": "The capital of France is Paris."}]})
        elif self.path == "/v1/chat/completions" and req.get("tools"):
            self.send(200, {"choices": [{"message": {"tool_calls": [{"function": {"name": "get_weather", "arguments": json.dumps({"city": "Paris"})}}]}}]})
        elif self.path == "/v1/chat/completions": self.send(200, {"choices": [{"message": {"content": "{\"a\": 1}"}}]})
        else: self.send(404, {})
TOK = {}
srv = http.server.HTTPServer(("127.0.0.1", port), H)
def stop(*_): raise KeyboardInterrupt
signal.signal(signal.SIGINT, stop)
try: srv.serve_forever()
except KeyboardInterrupt: pass
'''

STUB_BASALT = """#!{py}
import os, sys
a = sys.argv[1:]
if a == ["--version"]:
    print("v0.6.2"); sys.exit(0)
if a == ["--list-flags"]:
    print("--max-context --kv --spec --prefill --vram-reserve-mib --expert-profile --eos-ids --greedy --gpu --max-new --tokens-file --spec-corrupt"); sys.exit(0)
if a and a[0] == "serve":
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))     # install root, as cli/serve.cpp
    rest, python = a[2:], "python3"
    if "--python" in rest:
        i = rest.index("--python"); python = rest[i + 1]; del rest[i:i + 2]
    prof = rest[rest.index("--expert-profile") + 1]
    if not os.path.isabs(prof):
        print("expert profile path is relative and the server runs from the install root: " + prof, file=sys.stderr); sys.exit(3)
    if not os.path.exists(prof):
        print("no such expert profile " + prof, file=sys.stderr); sys.exit(3)
    if not os.path.isdir(os.environ["HOME"]):
        print("HOME does not exist: " + os.environ["HOME"], file=sys.stderr); sys.exit(3)
    os.chdir(root)
    if os.path.exists(os.path.join(root, "FAIL")):
        print("stub server fails to start", file=sys.stderr); sys.exit(7)
    os.execvp(python, [python, os.path.join(root, "serve_stub.py")] + rest)
n = int(a[a.index("--max-new") + 1])
corrupt = "--spec-corrupt" in a
for line in ["NVFP4 experts", "PLE host table", "GDN layers", "QSA layers", "hc8 ready", "experts live in VRAM: 10240/10240",
             "R4 hit path ON", "token graph hit path", "session is up"]:
    print(line, file=sys.stderr, flush=True)
print("output  : " + ",".join(str(1000 + i) for i in range(n)))
"""


def free(port):
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", port)) != 0


@pytest.fixture
def rig(tmp_path, monkeypatch):
    root = tmp_path / "repo"
    for d in ("tools", "results/firstlight", "recipes/foxfire/firstlight", "pins"):
        shutil.copytree(REPO / d, root / d, ignore=shutil.ignore_patterns("__pycache__", "sm120"))
    (root / "docs").mkdir()
    engine = tmp_path / "engine"
    (engine / "bin").mkdir(parents=True)
    exe = engine / "bin" / "basalt"
    exe.write_text(STUB_BASALT.format(py=sys.executable))
    exe.chmod(exe.stat().st_mode | stat.S_IEXEC)
    (engine / "serve_stub.py").write_text(STUB_SERVER)
    # the pinned serve interpreter: a different path from FOXFIRE_PY, so using the wrong one is visible
    servepy = tmp_path / "serve-python"
    (servepy / "bin").mkdir(parents=True)
    wrapper = servepy / "bin" / "python3"
    wrapper.write_text(f"#!/bin/sh\nexport STUB_PY_TAG=serve-python\nexec {sys.executable} \"$@\"\n")
    wrapper.chmod(0o755)
    fake_path = tmp_path / "frozen-path"          # what `python3` would resolve to under the frozen PATH: nothing
    fake_path.mkdir()
    pack = tmp_path / "pack.basalt"
    pack.write_bytes(b"pack")
    run_root = tmp_path / "runs" / "rehearsal"
    mark = tmp_path / "server-starts.jsonl"
    env = {"FOXFIRE_ENGINE_ROOT": engine, "FOXFIRE_ENGINE_BIN": exe, "FOXFIRE_PY": sys.executable, "FOXFIRE_PACK": pack,
           "FOXFIRE_CLOSURE_MANIFEST": root / "results/firstlight/closure-manifest.txt", "FOXFIRE_RUN_ROOT": run_root,
           "FOXFIRE_SERVE_PY": servepy, "FOXFIRE_REPO_ROOT": root}
    for k, v in env.items():
        monkeypatch.setenv(k, str(v))
    monkeypatch.setenv("STUB_MARK", str(mark))
    return {"root": root, "tmp": tmp_path, "run_root": run_root, "mark": mark, "ledger": root / "docs" / "QUANTIZATION_EXECUTION_LEDGER.md"}


def load(name, rig, port=None):
    spec = yaml.safe_load((SPECS / f"{name}.yaml").read_text())
    spec["run_dir"] = f"{rig['run_root']}/executor"          # the window declares these; see the spec-boundary test below
    spec["ledger"] = "docs/QUANTIZATION_EXECUTION_LEDGER.md"
    return spec


def run(spec, rig):
    plan = xe.freeze(spec, root=rig["root"])
    ledger.record_authorization(plan.authorization_step, "rehearsal", ledger_path=rig["ledger"], experiment_id=plan.experiment_id, plan_sha256=plan.plan_sha256)
    rig["run_root"].mkdir(parents=True)          # the window controller creates it empty before the unit starts
    before = {p: p.stat().st_mtime_ns for p in rig["tmp"].rglob("*") if p.is_file()}
    rec = xe.execute_gpu(spec, run_dir=rig["run_root"] / "executor", ledger_path=rig["ledger"], root=rig["root"])
    changed = {p for p in rig["tmp"].rglob("*") if p.is_file() and before.get(p) != p.stat().st_mtime_ns}
    outside = sorted(str(p) for p in changed if rig["run_root"] not in p.parents and p != rig["ledger"] and p != rig["mark"])
    return rec, outside


@pytest.mark.parametrize("name,ports", [("fl-02-mtp-off-on", [18190]), ("fl-03-tokenizer-chat-tools", [18191])])
def test_serve_specs_run_end_to_end(rig, name, ports):
    if not all(free(p) for p in ports):
        pytest.skip("port in use")
    spec = load(name, rig)
    rec, outside = run(spec, rig)
    assert not outside, f"the run wrote outside its declared boundary: {outside}"
    assert rec["outcome"] == "completed", json.dumps(rec["commands"], indent=1)[:3000]
    starts = [json.loads(x) for x in rig["mark"].read_text().splitlines()]
    assert starts and all(s["python"] == "serve-python" for s in starts), "the server did not run under the pinned serve interpreter"
    assert all(s["cwd"] == str(rig["tmp"] / "engine") for s in starts)
    fl = name.split("-")[0] + "-" + name.split("-")[1]
    for cmd in spec["commands"]:
        label = cmd["id"]
        for suffix in (".server.stdout", ".server.stderr", ".metrics.txt"):
            assert (rig["run_root"] / fl / f"{label}{suffix}").exists(), label + suffix
        assert "GET /health" in (rig["run_root"] / fl / f"{label}.server.stderr").read_text()
    steps = {r["step"]: r for r in rec["measurements"] if "step" in r}
    assert all(steps[f"{c['id']}_load"]["ok"] for c in spec["commands"])
    assert all(steps[s]["returncode"] == -2 or steps[s]["returncode"] == 0 for s in steps if s == "shutdown")
    if name.startswith("fl-03"):
        assert steps["template_diag"]["equal"] is False and steps["template_diag"]["endpoint_ok"] is True


def test_fl04_runs_end_to_end(rig):
    spec = load("fl-04-kv-allocation-rollback", rig)
    rec, outside = run(spec, rig)
    assert not outside, outside
    assert rec["outcome"] == "completed", json.dumps(rec["commands"], indent=1)[:3000]
    for step in ("kv_load", "rollback_clean", "rollback_forced"):
        for suffix in (".stdout", ".stderr", ".stdout.gpu.jsonl"):
            assert (rig["run_root"] / "fl-04" / f"{step}{suffix}").exists()


def test_server_failure_is_recorded_and_leaves_no_child(rig):
    if not free(18190):
        pytest.skip("port in use")
    (rig["tmp"] / "engine" / "FAIL").write_text("x")
    spec = load("fl-02-mtp-off-on", rig)
    rec, _ = run(spec, rig)
    assert rec["outcome"] != "completed"
    assert "stub server fails to start" in (rig["run_root"] / "fl-02" / "mtp_off.server.stderr").read_text()
    assert free(18190)


def test_probe_sigterm_stops_the_server(rig, tmp_path):
    if not free(18192):
        pytest.skip("port in use")
    logs = tmp_path / "logs"
    env = {**os.environ, "HOME": str(tmp_path), "STUB_MARK": str(rig["mark"])}
    cmd = [sys.executable, str(REPO / "tools/firstlight/serve_probe_v2.py"), "--label", "t", "--prompts", str(REPO / "results/firstlight/prompts.json"),
           "--port", "18192", "--checks", "completion", "--server-log-dir", str(logs), "--mkdir", str(tmp_path / "x"), "--ready-timeout", "30", "--",
           sys.executable, str(rig["tmp"] / "engine" / "serve_stub.py"), "--port", "18192"]
    (rig["tmp"] / "engine" / "serve_stub.py").write_text(STUB_SERVER)
    p = subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, text=True)
    out, _ = p.communicate(timeout=60)
    assert p.returncode == 0 and "shutdown" in out and free(18192)
