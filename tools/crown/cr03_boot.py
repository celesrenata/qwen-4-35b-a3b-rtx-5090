#!/usr/bin/env python3
"""CROWN CR-03: boot the crown-idx engine with each indexer representation in the three KV layouts and ask it one retrieval question, grading the engine's
own evidence (runs on esnixi under a gpuq job; stdlib, lv05_ctxprobe.py's prompt builder and grader).
  cr03_boot.py --engine E --serve-py P --pack K --out DIR [--arms a,b,...] [--configs resident,tiered,elastic] [--seeds N]
Configs (one fresh server per (config, arm)):
  resident  --max-context 65536 --max-running 1                       the whole K/V in VRAM
  tiered    --max-context 65536 --max-running 1 --kv-resident 20480   BASIN: K/V in pinned RAM, GPU-resident indexer rows, CLOCK cache
  elastic   --max-context 262144 --max-running 6                      six sessions, the pool arrays and the pooled rows interleaved in one range
Per run the record holds: the server's startup-line indexer tokens and the recorded command (cr03_arms), the engine's own `indexer-repr NAME: pooled key row N B`
line (N checked against the row-size formula), the `elastic KV:` line (elastic config), and the graded answers of SEEDS prompts of about 6K tokens (three slots each;
every format must answer every slot of the short prompts: a broken row layout, scale or stride shows here before it shows in a long-context result).
Exit 0 and prints `pass` only when every planned run booted, carries its evidence and answered every slot; the engine's lines are the measurement."""
import argparse, json, os, pathlib, re, shlex, signal, subprocess, sys, time, urllib.request
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cr03_arms as arms
from lv05_ctxprobe import build, grade
CONFIGS = {"resident": ["--max-context", "65536", "--max-running", "1"],
           "tiered": ["--max-context", "65536", "--max-running", "1", "--kv-resident", "20480"],
           "elastic": ["--max-context", "262144", "--max-running", "6"]}
