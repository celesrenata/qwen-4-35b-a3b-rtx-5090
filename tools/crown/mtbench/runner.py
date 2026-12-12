#!/usr/bin/env python3
"""Run the multi-turn benchmark against a basalt server (booted here, or already running with --url) and write result.json.

The runner knows nothing about engine flags: the job script passes them with --server-args. Requests are greedy, streamed, one at a time
except the concurrent steps (forks, the long request with its short ones). A reply is resubmitted into later turns exactly as the model
wrote it. Tool schemas are sent only on live tool-loop turns; scripted turns carry their tool calls in the history.

Outputs in --out: responses.jsonl (one line per request), graded.json, result.json, server.out (boot mode), cmd.txt.
Standard library only.
"""
import argparse
import hashlib
import http.client
import json
import os
import shlex
import signal
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import enginelog as E  # noqa: E402
import graders as G  # noqa: E402
import metrics as M  # noqa: E402
import repogen as R  # noqa: E402
import tasks as T  # noqa: E402
RESULT_VERSION = 1
MAX_ROUNDS = 4
EOS = "248046,248044"
def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()
def file_sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()
def chat(url, messages, max_tokens, tools=None, timeout=1800):
    """one streamed greedy chat completion -> dict(text, tool_calls, usage fields, ttft_s, wall_s) or dict(error=True, ...)"""
    u = urllib.parse.urlparse(url)
    body = {"messages": messages, "temperature": 0, "max_tokens": max_tokens, "reasoning_effort": "none", "stream": True,
            "stream_options": {"include_usage": True}}
    if tools:
        body["tools"] = tools
    t0 = time.time()
    ttft, text, calls, usage, fin = None, [], {}, {}, None
    try:
        conn = http.client.HTTPConnection(u.hostname, u.port or 80, timeout=timeout)
        conn.request("POST", "/v1/chat/completions", json.dumps(body), {"Content-Type": "application/json"})
        resp = conn.getresponse()
        if resp.status != 200:
            return {"error": True, "status": resp.status, "body": resp.read().decode(errors="replace")[:300], "wall_s": round(time.time() - t0, 3)}
        for raw in resp:
            line = raw.decode(errors="replace").strip()
            if not line.startswith("data:"):
                continue
            d = line[5:].strip()
            if d == "[DONE]":
                break
            ev = json.loads(d)
            if ev.get("usage"):
                usage = ev["usage"]
            for ch in ev.get("choices") or []:
                delta = ch.get("delta") or {}
                if delta.get("content"):
                    if ttft is None:
                        ttft = time.time() - t0
                    text.append(delta["content"])
                for tc in delta.get("tool_calls") or []:
                    if ttft is None:
                        ttft = time.time() - t0
                    c = calls.setdefault(tc.get("index", 0), {"id": None, "name": "", "arguments": ""})
                    c["id"] = tc.get("id") or c["id"]
                    f = tc.get("function") or {}
                    c["name"] += f.get("name") or ""
                    c["arguments"] += f.get("arguments") or ""
                if ch.get("finish_reason"):
                    fin = ch["finish_reason"]
        conn.close()
    except (OSError, http.client.HTTPException, ValueError) as e:
        return {"error": True, "status": None, "body": repr(e)[:300], "wall_s": round(time.time() - t0, 3)}
    t = "".join(text)
    tcs = []
    for i in sorted(calls):
        c = calls[i]
        try:
            args = json.loads(c["arguments"] or "{}")
        except ValueError:
            args = {"_raw": c["arguments"]}
        tcs.append({"id": c["id"] or f"call_x{i}", "name": c["name"], "args": args if isinstance(args, dict) else {"_raw": args}, "raw": c["arguments"]})
    return {"text": t, "tool_calls": tcs, "prompt_tokens": usage.get("prompt_tokens"), "completion_tokens": usage.get("completion_tokens"),
            "finish_reason": fin, "ttft_s": round(ttft, 4) if ttft is not None else None, "wall_s": round(time.time() - t0, 3)}
