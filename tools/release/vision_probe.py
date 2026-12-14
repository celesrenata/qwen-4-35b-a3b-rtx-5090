#!/usr/bin/env python3
"""Vision probe: boots the release profile with `--vision MODE` and checks image input end to end (stdlib only; run with the serve python).
  vision_probe.py --engine DIR --pack P --serve-py DIR --out DIR --server-args "release flags + --vision dynamic"
Tests (images are generated here, nothing external): 1 quadrant colours of a 256x256 PNG, 2 the same image as a follow-up turn, 3 a 1024x1024 image,
4 four different images at once, 5 text-only requests before and after (greedy replies must be identical), 6 a long text prompt after the image reads
(prefill speed and expert-cache loans). Evidence: the server banner (`images=`), the engine's own lines, and the replies."""
import argparse, base64, hashlib, json, os, pathlib, re, shlex, signal, struct, subprocess, sys, threading, time, urllib.request, zlib

ap = argparse.ArgumentParser()
ap.add_argument("--engine", required=True); ap.add_argument("--pack", required=True); ap.add_argument("--serve-py", required=True)
ap.add_argument("--out", required=True); ap.add_argument("--server-args", required=True); ap.add_argument("--port", type=int, default=18631)
a = ap.parse_args()
OUT = pathlib.Path(a.out); OUT.mkdir(parents=True, exist_ok=True)
U = f"http://127.0.0.1:{a.port}"


def png(w, h, fn):
    raw = b"".join(b"\x00" + b"".join(bytes(fn(x, y)) for x in range(w)) for y in range(h))
    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b"")


COL = {"red": (220, 30, 30), "green": (30, 170, 60), "blue": (30, 60, 220), "yellow": (240, 220, 30), "black": (10, 10, 10), "white": (250, 250, 250)}