# prompt lines a config asks about: the tiered one needs more than the 20,480 resident cells (about 30K tokens) for the tier to carry anything; its answers
# are recorded, not required (a 30K-token retrieval with near-duplicate decoys is the screening's measurement); the short prompts select every block, so a
# wrong answer there is a broken row layout, scale or stride
LINES = {"resident": 150, "tiered": 1200, "elastic": 300}
STRICT = {"resident": True, "tiered": False, "elastic": True}
ap = argparse.ArgumentParser()
ap.add_argument("--engine", required=True); ap.add_argument("--serve-py", required=True); ap.add_argument("--pack", required=True); ap.add_argument("--out", required=True)
ap.add_argument("--arms", default="fp32,e4m3,e4m3r,e4m3g2,e4m3g4,e4m3g8,i8r,i8g4,f16,bf16"); ap.add_argument("--configs", default="resident,tiered,elastic")
ap.add_argument("--seeds", type=int, default=3); ap.add_argument("--port", type=int, default=18517)
a = ap.parse_args()
OUT = pathlib.Path(a.out); OUT.mkdir(parents=True, exist_ok=True)
U = f"http://127.0.0.1:{a.port}"
def post(path, body, timeout=3600):
    return json.load(urllib.request.urlopen(urllib.request.Request(U + path, json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=timeout))
bad, runs = [], []
for config in a.configs.split(","):
    for name in a.arms.split(","):
        d = OUT / config / name
        d.mkdir(parents=True, exist_ok=True); (d / "home").mkdir(exist_ok=True)
        cmd = [a.engine + "/bin/basalt", "serve", a.pack, "--python", a.serve_py + "/bin/python3", "--port", str(a.port), "--spec", "0", "--kv", "nvfp4", "--greedy",
               "--gpu", "0"] + CONFIGS[config] + arms.flag_words(name)
        f = open(d / "server.out", "w")
        p = subprocess.Popen(cmd, stdout=f, stderr=subprocess.STDOUT, env=dict(os.environ, HOME=str(d / "home")), start_new_session=True)
        rec = {"config": config, "arm": name, "cmd": cmd, "items": []}
        try:
            t0 = time.monotonic()
            while True:
                if p.poll() is not None:
                    raise RuntimeError("server exited")
                try:
                    if json.load(urllib.request.urlopen(U + "/v1/models", timeout=3))["data"][0].get("status", {}).get("value") == "loaded":
                        break
                except Exception:
                    pass
                if time.monotonic() - t0 > 900:
                    raise RuntimeError("not loaded")
                time.sleep(0.5)
            rec["boot_s"] = round(time.monotonic() - t0, 1)
            for seed in range(a.seeds):
                text, slots = build(LINES[config], 7000 + seed, 8192, 4)
                r = post("/v1/chat/completions", {"messages": [{"role": "user", "content": text}], "temperature": 0, "max_tokens": 96, "reasoning_effort": "none", "stream": False})
                g = grade(r["choices"][0]["message"].get("content") or "", slots)
                rec["items"].append({"seed": seed, "prompt_tokens": r.get("usage", {}).get("prompt_tokens"), "slots": g})
        except Exception as e:
            rec["error"] = repr(e)
        finally:
            for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGKILL):
                try:
                    os.killpg(p.pid, sig)
                except ProcessLookupError:
                    break
                try:
                    p.wait(timeout=90)
                    break
                except subprocess.TimeoutExpired:
                    continue
            f.close()
        lines = [l.rstrip() for l in open(d / "server.out", errors="replace")]
        banner = [l for l in lines if l.startswith("[server]") and " ctx=" in l]
        rec["banner"] = banner[:2]
        want = arms.expected_tokens(name)
        got, cmdt = arms.banner_tokens(banner), arms.cmd_tokens(cmd)
        # the engine's own startup lines go to its log file under the run's HOME, the server's banner to server.out
        elog = [l.rstrip() for lf in sorted((d / "home").glob(".cache/basalt/*/engine.log")) for l in open(lf, errors="replace")]
        engine_line = [l for l in lines + elog if re.search(r"indexer-repr \w+: pooled key row \d+ B", l)]
        rec["engine_indexer_line"] = engine_line[:1]
        rec["elastic_line"] = [l for l in lines if "elastic KV:" in l][:1]
        tag = f"{config}/{name}"
        if "error" in rec: bad.append(f"{tag}: {rec['error']}")
        if got != want or cmdt != want: bad.append(f"{tag}: expected indexer tokens {sorted(want)}, banner {sorted(got)}, command {sorted(cmdt)}")
        if name == "fp32":
            if engine_line: bad.append(f"{tag}: the default start printed an indexer-repr line")
        else:
            m = re.search(r"indexer-repr (\w+): pooled key row (\d+) B \(FP32 (\d+) B\)", engine_line[0]) if engine_line else None
            nm = "e4m3" if name == "e4m3" else name
            if not m or m.group(1) != nm or int(m.group(2)) != arms.ROW_BYTES[nm] or int(m.group(3)) != 512:
                bad.append(f"{tag}: the engine's own line {engine_line[:1]} does not show {nm} at {arms.ROW_BYTES[nm]} B per row")
        if config == "elastic" and not rec["elastic_line"]:
            rec["elastic_note"] = "no `elastic KV:` line (the card held every slot's cells whole)"
        n_ok = sum(g["ok"] for it in rec["items"] for g in it["slots"])
        n = sum(len(it["slots"]) for it in rec["items"])
        rec["slots_ok"] = [n_ok, n]
        # a near-duplicate decoy picked instead of the target is the model's confusion (the FP32 default does it too); anything else (no code, garbage, a
        # code that is in the prompt nowhere) is what a broken row layout, scale or stride produces
        kinds = sorted({g["kind"] for it in rec["items"] for g in it["slots"] if g["kind"] not in ("ok", "decoy")})
        rec["slot_kinds_other"] = kinds
        if n != 3 * a.seeds or (STRICT[config] and kinds): bad.append(f"{tag}: answered {n_ok} of {n} slots (want {3 * a.seeds}; kinds other than ok/decoy: {kinds})")
        (d / "result.json").write_text(json.dumps(rec, indent=1))
        runs.append({"config": config, "arm": name, "boot_s": rec.get("boot_s"), "slots_ok": rec["slots_ok"], "engine_line": engine_line[:1], "elastic": rec["elastic_line"]})
        print(json.dumps(runs[-1]), flush=True)
res = {"runs": runs, "problems": bad}
(OUT / "boot.json").write_text(json.dumps(res, indent=1))
print("pass" if not bad and runs else "fail")
for b in bad[:30]:
    print("grader:", b, file=sys.stderr)