class Server:
    """basalt serve in its own process group (SIGINT, then SIGTERM, then SIGKILL on stop); HOME under OUT as the R9 bench does"""
    def __init__(self, a, out):
        self.out = out
        (out / "home").mkdir(parents=True, exist_ok=True)
        self.cmd = [a.engine + "/bin/basalt", "serve", a.pack, "--python", a.serve_py + "/bin/python3", "--port", str(a.port)]
        self.cmd += shlex.split(a.server_args or "") + list(a.server_arg or [])
        if a.prof:
            self.cmd += ["--expert-profile", a.prof]
        env = dict(os.environ, HOME=str(out / "home"))
        for kv in a.env or []:
            k, _, v = kv.partition("=")
            env[k] = v
        (out / "cmd.txt").write_text(" ".join(shlex.quote(x) for x in self.cmd) + "\n")
        self.f = open(out / "server.out", "w")
        self.p = subprocess.Popen(self.cmd, stdout=self.f, stderr=subprocess.STDOUT, env=env, start_new_session=True)
        self.up, self.rc, self.boot_s = False, None, 0.0
        t0 = time.monotonic()
        while time.monotonic() - t0 < a.boot_timeout:
            if self.p.poll() is not None:
                self.rc = self.p.returncode
                return
            try:
                d = json.load(urllib.request.urlopen(f"http://127.0.0.1:{a.port}/v1/models", timeout=3))
                if d["data"][0].get("status", {}).get("value") == "loaded":
                    self.up = True
                    break
            except Exception:
                pass
            time.sleep(0.5)
        self.boot_s = time.monotonic() - t0
    def stop(self):
        for s, w in ((signal.SIGINT, 180), (signal.SIGTERM, 60), (signal.SIGKILL, 60)):
            try:
                os.killpg(self.p.pid, s)
            except ProcessLookupError:
                break
            try:
                self.p.wait(timeout=w)
                break
            except subprocess.TimeoutExpired:
                continue
        self.rc = self.p.returncode
        if not self.f.closed:
            self.f.close()
    def log(self):
        extra = "".join(p.read_text(errors="replace") for p in sorted((self.out / "home").glob(".cache/basalt/*/engine.log")))
        return (self.out / "server.out").read_text(errors="replace") + extra
class Run:
    def __init__(self, url, plan, repo, log_fn, settle):
        self.url, self.plan, self.repo, self.log_fn, self.settle = url, plan, repo, log_fn, settle
        self.replies, self.calls, self.requests, self.lock = {}, {}, [], threading.Lock()
        self.t0 = None
        self.n_turns_run = 0
    def do_turn(self, name):
        t = self.plan.turns[name]
        reps = {k: (v if v is not None else "") for k, v in self.replies.items()}
        for k in self.plan.turns:
            reps.setdefault(k, "")
        msgs = T.messages_for(self.plan, name, reps)
        rounds, calls_made, final = 0, [], None
        while True:
            rounds += 1
            r = chat(self.url, msgs, t.max_tokens, tools=R.TOOL_SCHEMAS if t.live else None)
            rec = {"turn": name, "round": rounds, "cls": t.cls, "t_send": None, "error": bool(r.get("error"))}
            rec.update({k: v for k, v in r.items() if k in ("prompt_tokens", "completion_tokens", "finish_reason", "ttft_s", "wall_s", "status", "body")})
            rec["sha"] = sha(r.get("text", "")) if not r.get("error") else None
            with self.lock:
                self.requests.append(rec)
            if r.get("error"):
                break
            final = r["text"]
            if t.live and r["tool_calls"] and rounds < MAX_ROUNDS:
                calls_made += [{"name": c["name"], "args": c["args"]} for c in r["tool_calls"]]
                msgs = msgs + [{"role": "assistant", "content": r["text"] or None,
                                "tool_calls": [{"id": c["id"], "type": "function", "function": {"name": c["name"], "arguments": c["raw"] or json.dumps(c["args"], sort_keys=True)}}
                                               for c in r["tool_calls"]]}]
                msgs += [{"role": "tool", "tool_call_id": c["id"], "content": R.run_tool(self.repo, c["name"], c["args"])} for c in r["tool_calls"]]
                continue
            if t.live:
                calls_made += [{"name": c["name"], "args": c["args"]} for c in r["tool_calls"]]
            break
        with self.lock:
            self.replies[name] = final
            self.calls[name] = calls_made
            self.n_turns_run += 1
    def run_step(self, step):
        names = step["turns"]
        before = len(self.requests)
        off = len(self.log_fn())
        if step["concurrent"] and len(names) > 1:
            ths = []
            for n in names:
                def go(n=n):
                    time.sleep(self.plan.turns[n].delay_s)
                    self.do_turn(n)
                ths.append(threading.Thread(target=go))
            for th in ths:
                th.start()
            for th in ths:
                th.join()
        else:
            for n in names:
                self.do_turn(n)
        time.sleep(self.settle)
        lines = E.done_lines(self.log_fn()[off:])
        reqs = [r for r in self.requests[before:] if not r["error"]]
        M.pair_requests(reqs, lines)
        return len(lines)