def quad(w, h, tl, tr, bl, br):
    return png(w, h, lambda x, y: COL[(tl if x < w // 2 else tr) if y < h // 2 else (bl if x < w // 2 else br)])


def data_url(b):
    return "data:image/png;base64," + base64.b64encode(b).decode()


def post(body, timeout=900):
    r = urllib.request.Request(U + "/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    t0 = time.time()
    try:
        d = json.load(urllib.request.urlopen(r, timeout=timeout))
        return {"ok": True, "s": round(time.time() - t0, 2), "text": d["choices"][0]["message"].get("content") or "", "usage": d.get("usage")}
    except urllib.error.HTTPError as e:
        return {"ok": False, "status": e.code, "error": e.read().decode(errors="replace")[:400], "s": round(time.time() - t0, 2)}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": repr(e)[:300], "s": round(time.time() - t0, 2)}


def msg(img, q):
    return [{"role": "user", "content": [{"type": "image_url", "image_url": {"url": data_url(img)}}, {"type": "text", "text": q}]}]


Q = "The image is split into four coloured quadrants. Give the colour of the top-left, top-right, bottom-left and bottom-right quadrant, in that order, as four words separated by commas."
cmd = [a.engine + "/bin/basalt", "serve", a.pack, "--python", a.serve_py + "/bin/python3", "--port", str(a.port)] + shlex.split(a.server_args)
(OUT / "cmd.txt").write_text(" ".join(shlex.quote(x) for x in cmd) + "\n")
home = OUT / "home"; home.mkdir(exist_ok=True)
fh = open(OUT / "server.out", "w")
p = subprocess.Popen(cmd, stdout=fh, stderr=subprocess.STDOUT, env=dict(os.environ, HOME=str(home)), start_new_session=True)
res = {"cmd": cmd, "tests": {}}
try:
    t0 = time.monotonic(); up = False
    while time.monotonic() - t0 < 900:
        if p.poll() is not None:
            break
        try:
            if json.load(urllib.request.urlopen(U + "/v1/models", timeout=3))["data"][0].get("status", {}).get("value") == "loaded":
                up = True; break
        except Exception:  # noqa: BLE001
            pass
        time.sleep(0.5)
    res["up"] = up; res["boot_s"] = round(time.monotonic() - t0, 1)
    if up:
        res["models"] = json.load(urllib.request.urlopen(U + "/v1/models"))["data"][0]
        T = res["tests"]
        txt = [{"role": "user", "content": f"Write the numbers one to twenty as words, separated by commas. ({i})"} for i in (0,)]
        T["text_before"] = post({"messages": txt, "max_tokens": 120, "temperature": 0, "reasoning_effort": "none"})
        img = quad(256, 256, "red", "green", "blue", "yellow")
        T["quadrants_256"] = post({"messages": msg(img, Q), "max_tokens": 200, "temperature": 0, "reasoning_effort": "none"})
        m2 = msg(img, Q) + [{"role": "assistant", "content": T["quadrants_256"].get("text", "")}, {"role": "user", "content": "Which of those four colours is darkest?"}]
        T["followup_turn"] = post({"messages": m2, "max_tokens": 80, "temperature": 0, "reasoning_effort": "none"})
        big = quad(1024, 1024, "black", "white", "red", "blue")
        T["quadrants_1024"] = post({"messages": msg(big, Q), "max_tokens": 200, "temperature": 0, "reasoning_effort": "none"})
        combos = [("red", "red", "blue", "blue"), ("green", "yellow", "green", "yellow"), ("black", "white", "white", "black"), ("yellow", "blue", "red", "green")]
        outs = [None] * 4
        def one(i):
            outs[i] = post({"messages": msg(quad(320, 320, *combos[i]), Q), "max_tokens": 200, "temperature": 0, "reasoning_effort": "none"})
        th = [threading.Thread(target=one, args=(i,)) for i in range(4)]
        t1 = time.time(); [t.start() for t in th]; [t.join() for t in th]
        T["four_at_once"] = {"wall_s": round(time.time() - t1, 2), "expected": [list(c) for c in combos], "replies": outs}
        T["text_after"] = post({"messages": txt, "max_tokens": 120, "temperature": 0, "reasoning_effort": "none"})
        T["text_identical_before_after"] = T["text_before"].get("text") == T["text_after"].get("text") and bool(T["text_before"].get("text"))
        rnd = "\n".join(f"Record {i}: " + " ".join(f"w{(i * 7 + j) % 991}" for j in range(8)) + "." for i in range(2600))
        T["long_text_after_images"] = post({"messages": [{"role": "user", "content": f"(vision-{time.time_ns()})\n" + rnd + "\n\nHow many Records? number only."}], "max_tokens": 16, "temperature": 0, "reasoning_effort": "none"})
finally:
    for s in (signal.SIGINT, signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(p.pid, s)
        except ProcessLookupError:
            break
        try:
            p.wait(timeout=90); break
        except subprocess.TimeoutExpired:
            continue
    fh.close()
log = (OUT / "server.out").read_text(errors="replace") + "".join(q.read_text(errors="replace") for q in home.glob(".cache/basalt/*/engine.log"))
res["banner"] = [l for l in log.splitlines() if l.startswith("[server]") and ("ctx=" in l or "images" in l or "vision" in l.lower())][:6]
res["vision_lines"] = [l for l in log.splitlines() if re.search(r"vision|image", l, re.I)][:30]
res["lend_lines"] = len([l for l in log.splitlines() if "a read lends cache slots" in l]); res["keep_lines"] = len([l for l in log.splitlines() if "a read keeps its buffers" in l])
res["free_vram_line"] = next((l for l in log.splitlines() if "VRAM free with everything loaded" in l), "")
res["errors"] = [l for l in log.splitlines() if re.search(r"error|fail|panic", l, re.I)][:10]
(OUT / "result.json").write_text(json.dumps(res, indent=1, default=str))
print("RESULT", json.dumps({"up": res.get("up"), "banner": res["banner"][:2], "tests": {k: (v.get("text", v)[:120] if isinstance(v, dict) and "text" in v else (v if not isinstance(v, dict) else {kk: vv for kk, vv in v.items() if kk != "replies"})) for k, v in res.get("tests", {}).items()}}, default=str)[:2500])
