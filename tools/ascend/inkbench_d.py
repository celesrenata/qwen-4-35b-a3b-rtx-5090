#!/usr/bin/env python3
"""Item 5 driver (runs ON esnixi, stdlib only). Sends the recovered-corpus work file of one model to one chat server with a closed-loop client of C workers, records every request.
  inkbench.py --arm ink|kv|r0 --out DIR --work work-X.jsonl.gz --plan plan.json --passes 6:full,1:sub,2:sub,4:sub [--url U] [--boot-engine E --pack P --spec N] [--journal-unit UNIT]
A pass `C:full|sub` = concurrency C over the seeded order (plan.json `order`, or `subset_every_3rd`), one cohort, no retries. The first pass is the request set unmodified; every later pass puts a
unique one-line nonce at the very start of the first message so no prompt cache from an earlier pass can serve it (identical text on both models' arms, stated in the report). Two tiny warm-up
requests precede every pass and belong to no cohort. Server-side lines: the engine's stdout (kv, r0) or `journalctl -u inkling2-rtx` since the pass start (ink). The engine is started only for kv/r0
(in its own process group), never the production unit. Timeout per request 1800 s; a request still running 120 s after the pass deadline (1,500 s full pass, 900 s subset pass) is recorded `unfinished`."""
import argparse, gzip, json, os, pathlib, queue, subprocess, sys, threading, time, urllib.error, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
REQ_TIMEOUT = 1800.0
def load_work(path):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return {r["id"]: r for r in map(json.loads, f)}
def with_nonce(body, nonce):
    b = json.loads(json.dumps(body)); m = b["messages"][0]
    if isinstance(m["content"], str): m["content"] = f"[bench pass {nonce}]\n" + m["content"]
    else: m["content"] = [{"type": "text", "text": f"[bench pass {nonce}]\n"}] + list(m["content"])
    return b
def post(url, body, timeout):
    req = urllib.request.Request(url.rstrip("/") + "/v1/chat/completions", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")
    out = {"ok": False, "http_status": None, "error": None, "timed_out": False}
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            out["http_status"] = r.status; data = json.loads(r.read().decode("utf-8"))
        ch = data["choices"][0]; msg = ch.get("message") or {}
        out.update(ok=True, finish_reason=ch.get("finish_reason"), content=msg.get("content"), tool_calls=msg.get("tool_calls"), reasoning=msg.get("reasoning_content") or msg.get("reasoning"), usage=data.get("usage"))
    except urllib.error.HTTPError as e:
        out.update(http_status=e.code, error=f"HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:400]}")
    except (TimeoutError, OSError, ValueError, KeyError, IndexError, TypeError) as e:
        out["error"] = f"{type(e).__name__}: {e}"; out["timed_out"] = "timed out" in str(e).lower()
    return out
class Smi(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True); self.rows = []; self.ev = threading.Event()
    def run(self):
        while not self.ev.is_set():
            try:
                o = subprocess.run(["nvidia-smi", "--query-gpu=power.draw,memory.used,memory.free,utilization.gpu", "--format=csv,noheader,nounits", "-i", "0"], capture_output=True, text=True, timeout=10).stdout.split(",")
                self.rows.append((time.time(), *[float(x) for x in o]))
            except Exception: pass
            self.ev.wait(1.0)
    def stop(self):
        self.ev.set(); self.join(5); r = self.rows
        if not r: return {}
        return {"samples": len(r), "mean_power_w": sum(x[1] for x in r) / len(r), "max_power_w": max(x[1] for x in r), "peak_used_mib": max(x[2] for x in r), "min_free_mib": min(x[3] for x in r), "mean_util_pct": sum(x[4] for x in r) / len(r)}
def run_pass(url, work, order, level, tag, out, nonce, journal_unit=None, server_stdout=None, deadline_s=5400.0):
    out = pathlib.Path(out); out.mkdir(parents=True, exist_ok=True)
    for i in range(2):   # warm-up: not in any cohort
        w = post(url, {"messages": [{"role": "user", "content": f"Warm-up {tag} {i}: reply with the single word OK."}], "max_tokens": 64, "temperature": 0, "seed": 1, "reasoning_effort": "low", "stream": False}, 600)
        (out / f"warmup{i}.json").write_text(json.dumps({k: w.get(k) for k in ("ok", "error", "http_status", "usage")}) + "\n")
    q = queue.Queue(); [q.put((i, k)) for i, k in enumerate(order)]
    recs, lock = [], threading.Lock(); smi = Smi(); smi.start()
    fh = open(out / "responses.jsonl", "w"); wall0 = time.time(); m0 = time.monotonic(); stop_at = m0 + deadline_s; submitted = {}
    def worker(wid):
        while True:
            if time.monotonic() > stop_at: return
            try: i, k = q.get_nowait()
            except queue.Empty: return
            wk = work[k]; body = with_nonce(wk["body"], nonce) if nonce else wk["body"]
            ts = time.monotonic(); tw = time.time()
            with lock: submitted[k] = {"worker": wid, "t_submit": ts, "wall_submit": tw}
            r = post(url, body, REQ_TIMEOUT); te = time.monotonic()
            u = r.get("usage") or {}
            r.update(key=k, id=k, test=wk["test"], group=wk["group"], worker=wid, order_index=i, t_submit=ts, t_end=te, wall_submit=tw, wall_end=time.time(), seconds=round(te - ts, 3),
                     prompt_tokens=u.get("prompt_tokens"), completion_tokens=u.get("completion_tokens"), expected_prompt_tokens=wk.get("expected_prompt_tokens"), nonce=nonce)
            with lock:
                recs.append(r); fh.write(json.dumps(r, sort_keys=True) + "\n"); fh.flush(); submitted.pop(k, None)
    ths = [threading.Thread(target=worker, args=(w,), daemon=True) for w in range(level)]; [t.start() for t in ths]
    for t in ths: t.join(max(1.0, stop_at - time.monotonic()) + 120.0)
    m1 = time.monotonic(); wall1 = time.time(); gs = smi.stop()
    with lock:
        unfinished = [{"id": k, **v} for k, v in submitted.items()]; not_submitted = [k for _i, k in list(q.queue)]
    fh.close()
    time.sleep(2.0)
    if journal_unit:
        o = subprocess.run(["journalctl", "-u", journal_unit, "--since", time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(wall0 - 5)), "--no-pager", "-o", "cat"], capture_output=True, text=True, timeout=120).stdout
        (out / "server-lines.txt").write_text(o)
    elif server_stdout and pathlib.Path(server_stdout).exists():
        (out / "server-lines.txt").write_text(pathlib.Path(server_stdout).read_text(errors="replace")[int((out / "server-offset.txt").read_text()) if (out / "server-offset.txt").exists() else 0:])
    meta = {"tag": tag, "level": level, "n_requests": len(order), "n_done": len(recs), "n_ok": sum(1 for r in recs if r["ok"]), "n_failed": sum(1 for r in recs if not r["ok"] and not r["timed_out"]),
            "n_timed_out": sum(1 for r in recs if r["timed_out"]), "unfinished": unfinished, "not_submitted": not_submitted, "nonce": nonce, "wall_start": wall0, "wall_end": wall1, "mono_start": m0, "mono_end": m1,
            "wall_s": m1 - m0, "gpu": gs, "request_timeout_s": REQ_TIMEOUT}
    (out / "pass.json").write_text(json.dumps(meta, indent=1) + "\n")
    print(json.dumps({k: meta[k] for k in ("tag", "level", "n_requests", "n_ok", "n_failed", "n_timed_out", "wall_s")}), flush=True)
    return meta
