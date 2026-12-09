#!/usr/bin/env python3
"""NW-04: write indexer captures (BASALT_QSA_CAPTURE, patch 0075) for three real prompts. Runs on esnixi inside a gpuq job.
One boot per prompt (each milestone is captured once per layer per process): a 256K retrieval prompt (milestones 16K, 64K, 128K, 250K cells), a
128K coding-corpus prompt (16K, 64K, 120K) and a 32K coding-corpus prompt (16K, 32K). Stdin protocol, one token generated, `--kv nvfp4`, FP32 indexer."""
import argparse, json, os, pathlib, queue, subprocess, threading, time

ap = argparse.ArgumentParser()
ap.add_argument("--engine", required=True); ap.add_argument("--pack", required=True); ap.add_argument("--prof", required=True)
ap.add_argument("--data", required=True); ap.add_argument("--out", required=True); ap.add_argument("--rows", default="16")
a = ap.parse_args()
OUT = pathlib.Path(a.out); OUT.mkdir(parents=True, exist_ok=True)
D = json.load(open(a.data))
ret = D["retrieval"]
k256 = next(k for k in ret if k.startswith("256K") and "-d50-" in k)
c128 = next(k for k, v in D["corpus"].items() if v["group"] == "128K" and v["category"] == "codeedit")
c32 = next(k for k, v in D["corpus"].items() if v["group"] == "32K" and v["category"] == "codeedit")
JOBS = [("ret256K", ret[k256]["ids"], "16384,65536,131072,250000", 262144, {"key": k256, "needle": ret[k256]["needle"], "value": ret[k256]["value"], "depth": ret[k256]["depth"]}),
        ("corpus128K", D["corpus"][c128]["ids"], "16384,65536,120000", 131072 + 4096, {"key": c128}),
        ("corpus32K", D["corpus"][c32]["ids"], "16384,32000", 32768 + 2048, {"key": c32})]
res = {"engine": a.engine, "pack": a.pack, "runs": []}
for tag, ids, at, ctx, meta in JOBS:
    d = OUT / tag; d.mkdir(exist_ok=True); home = d / "home"; home.mkdir(exist_ok=True)
    cmd = [a.engine + "/bin/basalt", "--serve", "--model", a.pack, "--kv", "nvfp4", "--max-context", str(ctx), "--max-running", "1", "--gpu", "0",
           "--ple-io", "ram", "--expert-profile", a.prof, "--prefill", "16384"]
    env = dict(os.environ, HOME=str(home), BASALT_QSA_CAPTURE=str(d / "cap"), BASALT_QSA_CAPTURE_AT=at, BASALT_QSA_CAPTURE_ROWS=a.rows)
    err = open(d / "engine.err", "w")
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err, text=True, bufsize=1, env=env, start_new_session=True)
    q = queue.Queue(); threading.Thread(target=lambda: [q.put(l.rstrip("\n")) for l in p.stdout] + [q.put(None)], daemon=True).start()
    t0 = time.time(); ready = False
    while time.time() - t0 < 900:
        try: l = q.get(timeout=5)
        except queue.Empty: continue
        if l is None: break
        if l.startswith("READY"): ready = True; break
    r = {"tag": tag, "meta": meta, "n_prompt_ids": len(ids), "milestones": at, "ready": ready, "boot_s": round(time.time() - t0, 1)}
    if ready:
        t1 = time.time(); p.stdin.write("GEN 1 temperature=0 " + ",".join(map(str, ids)) + "\n"); p.stdin.flush(); done = ""
        while time.time() - t1 < 1800:
            try: l = q.get(timeout=10)
            except queue.Empty: continue
            if l is None or l.startswith("DONE") or l.startswith("ERR"): done = l or "EOF"; break
        r["done"], r["gen_s"] = done, round(time.time() - t1, 1)
        try: p.stdin.write("QUIT\n"); p.stdin.flush(); p.wait(timeout=120)
        except Exception: pass
    try: os.killpg(p.pid, 9)
    except Exception: pass
    err.close()
    r["files"] = sorted(x.name for x in (d / "cap").glob("idxcap-*.bin")) if (d / "cap").exists() else []
    r["engine_err_capture_lines"] = [l for l in (d / "engine.err").read_text(errors="replace").splitlines() if "qsa capture" in l][:6]
    res["runs"].append(r); (OUT / "capture-run.json").write_text(json.dumps(res, indent=1)); print(tag, len(r["files"]), "files", r.get("done"), flush=True)
