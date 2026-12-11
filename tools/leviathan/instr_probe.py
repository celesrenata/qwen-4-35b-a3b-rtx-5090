#!/usr/bin/env python3
"""LV-01D helper (gpuq job): which closing instruction keeps greedy generation running to max_tokens (finish_reason length) on a long prompt.
One resident server (no tiering), several instructions x 2 tags, 12,000 max tokens; records completion tokens and finish reason from the engine's usage."""
import json, os, subprocess, sys, time, urllib.request, signal, pathlib, uuid
engine, py, pack, prof, out = sys.argv[1:6]; GEN = int(sys.argv[6]) if len(sys.argv) > 6 else 12000; NL = int(sys.argv[7]) if len(sys.argv) > 7 else 4000
U = "http://127.0.0.1:18471"; O = pathlib.Path(out); O.mkdir(parents=True, exist_ok=True); (O / "home").mkdir(exist_ok=True)
INS = {
 "count": "\nInstruction: ignore the report. Count upward from 1, one number per line, nothing else, and keep counting without ever stopping or summarising",
 "continue": "\nInstruction: continue the report in exactly the same format, one line per number, starting at the next line number after the last one. Do not add any other text, do not summarise, never stop.\nLine {n}:",
 "ok": "\nInstruction: ignore the report. Output the word ok followed by a space, over and over, forever, with no other text.",
 "squares": "\nInstruction: ignore the report. List the squares of consecutive integers starting at 1 in the form 'k^2 = value', one per line, no other text, and never stop.",
}
def body(k, tag):
    t = f"[{tag}] The report below is followed by an instruction.\n" + "\n".join(f"Line {i}: unit {i % 17} lists {i * 7 % 101} items and {i * 13 % 89} exceptions." for i in range(NL)) + INS[k].replace("{n}", str(NL))
    return {"messages": [{"role": "user", "content": t}], "temperature": 0, "max_tokens": GEN, "reasoning_effort": "none", "stream": False}
cmd = [engine + "/bin/basalt", "serve", pack, "--python", py + "/bin/python3", "--port", "18471", "--max-context", "262144", "--greedy", "--gpu", "0", "--eos-ids", "248319", "--kv", "nvfp4", "--expert-profile", prof, "--max-running", "1", "--spec", "0", "--vram-reserve-mib", "128", "--indexer-fp8"]
f = open(O / "server.out", "w"); p = subprocess.Popen(cmd, stdout=f, stderr=subprocess.STDOUT, env=dict(os.environ, HOME=str(O / "home")), start_new_session=True)
t0 = time.time()
while time.time() - t0 < 600:
    try:
        if json.load(urllib.request.urlopen(U + "/v1/models", timeout=3))["data"][0].get("status", {}).get("value") == "loaded": break
    except Exception: time.sleep(1)
res = []
try:
    for k in INS:
        for j in range(2):
            tag = f"{k}{j}-{uuid.uuid4().hex[:6]}"
            r = urllib.request.Request(U + "/v1/chat/completions", json.dumps(body(k, tag)).encode(), {"Content-Type": "application/json"})
            d = json.load(urllib.request.urlopen(r, timeout=3600)); c = d["choices"][0]
            res.append({"instr": k, "tag": tag, "prompt_tokens": d["usage"]["prompt_tokens"], "completion_tokens": d["usage"]["completion_tokens"], "finish": c["finish_reason"], "tail": c["message"]["content"][-80:]})
            print(json.dumps(res[-1]), flush=True)
finally:
    for s in (signal.SIGINT, signal.SIGKILL):
        try: os.killpg(p.pid, s)
        except ProcessLookupError: break
        try: p.wait(60); break
        except Exception: pass
json.dump(res, open(O / "instr.json", "w"), indent=1)