def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--arm", required=True); ap.add_argument("--out", required=True); ap.add_argument("--work", required=True); ap.add_argument("--plan", required=True)
    ap.add_argument("--passes", default="6:full,1:sub,2:sub,4:sub"); ap.add_argument("--url", default="http://127.0.0.1:18081"); ap.add_argument("--journal-unit")
    ap.add_argument("--boot-engine"); ap.add_argument("--pack"); ap.add_argument("--spec", default="2"); ap.add_argument("--max-context", type=int, default=149504); ap.add_argument("--port", type=int, default=18190)
    ap.add_argument("--deadline-full", type=float, default=1500.0); ap.add_argument("--deadline-sub", type=float, default=900.0); ap.add_argument("--tag-prefix", default=""); ap.add_argument("--drafter", default="auto"); ap.add_argument("--server-extra", default="")
    a = ap.parse_args(); out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    work = load_work(a.work); plan = json.loads(pathlib.Path(a.plan).read_text()); srv = None; url = a.url
    if a.boot_engine:
        os.environ["PORT"] = str(a.port); import qlib
        url = f"http://127.0.0.1:{a.port}"
        cmd = qlib.server_cmd(a.boot_engine, a.pack, a.max_context, 6, a.spec, "nvfp4", False, (("mtp" if a.drafter=="auto" else a.drafter) if str(a.spec) != "0" else None), port=a.port, extra=__import__("shlex").split(a.server_extra))
        srv = qlib.Srv(cmd, out, boot_timeout=1800); t0 = time.time(); ok = srv.start()
        (out / "boot.json").write_text(json.dumps({"ok": ok, "boot_s": round(time.time() - t0, 1), "cmd": cmd, "facts": srv.boot_facts() if ok else None}, indent=1, default=str) + "\n")
        if not ok: print("server did not become healthy"); srv.stop(); sys.exit(1)
    try:
        for n, spec in enumerate(a.passes.split(",")):
            c, kind = spec.split(":"); c = int(c); order = plan["order"] if kind == "full" else plan["subset_every_3rd"]
            tag = f"{a.tag_prefix}L{c}-{kind}"; nonce = None if n == 0 else f"{a.arm}-{tag}-{int(time.time())}"
            if srv is not None: (out / tag).mkdir(parents=True, exist_ok=True); (out / tag / "server-offset.txt").write_text(str(len((out / "server.stdout").read_bytes())))
            run_pass(url, work, order, c, tag, out / tag, nonce, journal_unit=a.journal_unit, server_stdout=(out / "server.stdout") if srv else None, deadline_s=a.deadline_full if kind == "full" else a.deadline_sub)
    finally:
        if srv is not None: (out / "stop.json").write_text(json.dumps(srv.stop(), default=str) + "\n")
if __name__ == "__main__":
    main()