def grader_self_check(plan):
    """the graders must pass the oracle and fail a corrupted reply on every turn, before the run is trusted"""
    for n, t in plan.turns.items():
        calls = [{"name": t.live["tool"], "args": {t.live["key"]: t.live["expect"]}}] if t.live else None
        if G.grade_turn(t, T.oracle_reply(t), calls)["score"] != 1.0:
            return False
        if G.grade_turn(t, "", calls)["score"] >= 1.0:
            return False
        if t.live and G.grade_turn(t, T.oracle_reply(t), [])["score"] >= 1.0:
            return False
    return True
def execute(a, out, log_fn, boot_s=0.0, pid=None, server_cmd=None, server_rc=None):
    repo = R.generate(a.seed)
    plan = T.build_plan(repo, a.seed)
    want = set(a.scenarios.split(",")) if a.scenarios else set(T.SCENARIOS)
    steps = [s for s in plan.steps if plan.turns[s["turns"][0]].scenario in want]
    tasks = [t for t in plan.tasks if t.scenario in want]
    run = Run(a.url, plan, repo, log_fn, a.settle)
    gpu, host = M.GpuSampler().start(), M.HostSampler(pid).start()
    log0 = len(log_fn())
    t_start = time.time()
    run.t0 = t_start
    n_lines = 0
    for s in steps:
        n_lines += run.run_step(s)
    t_end = time.time()
    gpu_r, host_r = gpu.stop(), host.stop()
    log = log_fn()[log0:]
    grades = {}
    for n, t in plan.turns.items():
        if n in run.replies and run.replies[n] is not None:
            grades[n] = G.grade_turn(t, run.replies[n], run.calls.get(n))
    task_rows = [{"name": t.name, "scenario": t.scenario, "turns": t.turns, "validated": G.validate_task(t, grades)} for t in tasks]
    ok_reqs = [r for r in run.requests if not r["error"]]
    rec = {"requests": run.requests, "log": log, "run_wall_s": t_end - t_start, "boot_s": boot_s, "tasks": task_rows, "gpu": gpu_r, "host": host_r}
    metrics = M.summarize(rec)
    expected_turns = sum(len(s["turns"]) for s in steps)
    checks = {
        "server_up": True,
        "all_turns_executed": run.n_turns_run == expected_turns,
        "some_requests_succeeded": len(ok_reqs) > 0,
        "no_crash": not E.crashed(log),
        "no_err_lines": not E.err_lines(log),
        "engine_lines_for_all_requests": len(ok_reqs) > 0 and metrics["engine_totals"]["lines"] >= len(ok_reqs),
        "grader_self_check": grader_self_check(plan),
    }
    if server_rc is not None:
        checks["server_exit_clean"] = server_rc in (0, -2, -15, 130, 143)
    with open(out / "responses.jsonl", "w") as f:
        for r in run.requests:
            r = dict(r, engine=r.get("engine"))
            f.write(json.dumps(r, sort_keys=True) + "\n")
    (out / "graded.json").write_text(json.dumps({"turns": grades, "tasks": task_rows}, indent=1, sort_keys=True))
    result = {"version": RESULT_VERSION, "workload_sha256": plan.sha256(), "repo_digest": plan.repo_digest, "seed": a.seed, "scenarios": sorted(want),
              "engine": {"dir": a.engine, "sha256_expected": a.expect_engine_sha, "sha256": a.engine_sha}, "pack": {"path": a.pack, "sha256": a.pack_sha},
              "cmd": server_cmd, "url": a.url, "label": a.label, "tasks": task_rows, "metrics": metrics, "harness_checks": checks,
              "err_lines": E.err_lines(log), "error_requests": [r for r in run.requests if r["error"]][:10],
              "reply_sha": {r["turn"] + f"#{r['round']}": r["sha"] for r in run.requests},
              "verdict": "pass" if all(checks.values()) else "fail"}
    (out / "result.json").write_text(json.dumps(result, indent=1, sort_keys=True, default=str))
    return result
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--engine", help="engine store directory (bin/basalt)")
    ap.add_argument("--pack")
    ap.add_argument("--serve-py", help="python environment directory for basalt serve")
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=R.DEFAULT_SEED)
    ap.add_argument("--prof", help="expert profile")
    ap.add_argument("--port", type=int, default=18080)
    ap.add_argument("--server-args", help="engine flags as one string")
    ap.add_argument("--server-arg", action="append", help="one engine flag or value (repeatable; use --server-arg=--flag)")
    ap.add_argument("--env", action="append", help="K=V for the server (repeatable)")
    ap.add_argument("--url", help="use a running server (no boot), e.g. http://127.0.0.1:18080")
    ap.add_argument("--log", help="with --url: the server log file to read engine lines from")
    ap.add_argument("--expect-engine-sha")
    ap.add_argument("--scenarios", help="comma list of S1..S6 (default all)")
    ap.add_argument("--settle", type=float, default=1.5, help="seconds to wait before reading engine lines after a step")
    ap.add_argument("--boot-timeout", type=float, default=2400)
    ap.add_argument("--label", default="")
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    a.engine_sha = a.pack_sha = None
    if a.engine and os.path.exists(a.engine + "/bin/basalt"):
        a.engine_sha = file_sha(a.engine + "/bin/basalt")
    if a.expect_engine_sha and a.engine_sha != a.expect_engine_sha:
        print(f"engine sha256 {a.engine_sha} differs from expected {a.expect_engine_sha}", file=sys.stderr)
        return 2
    if a.pack and os.path.exists(a.pack):
        a.pack_sha = file_sha(a.pack)
    if a.url:
        a.url = a.url.rstrip("/")
        log_fn = (lambda: Path(a.log).read_text(errors="replace") if a.log and Path(a.log).exists() else "")
        res = execute(a, out, log_fn)
    else:
        if not (a.engine and a.pack and a.serve_py):
            ap.error("--engine, --pack and --serve-py are required unless --url is given")
        s = Server(a, out)
        a.url = f"http://127.0.0.1:{a.port}"
        try:
            if not s.up:
                res = {"verdict": "fail", "harness_checks": {"server_up": False}, "server_rc": s.rc}
                (out / "result.json").write_text(json.dumps(res, indent=1))
                print(f"server did not load, rc={s.rc}", file=sys.stderr)
                return 1
            res = execute(a, out, s.log, boot_s=s.boot_s, pid=s.p.pid, server_cmd=s.cmd)
        finally:
            s.stop()
        res["server_rc"] = s.rc
        res["harness_checks"]["server_exit_clean"] = s.rc in (0, -2, -15, 130, 143)
        res["verdict"] = "pass" if all(res["harness_checks"].values()) else "fail"
        (out / "result.json").write_text(json.dumps(res, indent=1, sort_keys=True, default=str))
    m = res["metrics"]
    print(f"verdict {res['verdict']}  validated {m['validated_tasks']}/{m['tasks']}  tasks/GPU-hour {m['validated_tasks_per_gpu_hour']}  "
          f"prompt {m['prompt_tokens']} reused {m['reused_tokens']} ({m['avoided_prefill_pct']}%)  wall {m['run_wall_s']}s")
    return 0
if __name__ == "__main__":
    sys.exit(main())
